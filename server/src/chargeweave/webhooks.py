"""Webhooks: the organisation's own programs are told what happens. deliveries.py sends it."""

from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, Self, get_args
from urllib.parse import urlsplit
from uuid import UUID

from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Database
from chargeweave.deliveries import Trouble, host_of, new_secret
from chargeweave.models import User, Webhook, WebhookDelivery
from chargeweave.problems import Problem, not_found, problems
from chargeweave.rate_limits import Limit, require
from chargeweave.tenancy import InOrganisation

ADD_LIMIT = Limit("add-webhook", tries=50, window=timedelta(days=1))
SEND_LIMIT = Limit("send-webhook", tries=200, window=timedelta(hours=1))
MOST = 10
PAGE = 50

type EventType = Literal[
    "session.started",
    "session.ended",
    "session.billed",
    "alarm.raised",
    "alarm.closed",
    "ticket.added",
    "ticket.changed",
    "invoice.issued",
]
EVENTS: tuple[str, ...] = get_args(EventType.__value__)
type DeliveryState = Literal["waiting", "delivered", "failed"]


def _https(url: str) -> str:
    try:
        parts = urlsplit(url)
        usable = bool(parts.hostname) and parts.port != 0
    except ValueError:
        usable = False
    if not usable or parts.scheme != "https" or parts.username is not None or parts.fragment:
        raise ValueError("only https:// addresses, without a user or a fragment")
    return url


Address = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^\s*[\x21-\x7e]+\s*$"),
    AfterValidator(_https),
]
Events = Annotated[
    list[EventType],
    Field(min_length=1),
    AfterValidator(lambda chosen: [event for event in EVENTS if event in chosen]),
]


class NewWebhook(BaseModel):
    url: Address = Field(description="Begins with https:// and can be reached from everywhere.")
    events: Events


class WebhookChange(BaseModel):
    url: Address | None = None
    events: Events | None = None
    paused: bool | None = Field(
        default=None, description="What happens while it is paused isn't told later either."
    )

    @model_validator(mode="after")
    def _something(self) -> Self:
        if self.url is None and self.events is None and self.paused is None:
            raise ValueError("nothing to change")
        return self


class WebhookOut(BaseModel):
    id: UUID
    url: str
    events: list[EventType]
    paused: Literal["person", "gone", "failing"] | None = Field(
        description="By a person, because the address said that it is gone (410), or because it"
        " took nothing for three days."
    )
    failing_since: datetime | None
    created_at: datetime
    created_by: str | None = Field(description="Null once their account is deleted.")


class AddedWebhook(WebhookOut):
    secret: str = Field(description="Only shown now. Every message is signed with it.")


class DeliveryOut(BaseModel):
    id: UUID = Field(description="The `webhook-id` of the message, the same with every try.")
    type: EventType | Literal["webhook.test"]
    data: dict[str, Any]
    created_at: datetime
    state: DeliveryState
    tries: int
    tried_at: datetime | None
    next_at: datetime | None = Field(description="When it is tried again.")
    status: int | None = Field(description="What the address answered the last time.")
    problem: Trouble | None = Field(description="Why there was no answer.")


class WebhookSubject(BaseModel):
    """What it is about. Ask the API for the rest, with a key that says what you may see."""

    organisation_id: UUID
    id: UUID = Field(description="Of the session, alarm, ticket or invoice.")
    site_id: UUID | None = Field(None, description="Left out if it is at none.")
    station_id: UUID | None = Field(None, description="Left out if it is at none.")


class WebhookMessage(BaseModel):
    type: EventType
    timestamp: datetime = Field(description="When it happened.")
    data: WebhookSubject


class WebhookTestSubject(BaseModel):
    organisation_id: UUID


class WebhookTest(BaseModel):
    type: Literal["webhook.test"]
    timestamp: datetime
    data: WebhookTestSubject


# Not a part of the API that anybody asks: it describes what we send.
messages = APIRouter(tags=["Webhooks"])

_HAPPENED: dict[EventType, str] = {
    "session.started": "A charging session has started",
    "session.ended": "A charging session has ended",
    "session.billed": "The cost of a charging session is known",
    "alarm.raised": "There is a new alarm",
    "alarm.closed": "An alarm is over",
    "ticket.added": "There is a new ticket",
    "ticket.changed": "Something about a ticket has changed",
    "invoice.issued": "An invoice was issued",
}


type _Id = Annotated[
    UUID,
    Header(
        alias="webhook-id",
        description="The same with every try, so that you can tell if you have it.",
    ),
]
type _Timestamp = Annotated[
    int,
    Header(
        alias="webhook-timestamp",
        description="When it was sent, in seconds since 1970. Refuse old ones.",
    ),
]
type _Signature = Annotated[
    str,
    Header(
        alias="webhook-signature",
        description="`v1,` and the HMAC-SHA256 of `{webhook-id}.{webhook-timestamp}.{body}` in"
        " Base64. The key is what comes after `whsec_` in the webhook's secret, read as Base64.",
    ),
]


def _take(body: WebhookMessage, id: _Id, timestamp: _Timestamp, signature: _Signature) -> None: ...


def _take_test(
    body: WebhookTest, id: _Id, timestamp: _Timestamp, signature: _Signature
) -> None: ...


def _describe_messages() -> None:
    happened: list[tuple[str, str]] = [
        *_HAPPENED.items(),
        ("webhook.test", "Somebody tries the webhook"),
    ]
    for event, what in happened:
        first, second = event.split(".")
        messages.add_api_route(
            event,
            _take if event in EVENTS else _take_test,
            methods=["POST"],
            status_code=204,
            operation_id=f"on{first.title()}{second.title()}",
            summary=what,
            response_description="Any status from 200 to 299 says that you have it.",
            responses={
                "default": {
                    "description": "It is sent again, for about three days. With 410 the webhook"
                    " is told nothing more."
                }
            },
        )


_describe_messages()

router = APIRouter(prefix="/organisations/{organisation_id}/webhooks", tags=["Organisations"])


def _vault(request: Request) -> Fernet:
    vault: Fernet | None = request.app.state.vault
    if vault is None:
        raise Problem(409, "no_webhooks", "This server isn't set up for webhooks.")
    return vault


def _describe(webhook: Webhook, by: str | None) -> WebhookOut:
    return WebhookOut.model_validate({**vars(webhook), "created_by": by})


def _described(delivery: WebhookDelivery) -> DeliveryOut:
    values = vars(delivery) | ({} if delivery.state == "waiting" else {"next_at": None})
    return DeliveryOut.model_validate(values)


@router.get(
    "",
    operation_id="listWebhooks",
    summary="Addresses that are told what happens (who manages integrations)",
    responses=problems(401, 403, 404, 422),
)
async def list_webhooks(tenant: InOrganisation) -> list[WebhookOut]:
    async with tenant.may("integrations.manage") as db:
        rows = await db.execute(
            select(Webhook, User.name)
            .outerjoin(User, User.id == Webhook.created_by)
            .where(Webhook.organisation_id == tenant.id)
            .order_by(Webhook.id)
        )
        return [_describe(webhook, by) for webhook, by in rows]


@router.post(
    "",
    status_code=201,
    operation_id="addWebhook",
    summary="Have an address told what happens (who manages integrations)",
    description="Messages have the form of https://www.standardwebhooks.com. They say what"
    " happened and to what, by id; the rest is in the API. An answer with a status from 200 to 299"
    " within 30 seconds counts as taken. An organisation has at most 10 (409 `too_many_webhooks`),"
    " and there are none on a server without `SECRETS_KEY` (409 `no_webhooks`).",
    responses=problems(401, 403, 404, 409, 422, 429),
)
async def add_webhook(
    tenant: InOrganisation,
    body: NewWebhook,
    sessions: Database,
    vault: Annotated[Fernet, Depends(_vault)],
) -> AddedWebhook:
    await require(sessions, ADD_LIMIT, str(tenant.user.id))
    secret = new_secret()
    async with tenant.may("integrations.manage", alone=True) as db:
        there = select(func.count()).where(Webhook.organisation_id == tenant.id)
        if (await db.scalar(there) or 0) >= MOST:
            raise Problem(409, "too_many_webhooks", f"There can be at most {MOST}.")
        webhook = Webhook(
            organisation_id=tenant.id,
            url=body.url,
            events=body.events,
            secret=vault.encrypt(secret.encode()),
            created_by=tenant.user.id,
        )
        db.add(webhook)
        await db.flush()
        await db.refresh(webhook)
        tenant.record(
            db, "webhook.added", host=host_of(webhook.url), events=", ".join(webhook.events)
        )
        shown = _describe(webhook, tenant.user.name)
        return AddedWebhook(**shown.model_dump(), secret=secret)


@router.patch(
    "/{webhook_id}",
    status_code=204,
    operation_id="changeWebhook",
    summary="Change a webhook, pause it or let it go on (who manages integrations)",
    description="What still waited when it was paused is sent once it goes on. The secret stays:"
    " for another one, add a second webhook and delete the first.",
    responses=problems(401, 403, 404, 422),
)
async def change_webhook(tenant: InOrganisation, webhook_id: UUID, body: WebhookChange) -> None:
    async with tenant.may("integrations.manage") as db:
        webhook = await db.scalar(
            select(Webhook)
            .where(Webhook.organisation_id == tenant.id, Webhook.id == webhook_id)
            .with_for_update(key_share=True)
        )
        if webhook is None:
            raise not_found()
        told = {"host": host_of(webhook.url), "events": ", ".join(webhook.events)}
        changed = False
        if body.url is not None and body.url != webhook.url:
            webhook.url, changed = body.url, True
            _fresh(webhook)
        if body.events is not None and body.events != webhook.events:
            webhook.events, changed = list(body.events), True
        host = host_of(webhook.url)
        if changed:
            tenant.record(
                db,
                "webhook.changed",
                before=told["host"],
                events_before=told["events"],
                after=host,
                events_after=", ".join(webhook.events),
            )
        if body.paused is True and webhook.paused is None:
            webhook.paused = "person"
            tenant.record(db, "webhook.paused", host=host)
        elif body.paused is False and webhook.paused is not None:
            webhook.paused = None
            _fresh(webhook)
            tenant.record(db, "webhook.went_on", host=host)


def _fresh(webhook: Webhook) -> None:
    webhook.failures, webhook.failing_since, webhook.rests_until = 0, None, None


@router.delete(
    "/{webhook_id}",
    status_code=204,
    operation_id="deleteWebhook",
    summary="Delete a webhook and its deliveries (who manages integrations)",
    responses=problems(401, 403, 404, 422),
)
async def delete_webhook(tenant: InOrganisation, webhook_id: UUID) -> None:
    async with tenant.may("integrations.manage") as db:
        webhook = await db.get(Webhook, webhook_id)
        if webhook is None:
            raise not_found()
        tenant.record(db, "webhook.deleted", host=host_of(webhook.url))
        await db.delete(webhook)


@router.get(
    "/{webhook_id}/deliveries",
    operation_id="listDeliveries",
    summary="What a webhook was told in the last 30 days, newest first (who manages integrations)",
    responses=problems(401, 403, 404, 422),
)
async def list_deliveries(
    tenant: InOrganisation,
    webhook_id: UUID,
    state: DeliveryState | None = None,
    before: Annotated[
        UUID | None, Query(description="The last delivery of the page before, for the next one.")
    ] = None,
) -> list[DeliveryOut]:
    async with tenant.may("integrations.manage") as db:
        if await db.get(Webhook, webhook_id) is None:
            raise not_found()
        wanted = select(WebhookDelivery).where(
            WebhookDelivery.organisation_id == tenant.id, WebhookDelivery.webhook_id == webhook_id
        )
        if state:
            wanted = wanted.where(WebhookDelivery.state == state)
        if before:
            wanted = wanted.where(WebhookDelivery.id < before)
        found = await db.scalars(wanted.order_by(WebhookDelivery.id.desc()).limit(PAGE))
        return [_described(delivery) for delivery in found]


@router.post(
    "/{webhook_id}/test",
    status_code=202,
    operation_id="testWebhook",
    summary="Send a webhook a message of the type webhook.test (who manages integrations)",
    description="Not while it is paused (409 `webhook_paused`).",
    responses=problems(401, 403, 404, 409, 422, 429),
)
async def test_webhook(tenant: InOrganisation, webhook_id: UUID, sessions: Database) -> None:
    await require(sessions, SEND_LIMIT, str(tenant.user.id))
    async with tenant.may("integrations.manage") as db:
        await _at_once(db, webhook_id)
        db.add(
            WebhookDelivery(
                organisation_id=tenant.id,
                webhook_id=webhook_id,
                type="webhook.test",
                data={"organisation_id": str(tenant.id)},
            )
        )


@router.post(
    "/{webhook_id}/deliveries/{delivery_id}/send-again",
    status_code=202,
    operation_id="sendDeliveryAgain",
    summary="Send a message again, with the same id (who manages integrations)",
    description="Also one that was taken. Not while the webhook is paused (409 `webhook_paused`).",
    responses=problems(401, 403, 404, 409, 422, 429),
)
async def send_delivery_again(
    tenant: InOrganisation, webhook_id: UUID, delivery_id: UUID, sessions: Database
) -> None:
    await require(sessions, SEND_LIMIT, str(tenant.user.id))
    async with tenant.may("integrations.manage") as db:
        await _at_once(db, webhook_id)
        found = await db.scalar(
            update(WebhookDelivery)
            .where(
                WebhookDelivery.organisation_id == tenant.id,
                WebhookDelivery.webhook_id == webhook_id,
                WebhookDelivery.id == delivery_id,
            )
            .values(state="waiting", tries=0, next_at=func.now())
            .returning(WebhookDelivery.id)
        )
        if found is None:
            raise not_found()


async def _at_once(db: AsyncSession, webhook_id: UUID) -> None:
    """Somebody is waiting for it, so the webhook doesn't rest any longer."""
    webhook = await db.get(Webhook, webhook_id, with_for_update={"key_share": True})
    if webhook is None:
        raise not_found()
    if webhook.paused:
        raise Problem(409, "webhook_paused", "Let the webhook go on first.")
    webhook.rests_until = None
