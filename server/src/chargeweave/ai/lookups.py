"""What the AI may look up: some of what the API itself answers, as the person who asks.

It is asked for over the API's own way in, with the person's own sign-in, so that nobody learns
from the AI what they couldn't see themselves. All of it only reads.
"""

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote
from uuid import UUID

import httpx2
from fastapi import FastAPI

from chargeweave.ai.model import Tool
from chargeweave.messages import without_cards
from chargeweave.permissions import Permission, Permissions
from chargeweave.prices import MARKET

# Operations of the API. Who doesn't have the permission isn't offered them.
OFFERED: dict[str, Permission | None] = {
    "search": None,
    "listSites": None,
    "listStations": None,
    "getStation": None,
    "listStationSettings": None,
    "listMessages": "stations.operate",
    "listFirmware": "firmware.manage",
    "getUsage": None,
    "getForecast": None,
    "planGrowth": None,
    "getUptime": None,
    "getSiteUptime": None,
    "listDowntimes": None,
    "listMaintenance": None,
    "listAlarms": None,
    "listTickets": None,
    "getTicket": None,
    "listChargingSessions": None,
    "getChargingSession": None,
    "listPowerReasons": None,
    "getSitePower": None,
    "getReadiness": "business.see",
    "listVehicles": "business.see",
    "getSessionCosts": "business.see",
    "listRevenue": "business.see",
    "listPriceLists": "business.see",
}
# Who a person is, and what one could charge with, is nobody's business outside.
KEPT_BACK = frozenset(
    {
        "answered_by",
        "assigned_to",
        "assignee",
        "by",
        "card",
        "card_number",
        "cards",
        "guest_code",
        "person",
        "photos",
        "plate",
        "taken_by",
    }
)
# In characters. A model reads about four of them as one token.
MOST = 60_000


# Models overlook that a time is in UTC.
_TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)")
# And they say kWh when they were given Wh, a thousand times too much.
_IN_WATTS = re.compile(r"\b(\w+)_(wh|w)\b")


@dataclass(frozen=True)
class _Operation:
    path: str
    in_path: frozenset[str]
    in_query: frozenset[str]
    tool: Tool


class Lookups:
    def __init__(self, app: FastAPI) -> None:
        self._app = app
        self._operations = _read(app.openapi())

    def offered(self, permissions: Permissions) -> list[Tool]:
        return [
            self._operations[name].tool
            for name, needed in OFFERED.items()
            if needed is None or needed in permissions
        ]

    async def look_up(
        self, name: str, arguments: Any, organisation_id: UUID, authorization: str
    ) -> tuple[bool, Any]:
        """Whether it worked, and what was found, or what was wrong."""
        operation = self._operations.get(name)
        if operation is None:
            return False, f"There is no {name}."
        if not isinstance(arguments, dict):
            return False, "The arguments aren't a JSON object."
        given = {key: value for key, value in arguments.items() if value is not None}
        if unknown := given.keys() - operation.in_path - operation.in_query:
            return False, f"{name} doesn't take {', '.join(sorted(unknown))}."
        if missing := operation.in_path - given.keys():
            return False, f"{name} needs {', '.join(sorted(missing))}."
        path = operation.path.replace("{organisation_id}", str(organisation_id))
        for key in operation.in_path:
            try:
                path = path.replace(f"{{{key}}}", quote(str(UUID(str(given[key])))))
            except ValueError:
                return False, f"{key} has to be an id that another lookup gave."
        query = {key: _written(value) for key, value in given.items() if key in operation.in_query}
        # Whatever goes wrong inside is a 500 here, as it would be for anybody else.
        inside = httpx2.ASGITransport(self._app, raise_app_exceptions=False)
        async with httpx2.AsyncClient(transport=inside, base_url="http://api") as client:
            answer = await client.get(path, params=query, headers={"Authorization": authorization})
        if answer.status_code != 200:
            return False, answer.text[:2000]
        found = answer.json()
        if name == "listMessages":
            found = [_without_numbers(message) for message in found]
        return _shortened(_public(found))


def _written(value: Any) -> str:
    return json.dumps(value) if isinstance(value, bool) else str(value)


def _without_numbers(message: dict[str, Any]) -> dict[str, Any]:
    """Whoever asks: in what stations say, card numbers are in the middle of the text."""
    answer = message["answer"]
    asked, answered = without_cards(message["content"], answer and answer["content"])
    return message | {"content": asked, "answer": answer and answer | {"content": answered}}


def _public(value: Any) -> Any:
    if isinstance(value, list):
        # The search finds cards too, by their numbers.
        return [
            _public(one)
            for one in value
            if not (isinstance(one, dict) and one.get("kind") == "card")
        ]
    if isinstance(value, dict):
        return dict(
            _in_thousands(key, _public(one)) for key, one in value.items() if key not in KEPT_BACK
        )
    return value


def _in_thousands(key: str, value: Any) -> tuple[str, Any]:
    if not _IN_WATTS.fullmatch(key):
        return key, value
    return _renamed(key), None if value is None else round(value / 1000, 3)


def _renamed(text: str) -> str:
    return _IN_WATTS.sub(r"\1_k\2", text)


def by_our_clock(text: str) -> str:
    """For the model, which takes any time for the time of day, also in what stations say."""

    def ours(found: re.Match[str]) -> str:
        try:
            return datetime.fromisoformat(found[0]).astimezone(MARKET).isoformat(timespec="seconds")
        except ValueError, OverflowError:  # a station may write anything
            return found[0]

    return _TIME.sub(ours, text)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _shortened(value: Any) -> tuple[bool, Any]:
    if (length := len(_json(value))) <= MOST:
        return True, value
    if not isinstance(value, list):
        return False, "That is too much to read at once. Ask for less, such as fewer days."
    shown = value
    cut: dict[str, Any] = {}
    while length > MOST:
        shown = shown[: len(shown) // 2]
        cut = {"first": shown, "left_out": len(value) - len(shown)}
        length = len(_json(cut))
    return True, cut


def _read(contract: Mapping[str, Any]) -> dict[str, _Operation]:
    schemas = contract["components"]["schemas"]
    found = {}
    for path, methods in contract["paths"].items():
        operation = methods.get("get", {})
        name = operation.get("operationId")
        if name not in OFFERED:
            continue
        parameters = [p for p in operation["parameters"] if p["name"] != "organisation_id"]
        fields = "\n".join(
            dict.fromkeys(
                f"- {key}: {' '.join(description.split())}"
                for key, description in _fields(
                    operation["responses"]["200"]["content"]["application/json"]["schema"],
                    schemas,
                    frozenset(),
                )
            )
        )
        description = ". ".join(
            part.rstrip(".")
            for part in (operation["summary"], operation.get("description"))
            if part
        )
        found[name] = _Operation(
            path=path,
            in_path=frozenset(p["name"] for p in parameters if p["in"] == "path"),
            in_query=frozenset(p["name"] for p in parameters if p["in"] == "query"),
            tool=Tool(
                name=name,
                description=_renamed(
                    f"{description}." + (f"\nIn the answer:\n{fields}" if fields else "")
                ),
                schema={
                    "type": "object",
                    "properties": {
                        p["name"]: _simple(p["schema"], schemas)
                        | ({"description": p["description"]} if "description" in p else {})
                        for p in parameters
                    },
                    "required": [p["name"] for p in parameters if p.get("required")],
                    "additionalProperties": False,
                },
            ),
        )
    return found


def resolved(schema: dict[str, Any]) -> dict[str, Any]:
    """With everything where it is used: small models don't follow references."""
    definitions = schema.get("$defs", {})

    def put_in(value: Any) -> Any:
        if isinstance(value, list):
            return [put_in(one) for one in value]
        if not isinstance(value, dict):
            return value
        if reference := value.get("$ref"):
            rest = {key: one for key, one in value.items() if key != "$ref"}
            return put_in(definitions[reference.rsplit("/", 1)[-1]]) | put_in(rest)
        return {key: put_in(one) for key, one in value.items() if key != "$defs"}

    whole: dict[str, Any] = put_in(schema)
    return whole


def _simple(schema: Mapping[str, Any], schemas: Mapping[str, Any]) -> dict[str, Any]:
    """Without titles, and without null: what isn't needed can be left out."""
    if choices := schema.get("anyOf"):
        schema = next(one for one in choices if one.get("type") != "null")
    if reference := schema.get("$ref"):
        schema = schemas[reference.rsplit("/", 1)[-1]]
    return {key: value for key, value in schema.items() if key not in ("title", "anyOf")}


def _fields(
    schema: Mapping[str, Any], schemas: Mapping[str, Any], inside: frozenset[str]
) -> Iterable[tuple[str, str]]:
    """The fields of an answer that the contract explains."""
    if reference := schema.get("$ref"):
        name = reference.rsplit("/", 1)[-1]
        if name not in inside:
            yield from _fields(schemas[name], schemas, inside | {name})
        return
    for choice in schema.get("anyOf", []):
        yield from _fields(choice, schemas, inside)
    if items := schema.get("items"):
        yield from _fields(items, schemas, inside)
    for key, field in schema.get("properties", {}).items():
        if key in KEPT_BACK:
            continue
        if "description" in field:
            yield key, field["description"]
        yield from _fields(field, schemas, inside)
