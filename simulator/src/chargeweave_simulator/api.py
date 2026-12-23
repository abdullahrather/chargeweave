"""Chargeweave's own API, for the tests that need more than OCPP."""

import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any


class Api:
    """The few calls the tests need: add stations, remove them, and read what is known of them."""

    def __init__(self, url: str, email: str, password: str, organisation: str) -> None:
        self._url = url.rstrip("/")
        self._headers = {"Content-Type": "application/json"}
        token = self._call("POST", "/auth/sign-in", {"email": email, "password": password})["token"]
        self._headers["Authorization"] = f"Bearer {token}"
        self._base = f"/organisations/{organisation}"
        self._run = f"{int(time.time())}"
        self.cards: list[str] = []
        self._card_ids: list[str] = []

    def add(self, title: str, count: int, cards: int = 1) -> tuple[str, list[dict[str, Any]]]:
        site = self._call("POST", f"{self._base}/sites", {"name": title, "address": "-"})
        path = f"{self._base}/sites/{site['id']}/stations"

        def add_one(number: int) -> dict[str, Any]:
            name = f"sim-{self._run}-{number}"
            return dict(self._call("POST", path, {"name": name, "identity": name}))

        try:
            for number in range(cards):
                name = f"SIM-{self._run}-{number}"
                card = self._call("POST", f"{self._base}/cards", {"number": name, "label": name})
                self.cards.append(name)
                self._card_ids.append(card["id"])
            with ThreadPoolExecutor(20) as pool:
                return site["id"], list(pool.map(add_one, range(count)))
        except BaseException:
            self.remove(site["id"])
            raise

    def remove(self, site: str) -> None:
        stations = self._call("GET", f"{self._base}/stations?site_id={site}")
        with ThreadPoolExecutor(20) as pool:
            paths = [f"{self._base}/stations/{station['id']}" for station in stations]
            list(pool.map(lambda path: self._call("DELETE", path), paths))
        self._call("DELETE", f"{self._base}/sites/{site}")
        for card in self._card_ids:
            self._call("DELETE", f"{self._base}/cards/{card}")

    def sessions(self, station: str) -> list[dict[str, Any]]:
        path = f"{self._base}/charging-sessions?limit=100&station_id={station}"
        found = page = self._call("GET", path)
        while len(page) == 100:
            page = self._call("GET", f"{path}&before={page[-1]['id']}")
            found += page
        return list(found)

    def readings(self, session: str) -> list[dict[str, Any]]:
        return list(self._call("GET", f"{self._base}/charging-sessions/{session}/readings"))

    def _call(self, method: str, path: str, body: Any = None) -> Any:
        request = urllib.request.Request(  # noqa: S310  # the address is the user's own
            self._url + path,
            None if body is None else json.dumps(body).encode(),
            self._headers,
            method=method,
        )
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            answer = response.read()
        return json.loads(answer) if answer else None
