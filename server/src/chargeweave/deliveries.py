"""Tells webhooks what happened, in the form of https://www.standardwebhooks.com.

Triggers in the database have written down who is to be told what (migration 0069). Each message is
sent until the other server takes it, with growing breaks, for about three days. It can arrive
twice, for example if the answer got lost, and then has the same id.
"""

import asyncio
import base64
import hashlib
import hmac
import http.client
import json
import logging
import secrets
import ssl
import time
from collections.abc import Awaitable, Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import UNREACHABLE, Sessions
from chargeweave.internet import NotAsked, TooLong, request
from chargeweave.models import Webhook, WebhookDelivery
from chargeweave.tenancy import enter, record

log = logging.getLogger(__name__)

type Trouble = Literal["not_public", "timeout", "tls", "unreachable", "no_secret"]
# Says with which status the other server answered.
type Post = Callable[[str, bytes, Mapping[str, str]], Awaitable[int]]

EVERY = 2
# At the same time, each to another webhook.
AT_ONCE = 32
# Seconds. After that a webhook has to wait until the others had their turn.
LONGEST = 30
# Another server may try then, because the one that did is gone.
LEASE = timedelta(minutes=2)
# After each failed try of a message. After the last one it has failed.
BREAKS = [
    timedelta(seconds=5),
    timedelta(minutes=5),
    timedelta(minutes=30),
    *(timedelta(hours=hours) for hours in (2, 5, 10, 14, 20, 24)),
]
# A webhook that takes nothing is left alone for longer and longer, and given up after days.
RESTS = [timedelta(seconds=5 * 2**failures) for failures in range(7)]  # up to 5 minutes
GIVE_UP = timedelta(days=3)

SECRET_PREFIX = "whsec_"  # noqa: S105  # how each one begins


class Undelivered(Exception):
    def __init__(self, trouble: Trouble) -> None:
        self.trouble: Trouble = trouble


def new_secret() -> str:
    return SECRET_PREFIX + base64.b64encode(secrets.token_bytes(32)).decode()


def host_of(url: str) -> str:
    """To name a webhook. The rest of the address can hold a secret."""
    return urlsplit(url).hostname or url


def signed(secret: str, id_: str, at: int, content: bytes) -> dict[str, str]:
    key = base64.b64decode(secret.removeprefix(SECRET_PREFIX))
    signature = hmac.digest(key, f"{id_}.{at}.".encode() + content, hashlib.sha256)
    return {
        "webhook-id": id_,
        "webhook-timestamp": str(at),
        "webhook-signature": f"v1,{base64.b64encode(signature).decode()}",
    }


def over_the_internet() -> Post:
    # Threads of its own, so that slow servers of others don't hold up anything else.
    threads = ThreadPoolExecutor(AT_ONCE, "webhooks")

    async def post(url: str, content: bytes, headers: Mapping[str, str]) -> int:
        try:
            status, _ = await request("POST", url, content, headers, threads=threads)
        except NotAsked as error:
            raise Undelivered("not_public") from error
        except TimeoutError as error:
            raise Undelivered("timeout") from error
        except ssl.SSLError as error:
            raise Undelivered("tls") from error
        except (OSError, http.client.HTTPException, TooLong) as error:
            raise Undelivered("unreachable") from error
        return status

    return post


class Sender:
    def __init__(self, sessions: Sessions, vault: Fernet, post: Post | None = None) -> None:
        self._sessions = sessions
        self._vault = vault
        self._post = post or over_the_internet()
        self._turns = asyncio.Semaphore(AT_ONCE)
        self._busy: dict[UUID, asyncio.Task[None]] = {}

    async def run(self) -> None:
        try:
            while True:
                try:
                    await self.go_on()
                except UNREACHABLE as error:
                    log.error("webhooks aren't told anything without the database: %r", error)
                await asyncio.sleep(EVERY)
        finally:
            for task in self._busy.values():
                task.cancel()

    async def go_on(self) -> list[asyncio.Task[None]]:
        """Begins with the webhooks that nobody is busy with. A slow one doesn't hold up others."""
        async with self._sessions.begin() as db:
            found = await db.execute(
                text("SELECT organisation_id, webhook_id FROM webhooks_to_tell()")
            )
            waiting = [(organisation_id, webhook_id) for organisation_id, webhook_id in found]
        for organisation_id, webhook_id in waiting:
            if webhook_id not in self._busy:
                task = asyncio.create_task(self._turn(organisation_id, webhook_id))
                self._busy[webhook_id] = task
        return list(self._busy.values())

    async def _turn(self, organisation_id: UUID, webhook_id: UUID) -> None:
        try:
            async with self._turns:
                began = time.monotonic()
                while time.monotonic() - began < LONGEST:
                    if not await self._tell_next(organisation_id, webhook_id):
                        break
        except UNREACHABLE as error:
            log.error("the webhook %s has to wait for the database: %r", webhook_id, error)
        except Exception:
            log.exception("the webhook %s wasn't told anything", webhook_id)
        finally:
            del self._busy[webhook_id]

    async def _tell_next(self, organisation_id: UUID, webhook_id: UUID) -> bool:
        """False if there is nothing more for it now."""
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            webhook = await db.scalar(
                select(Webhook).where(
                    Webhook.id == webhook_id,
                    Webhook.paused.is_(None),
                    or_(Webhook.rests_until.is_(None), Webhook.rests_until <= func.now()),
                )
            )
            if webhook is None:
                return False
            delivery = await db.scalar(
                update(WebhookDelivery)
                .where(
                    WebhookDelivery.id
                    == select(WebhookDelivery.id)
                    .where(
                        WebhookDelivery.webhook_id == webhook_id,
                        WebhookDelivery.state == "waiting",
                        WebhookDelivery.next_at <= func.now(),
                    )
                    .order_by(WebhookDelivery.next_at, WebhookDelivery.id)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                    .scalar_subquery()
                )
                .values(
                    next_at=func.now() + LEASE,
                    tries=WebhookDelivery.tries + 1,
                    tried_at=func.now(),
                )
                .returning(WebhookDelivery)
            )
            if delivery is None:
                return False
        status, trouble = await self._send(webhook, delivery)
        took = status is not None and 200 <= status < 300
        async with self._sessions.begin() as db:
            await enter(db, organisation_id)
            await self._note(db, webhook, delivery, status, trouble, took=took)
        return took

    async def _send(
        self, webhook: Webhook, delivery: WebhookDelivery
    ) -> tuple[int | None, Trouble | None]:
        try:
            secret = self._vault.decrypt(webhook.secret).decode()
        except InvalidToken:
            log.error("SECRETS_KEY isn't the one that the webhook %s was saved with", webhook.id)
            return None, "no_secret"
        content = json.dumps(message(delivery), separators=(",", ":")).encode()
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Chargeweave",
            **signed(secret, str(delivery.id), int(time.time()), content),
        }
        try:
            return await self._post(webhook.url, content, headers), None
        except Undelivered as error:
            return None, error.trouble

    async def _note(
        self,
        db: AsyncSession,
        webhook: Webhook,
        delivery: WebhookDelivery,
        status: int | None,
        trouble: Trouble | None,
        *,
        took: bool,
    ) -> None:
        values: dict[str, Any] = {"status": status, "problem": trouble}
        if took:
            values["state"] = "delivered"
        elif status == 410 or delivery.tries > len(BREAKS):
            values["state"] = "failed"
        else:
            values["next_at"] = func.now() + BREAKS[delivery.tries - 1]
        await db.execute(
            update(WebhookDelivery)
            # Unless somebody has asked meanwhile to send it again.
            .where(WebhookDelivery.id == delivery.id, WebhookDelivery.tries == delivery.tries)
            .values(values)
        )
        # What this address did says nothing about another one that was entered meanwhile.
        still = (Webhook.id == webhook.id, Webhook.url == webhook.url)
        if took:
            if webhook.failures:
                await db.execute(
                    update(Webhook)
                    .where(*still)
                    .values(failures=0, failing_since=None, rests_until=None)
                )
            return
        paused = None
        if status == 410:
            paused = "gone"
        elif webhook.failing_since and webhook.failing_since < datetime.now(UTC) - GIVE_UP:
            paused = "failing"
        given_up = await db.scalar(
            update(Webhook)
            .where(*still, Webhook.paused.is_(None))
            .values(
                failures=Webhook.failures + 1,
                failing_since=func.coalesce(Webhook.failing_since, func.now()),
                rests_until=func.now() + RESTS[min(webhook.failures, len(RESTS) - 1)],
                paused=paused,
            )
            .returning(Webhook.id)
        )
        if paused and given_up:
            log.warning("the webhook %s was given up: %s", webhook.id, paused)
            details = {"host": host_of(webhook.url), "why": paused}
            record(db, webhook.organisation_id, None, "webhook.given_up", **details)


def message(delivery: WebhookDelivery) -> dict[str, Any]:
    return {
        "type": delivery.type,
        "timestamp": delivery.created_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        "data": delivery.data,
    }
