"""Pages hear when something happens at a station."""

import asyncio
import json
from typing import Any
from uuid import UUID, uuid4

import pytest

from chargeweave import changes
from chargeweave.changes import CHANNEL, Announcer, Changes
from chargeweave.database import Sessions
from chargeweave.notifications import listen

from .conftest import Api
from .test_gateway import BOOT_16, Charger, Setup, setup

__all__ = ["setup"]

HERE, ELSEWHERE = uuid4(), uuid4()


def test_followers_hear_of_their_organisation_only() -> None:
    async def scenario() -> None:
        followed = Changes()
        with followed.follow(HERE) as one, followed.follow(HERE) as other:
            followed.hear(f"{HERE}:a {ELSEWHERE}:b {HERE}:c")
            followed.hear(f"{HERE}:a")
            assert await one.news() == ["a", "c"]
            assert await other.news() == ["a", "c"]
            with pytest.raises(TimeoutError):
                async with asyncio.timeout(0.05):
                    await one.news()
        assert not followed._followers

    asyncio.run(scenario())


def test_changes_are_announced_together_and_in_parts(
    api: Api, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(changes, "EVERY", 0.05)
    heard: list[str] = []
    many = {(HERE, uuid4()) for _ in range(250)}

    async def scenario(sessions: Sessions) -> None:
        ready = asyncio.Event()
        listening = asyncio.create_task(listen(database_url, {CHANNEL: heard.append}, ready))
        await ready.wait()
        announcer = Announcer(sessions)
        for _ in range(3):
            for organisation, station in many:
                announcer.changed(organisation, station)
        announcing = asyncio.create_task(announcer.run())
        async with asyncio.timeout(5):
            while len(heard) < 3:  # noqa: ASYNC110
                await asyncio.sleep(0.02)
        announcing.cancel()
        listening.cancel()

    api.in_server(scenario)
    assert {tuple(map(UUID, name.split(":"))) for part in heard for name in part.split()} == many
    assert len(heard) == 3


def test_the_stream_tells_what_happens_at_the_gateway(
    setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(changes, "MOST_SECONDS", 3.0)
    monkeypatch.setattr(changes, "QUIET_SECONDS", 0.5)

    async def scenario() -> None:
        following = asyncio.create_task(asyncio.to_thread(follow, setup))
        await asyncio.sleep(0.5)
        async with setup.connect() as socket:
            await Charger(socket).call("BootNotification", BOOT_16)
        text = await following
        assert ": still here" in text
        events = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]
        assert events
        assert all(event == {"stations": [setup.station["id"]]} for event in events)

    setup.run(scenario)


def follow(setup: Setup) -> str:
    client: Any = setup.api._client
    headers = {"Authorization": f"Bearer {setup.token}"}
    answer = client.get(f"{setup.base}/changes", headers=headers)
    assert answer.headers["content-type"].startswith("text/event-stream")
    return str(answer.text)
