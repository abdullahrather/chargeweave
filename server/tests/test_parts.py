"""Spare parts: how many are where, and which a ticket used."""

from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine

from .conftest import Api
from .test_alarms import Network
from .test_checklists import call
from .test_tickets import add, change


@pytest.fixture
def network(api: Api, owner: Engine) -> Network:
    token = api.account("mira@example.com")
    network = Network(api, owner, token, f"/organisations/{api.organisation(token)}")
    network.station("One")
    return network


def part(network: Network, name: str = "Cable", **more: Any) -> str:
    return str(call(network, "POST", "/parts", {"name": name, **more}, 201)["id"])


def place(network: Network, name: str) -> str:
    return str(call(network, "POST", "/part-places", {"name": name}, 201)["id"])


def move(network: Network, kind: str, part: str, place: str, count: int, **more: Any) -> Any:
    path = f"/part-movements/{more.pop('id', uuid4())}"
    want = more.pop("want", 200)
    body = {"kind": kind, "part_id": part, "place_id": place, "count": count, **more}
    return call(network, "PUT", path, body, want)


def stock(answer: Any) -> dict[str, int]:
    return {there["place_id"]: there["count"] for there in answer["stock"]}


def test_the_stock_follows_from_what_was_moved(network: Network) -> None:
    cable, store, van = (
        part(network, few=3, number=" AB-7 "),
        place(network, "A"),
        place(network, "B"),
    )
    [empty] = call(network, "GET", "/parts")
    assert (empty["number"], empty["count"], empty["running_out"]) == ("AB-7", 0, True)
    assert stock(move(network, "arrived", cable, store, 10)) == {store: 10}
    assert stock(move(network, "moved", cable, store, 4, to_place_id=van)) == {store: 6, van: 4}
    assert stock(move(network, "removed", cable, store, 1, note="Broken")) == {store: 5, van: 4}
    counted = move(network, "counted", cable, van, 0)
    assert stock(counted) == {store: 5}
    assert not counted["running_out"]
    assert move(network, "counted", cable, store, 3)["running_out"]
    assert call(network, "GET", "/parts") == [move(network, "counted", cable, store, 3)]

    told = call(network, "GET", f"/part-movements?part_id={cable}")
    assert [(m["kind"], m["place"], m["to_place"], m["change"]) for m in told] == [
        ("counted", "A", None, 0),
        ("counted", "A", None, -2),
        ("counted", "B", None, -4),
        ("removed", "A", None, -1),
        ("moved", "A", "B", -4),
        ("arrived", "A", None, 10),
    ]
    assert told[3]["note"] == "Broken"


def test_no_more_can_be_moved_than_there_are(network: Network) -> None:
    cable, store, van = part(network), place(network, "Store"), place(network, "Van")
    move(network, "arrived", cable, store, 5)
    for kind, more in (("moved", {"to_place_id": van}), ("removed", {})):
        assert move(network, kind, cable, store, 6, want=409, **more)["code"] == "too_few"
    # Also not if several people try it at the same time.
    with ThreadPoolExecutor(4) as pool:
        codes = list(
            pool.map(
                lambda _: network.api.call(
                    "PUT",
                    f"{network.base}/part-movements/{uuid4()}",
                    {"kind": "removed", "part_id": cable, "place_id": store, "count": 2},
                    network.token,
                )[0],
                range(4),
            )
        )
    assert sorted(codes) == [200, 200, 409, 409]
    body = {"kind": "arrived", "part_id": cable, "place_id": store, "count": 1}
    for wrong in (
        {"kind": "moved"},
        {"kind": "moved", "to_place_id": store},
        {"to_place_id": van},
        {"count": 0},
    ):
        call(network, "PUT", f"/part-movements/{uuid4()}", body | wrong, 422)


def test_a_movement_sent_again_happens_once(network: Network) -> None:
    cable, store, sent = part(network), place(network, "Store"), str(uuid4())
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _: move(network, "arrived", cable, store, 5, id=sent), range(4)))
    assert stock(call(network, "GET", "/parts")[0]) == {store: 5}


def test_a_ticket_uses_parts_and_gives_them_back(network: Network) -> None:
    cable, van, used = part(network, number="AB-7"), place(network, "Van"), str(uuid4())
    move(network, "arrived", cable, van, 1)
    ticket = add(network)
    path = f"/tickets/{ticket['id']}/parts/{used}"
    body = {"part_id": cable, "place_id": van, "count": 3}
    # It has been put in, so it counts, although there was only one.
    call(network, "PUT", path, body)
    [line] = call(network, "PUT", path, body)["parts"]
    assert (line["id"], line["part"], line["number"], line["place"], line["count"]) == (
        used,
        "Cable",
        "AB-7",
        "Van",
        3,
    )
    assert line["by"]
    assert stock(call(network, "GET", "/parts")[0]) == {van: -2}
    told = call(network, "GET", "/part-movements")[0]
    assert (told["kind"], told["ticket_number"]) == ("used", ticket["number"])

    for _ in range(2):
        assert call(network, "DELETE", path)["parts"] == []
    # What was given back stays so, even if the use is sent once more.
    assert call(network, "PUT", path, body)["parts"] == []
    assert stock(call(network, "GET", "/parts")[0]) == {van: 1}

    other = add(network, title="Another one")
    call(network, "DELETE", f"/tickets/{other['id']}/parts/{used}", want=404)
    change(network, ticket, state="done")
    late = call(network, "PUT", f"/tickets/{ticket['id']}/parts/{uuid4()}", body, 409)
    assert late["code"] == "ticket_done"


def test_only_what_is_empty_can_be_deleted(network: Network) -> None:
    cable, van = part(network), place(network, "Van")
    move(network, "arrived", cable, van, 1)
    for path in (f"/parts/{cable}", f"/part-places/{van}"):
        assert call(network, "DELETE", path, want=409)["code"] == "parts_left"
    move(network, "removed", cable, van, 1)
    call(network, "DELETE", f"/parts/{cable}", want=204)
    call(network, "DELETE", f"/part-places/{van}", want=204)
    assert call(network, "GET", "/parts") == call(network, "GET", "/part-places") == []
    move(network, "arrived", cable, van, 1, want=404)
    # What happened stays, and the names are free again.
    assert [m["part"] for m in call(network, "GET", "/part-movements")] == ["Cable", "Cable"]
    part(network)
    place(network, "Van")


@pytest.mark.parametrize("gone", ["part", "place"])
def test_a_use_counts_even_if_the_part_or_place_was_deleted_meanwhile(
    network: Network, gone: str
) -> None:
    cable, van, ticket = part(network), place(network, "Van"), add(network)
    path = f"/parts/{cable}" if gone == "part" else f"/part-places/{van}"
    call(network, "DELETE", path, want=204)
    use = f"/tickets/{ticket['id']}/parts/{uuid4()}"
    [line] = call(network, "PUT", use, {"part_id": cable, "place_id": van, "count": 1})["parts"]
    assert (line["part"], line["place"]) == ("Cable", "Van")
    # A place that is gone has no stock.
    assert [stock(there) for there in call(network, "GET", "/parts")] == (
        [] if gone == "part" else [{}]
    )
    assert call(network, "DELETE", use)["parts"] == []


def test_names_are_there_once(network: Network) -> None:
    part(network)
    place(network, "Van")
    other, store = part(network, "Plug"), place(network, "Store")
    same = {"name": "Cable"}
    assert call(network, "POST", "/parts", same, 409)["code"] == "part_known"
    assert call(network, "PUT", f"/parts/{other}", same, 409)["code"] == "part_known"
    assert call(network, "POST", "/part-places", {"name": "Van"}, 409)["code"] == "place_known"
    path = f"/part-places/{store}"
    assert call(network, "PUT", path, {"name": "Van"}, 409)["code"] == "place_known"
    assert call(network, "PUT", path, {"name": "Shed"})["name"] == "Shed"
