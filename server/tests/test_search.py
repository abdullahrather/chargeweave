"""Finding things by the words people remember."""

from typing import Any

import pytest
from sqlalchemy import Engine, text

from .conftest import Api


@pytest.fixture
def found(api: Api, owner: Engine) -> Any:
    """Searches as someone with a role, in an organisation with a few things."""
    mira = api.account("mira@example.com")
    organisation = api.organisation(mira)
    base = f"/organisations/{organisation}"
    for site, address, names in (
        ("Harbour", "Kai 1, 24103 Kiel", ("Deck 1", "Deck 2")),
        ("Depot", "Werftweg 12, 24148 Kiel", ("Van bay", "Deck of cards 100%")),
    ):
        site_id = api.post(f"{base}/sites", 201, mira, name=site, address=address)["id"]
        for name in names:
            identity = f"NL-{site[0]}-{names.index(name)}"
            path = f"{base}/sites/{site_id}/stations"
            api.post(path, 201, mira, name=name, identity=identity)
    api.post(f"{base}/cards", 201, mira, number="04A1B2", label="Van 7")
    api.post(f"{base}/vehicles", 201, mira, name="Van 7 of Jonas", plate="KI-NL 7")
    with owner.begin() as db:
        for name, serial in (("Deck 1", "SN-12"), ("Deck 2", "SN-778")):
            query = text("UPDATE stations SET serial_number = :serial WHERE name = :name")
            db.execute(query, {"serial": serial, "name": name})
    # Something with the same name elsewhere.
    other = api.organisation(mira, "Other")
    api.post(f"/organisations/{other}/sites", 201, mira, name="Harbour", address="Far away")
    tokens = {
        "owner": mira,
        "viewer": api.join(mira, organisation, "lena@example.com", "viewer"),
    }

    def search(words: str, role: str = "owner") -> list[tuple[str, str]]:
        status, hits = api.call("GET", f"{base}/search?q={words}", token=tokens[role])
        assert status == 200, hits
        return [(hit["kind"], hit["name"]) for hit in hits]

    return search


@pytest.mark.parametrize(
    ("words", "names"),
    [
        ("harbour", ["Deck 1", "Deck 2", "Harbour"]),
        # The first has a 2 only in its serial number.
        ("HARB%20deck%202", ["Deck 2", "Deck 1"]),
        ("NL-D-0", ["Van bay"]),
        ("sn-778", ["Deck 2"]),
        ("24148", ["Depot"]),
        ("04a1", ["Van 7"]),
        ("van", ["Van bay", "Van 7 of Jonas", "Van 7"]),
        ("ki-nl%207", ["Van 7 of Jonas"]),
        ("100%25", ["Deck of cards 100%"]),  # not everything, as it would mean in SQL
        ("nowhere", []),
    ],
)
def test_all_words_have_to_match(found: Any, words: str, names: list[str]) -> None:
    assert [name for _, name in found(words)] == names


def test_what_starts_like_that_comes_first(found: Any) -> None:
    assert [name for _, name in found("de")] == [
        "Deck 1",
        "Deck 2",
        "Deck of cards 100%",
        "Van bay",
        "Depot",
    ]


def test_viewers_find_no_cards(found: Any) -> None:
    assert ("card", "Van 7") in found("van")
    assert found("van", "viewer") == [("station", "Van bay"), ("vehicle", "Van 7 of Jonas")]
    assert found("04A1", "viewer") == []


def test_there_has_to_be_something_to_look_for(api: Api) -> None:
    mira = api.account("mira@example.com")
    path = f"/organisations/{api.organisation(mira)}/search"
    for query in ("", "?q=", "?q=%20%20"):
        assert api.call("GET", path + query, token=mira)[0] == 422
