"""Chargeweave's own API, for the tests that need more than OCPP."""

import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from chargeweave_simulator.building import Meter
from chargeweave_simulator.city import Added, City, Site, Van
from chargeweave_simulator.grid import ROTATIONS

AT_SITE = 10
# What guests have to reserve, in whole euros.
RESERVE = 60


@dataclass(frozen=True)
class Keys:
    """What meters of buildings and controllers of batteries report with, by the site's name."""

    meters: dict[str, Meter]
    batteries: dict[str, Meter]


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
        self._sites: list[str] = []

    def add(self, title: str, count: int, cards: int = 1) -> list[dict[str, Any]]:
        """Adds the stations, ten at each site, and cards."""

        def add_one(number: int) -> dict[str, Any]:
            name = f"sim-{self._run}-{number}"
            path = f"{self._base}/sites/{self._sites[number // AT_SITE]}/stations"
            return dict(self._call("POST", path, {"name": name, "identity": name}))

        try:
            for number in range(1, (count - 1) // AT_SITE + 2):
                site = {"name": f"{title} {number}", "address": "-"}
                self._sites.append(self._call("POST", f"{self._base}/sites", site)["id"])
            for number in range(cards):
                name = f"SIM-{self._run}-{number}"
                card = self._call("POST", f"{self._base}/cards", {"number": name, "label": name})
                self.cards.append(name)
                self._card_ids.append(card["id"])
            with ThreadPoolExecutor(20) as pool:
                return list(pool.map(add_one, range(count)))
        except BaseException:
            self.remove()
            raise

    def remove(self) -> None:
        """Removes what was added."""

        def remove_one(site: str) -> None:
            for station in self._call("GET", f"{self._base}/stations?site_id={site}"):
                self._call("DELETE", f"{self._base}/stations/{station['id']}")
            self._call("DELETE", f"{self._base}/sites/{site}")

        with ThreadPoolExecutor(20) as pool:
            list(pool.map(remove_one, self._sites))
        for card in self._card_ids:
            self._call("DELETE", f"{self._base}/cards/{card}")

    def settle(
        self, city: City, sites: list[Site], shift: timedelta = timedelta()
    ) -> tuple[dict[str, Added], Keys]:
        """Adds what the organisation doesn't have yet. Stations that are there get a new password
        meters and batteries a new key, since nobody can look up the old one."""
        keys = Keys({}, {})
        there = {site["name"]: site["id"] for site in self._call("GET", f"{self._base}/sites")}
        stations = self._stations()
        cards = {card["number"] for card in self._pages("/cards?limit=100")}
        for card in city.cards:
            if card.upper() not in cards:
                self._call("POST", f"{self._base}/cards", {"number": card, "label": card})

        def add_site(site: Site) -> None:
            position = {"latitude": site.latitude, "longitude": site.longitude}
            body = {"name": site.name, "address": site.address, "position": position}
            there[site.name] = self._call("POST", f"{self._base}/sites", body)["id"]

        def add_station(wanted: tuple[Site, int, str]) -> tuple[str, Added]:
            site, number, identity = wanted
            if known := stations.get(identity):
                path = f"{self._base}/stations/{known}"
                password = self._call("POST", f"{path}/password")["password"]
                return identity, self._find(known, password)
            path = f"{self._base}/sites/{there[site.name]}/stations"
            body = {"name": f"{site.name}, {number}", "identity": identity}
            added = self._call("POST", path, body)
            return identity, Added(added["id"], added["password"])

        def connect_to_grid(site: Site) -> None:
            path = f"{self._base}/sites/{there[site.name]}/circuits"
            wanted = {"name": "Main", "amps": site.grid_amps}
            circuits = self._call("GET", path) or [self._call("POST", path, wanted)]
            main = f"{self._base}/circuits/{circuits[0]['id']}"
            self._call("PUT", f"{main}/building", {"amps": site.building_amps or None})
            if site.building_amps:
                key = self._call("POST", f"{main}/meter-key")["key"]
                keys.meters[site.name] = Meter(f"{self._url}{main}/measurements", key)
            size = dict(zip(("kwh", "kw"), site.battery, strict=True)) if site.battery else None
            self._call("PUT", f"{main}/battery", {"battery": size})
            if size:
                key = self._call("POST", f"{main}/battery/key")["key"]
                keys.batteries[site.name] = Meter(f"{self._url}{main}/battery/reports", key)
            stay = dict(zip(("hours", "kwh"), site.stay, strict=True)) if site.stay else None
            self._call("PUT", f"{self._base}/sites/{there[site.name]}/stay", {"stay": stay})
            tariff = {"on_top": city.on_top, "fed_in": city.fed_in}
            self._call("PUT", f"{self._base}/sites/{there[site.name]}/tariff", tariff)
            for number, identity in enumerate(site.stations):
                wiring = {
                    "circuit_id": circuits[0]["id"],
                    "amps": site.station_amps,
                    "phases": ROTATIONS[number % len(ROTATIONS)],
                }
                path = f"{self._base}/stations/{added[identity].id}/wiring"
                self._call("PUT", path, {"wiring": wiring})

        with ThreadPoolExecutor(20) as pool:
            list(pool.map(add_site, [site for site in sites if site.name not in there]))
            wanted = [
                (site, number, identity)
                for site in sites
                for number, identity in enumerate(site.stations, 1)
            ]
            added = dict(pool.map(add_station, wanted))
            list(pool.map(connect_to_grid, [site for site in sites if site.grid_amps]))
            lists = self._price_lists(city)

            def choose_prices(site: Site) -> None:
                if site.price_list:
                    path = f"{self._base}/sites/{there[site.name]}/price-list"
                    self._call("PUT", path, {"price_list_id": lists[site.price_list]})

            list(pool.map(choose_prices, sites))
            for_guests = [site for site in sites if site.guests]
            if for_guests:
                self._let_guests_pay([there[site.name] for site in for_guests])
                codes = {
                    station["identity"]: station["guest_code"]
                    for station in self._call("GET", f"{self._base}/stations")
                }
                added = {
                    identity: replace(one, guest_code=codes[identity])
                    for identity, one in added.items()
                }

            def tell_outlet(wanted: tuple[Site, str]) -> None:
                """For drivers who look for a station on the public map."""
                site, identity = wanted
                kilowatts = site.kind.kilowatts
                outlet = {"kilowatts": kilowatts, "plug": "ccs" if kilowatts > 22 else "type_2"}
                path = f"{self._base}/stations/{added[identity].id}/outlet"
                self._call("PUT", path, {"outlet": outlet})

            told = [(site, identity) for site in for_guests for identity in site.stations]
            list(pool.map(tell_outlet, told))
            known = self._call("GET", f"{self._base}/vehicles")
            vehicles = {one["name"]: one["id"] for one in known}

            def add_van(wanted: tuple[Site, Van]) -> None:
                site, van = wanted
                path = f"{self._base}/vehicles"
                id = vehicles.get(van.name)
                if not id:
                    battery = round(van.model.battery_wh / 1000)
                    body = {"name": van.name, "battery_kwh": battery, "site_id": there[site.name]}
                    id = self._call("POST", path, body)["id"]
                leaves = van.timetable(city.timezone, shift)
                table = {"leaves_at": leaves, "percent": van.percent}
                self._call("PUT", f"{path}/{id}/timetable", {"timetable": table})
                # The server writes cards in capitals.
                if van.card.upper() not in cards:
                    card = {"number": van.card, "label": van.card, "vehicle_id": id}
                    self._call("POST", f"{self._base}/cards", card)

            list(pool.map(add_van, [(site, van) for site in sites for van in site.vans.values()]))

            def arrange(site: Site) -> None:
                """In two rows with a lane between them, unless somebody has arranged them."""
                there_now = self._call("GET", f"{self._base}/stations?site_id={there[site.name]}")
                if any(station["spot"] for station in there_now):
                    return
                half = (len(site.stations) + 1) // 2
                spots = [
                    {
                        "station_id": added[identity].id,
                        "column": number % half,
                        "row": number // half * 2,
                    }
                    for number, identity in enumerate(site.stations)
                ]
                path = f"{self._base}/sites/{there[site.name]}/plan"
                self._call("PUT", path, {"stations": spots})

            list(pool.map(arrange, [site for site in sites if site.vans]))
            return added, keys

    def _let_guests_pay(self, sites: list[str]) -> None:
        path = f"{self._base}/invoice-details"
        if self._call("GET", path) is None:
            seller = {
                "name": "Simulated Charging GmbH",
                "address": "Musterstraße 1\n30159 Hannover",
                "tax_number": "DE000000000",
                "prefix": "SIM-",
            }
            self._call("PUT", path, seller)
        for site in sites:
            self._call("PUT", f"{self._base}/sites/{site}/guests", {"reserve": RESERVE})

    def _price_lists(self, city: City) -> dict[str, str]:
        """Adds those that aren't there. The others stay as they are."""
        there = {one["name"]: one["id"] for one in self._call("GET", f"{self._base}/price-lists")}
        for one in city.price_lists:
            if one["name"] not in there:
                name, prices = one["name"], {key: one[key] for key in one if key != "name"}
                body = {"name": name, "prices": prices}
                there[name] = self._call("POST", f"{self._base}/price-lists", body)["id"]
        return there

    def clear(self, city: City, sites: list[Site]) -> None:
        """Takes the city away again, with every session at its stations."""
        stations = self._stations()
        ours = {identity for site in sites for identity in site.stations}
        names = {site.name for site in sites}
        # The server writes them in capitals.
        vans = [van for site in sites for van in site.vans.values()]
        cards = {card.upper() for card in [*city.cards, *(van.card for van in vans)]}
        van_names = {van.name for van in vans}
        with ThreadPoolExecutor(20) as pool:
            gone = [f"/stations/{id}" for identity, id in stations.items() if identity in ours]
            list(pool.map(self._delete, gone))
            # A site with other stations is not only ours.
            left = {station["site_id"] for station in self._call("GET", f"{self._base}/stations")}
            gone = [
                f"/sites/{site['id']}"
                for site in self._call("GET", f"{self._base}/sites")
                if site["name"] in names and site["id"] not in left
            ]
            gone += [
                f"/cards/{card['id']}"
                for card in self._pages("/cards?limit=100")
                if card["number"] in cards
            ]
            gone += [
                f"/vehicles/{one['id']}"
                for one in self._call("GET", f"{self._base}/vehicles")
                if one["name"] in van_names
            ]
            list(pool.map(self._delete, gone))
        # A list that somebody else uses stays, and so does the usual one if there are others.
        lists = self._call("GET", f"{self._base}/price-lists")
        named = {one["name"] for one in city.price_lists}
        free = [one for one in lists if one["name"] in named and not one["sites"] + one["stations"]]
        for one in sorted(free, key=lambda one: bool(one["usual"])):
            if not one["usual"] or len(free) == len(lists):
                self._delete(f"/price-lists/{one['id']}")

    def _stations(self) -> dict[str, str]:
        """The IDs of the organisation's stations, by what they call themselves."""
        stations = self._call("GET", f"{self._base}/stations")
        return {station["identity"]: station["id"] for station in stations}

    def _find(self, station: str, password: str) -> Added:
        path = f"{self._base}/charging-sessions?limit=20&station_id={station}"
        sessions = self._call("GET", path)
        ends = [session["ended_at"] for session in sessions]
        # If the server thinks that a car is still there, it leaves now.
        now = datetime.now(UTC)
        return Added(
            station,
            password,
            now if None in ends else max(map(datetime.fromisoformat, ends), default=None),
            sessions[0]["id"] if sessions else None,
        )

    def _pages(self, path: str, until: str | None = None) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        page = self._call("GET", self._base + path)
        while True:
            for one in page:
                if one["id"] == until:
                    return found
                found.append(one)
            if len(page) < 100:
                return found
            page = self._call("GET", f"{self._base}{path}&before={page[-1]['id']}")

    def _delete(self, path: str) -> None:
        self._call("DELETE", self._base + path)

    def sessions(self, station: str, after: str | None = None) -> list[dict[str, Any]]:
        """The newest first, down to the one after the given one."""
        path = f"/charging-sessions?limit=100&station_id={station}"
        return self._pages(path, until=after)

    def readings(self, session: str) -> list[dict[str, Any]]:
        return list(self._call("GET", f"{self._base}/charging-sessions/{session}/readings"))

    def costs(self, session: str) -> dict[str, Any] | None:
        """Once they are written down, which takes a moment. None without a price list."""
        path = f"{self._base}/charging-sessions/{session}/costs"
        for _ in range(30):
            costs = self._call("GET", path)
            if costs["price_list"] is None:
                return None
            if costs["results"]:
                return dict(costs)
            time.sleep(1)
        known = self._call("GET", f"{self._base}/charging-sessions/{session}")
        raise TimeoutError(f"the cost of session {session} was not written down: {known}")

    def payment(self, session: str) -> dict[str, Any] | None:
        """The guest's, if one has paid for it, once everything is done with it."""
        for _ in range(30):
            found = self._call("GET", f"{self._base}/payments?session_id={session}")
            if not found:
                return None
            if found[0]["state"] != "reserved":
                return dict(found[0])
            time.sleep(1)
        raise TimeoutError(f"session {session} was not paid")

    def booked(self, session: str) -> list[dict[str, Any]]:
        return list(self._call("GET", f"{self._base}/ledger?limit=100&session_id={session}"))

    def was_held(self, session: str) -> bool:
        """Whether load management let the car have nothing for some time."""
        reasons = self._call("GET", f"{self._base}/charging-sessions/{session}/reasons")
        return any(reason["least_amps"] == 0 for reason in reasons)

    def with_firmware(self, model: str) -> int:
        """How many stations of the model the server knows the firmware of."""
        return sum(
            version["stations"]
            for one in self._call("GET", f"{self._base}/firmware")
            if one["model"] == model
            for version in one["versions"]
        )

    def start_campaign(self, model: str, version: str, address: str) -> dict[str, Any]:
        """New firmware for all stations of the model, without a wait between the waves."""
        body = {
            "vendor": "Chargeweave",
            "model": model,
            "version": version,
            "address": address,
            "waves": [10, 50, 100],
            "wait_hours": 0,
            "most_failures": 2,
        }
        return dict(self._call("POST", f"{self._base}/firmware-campaigns", body))

    def campaign(self, id: str) -> dict[str, Any]:
        return dict(self._call("GET", f"{self._base}/firmware-campaigns/{id}"))

    def go_on(self, id: str) -> dict[str, Any]:
        path = f"{self._base}/firmware-campaigns/{id}/changes"
        return dict(self._call("POST", path, {"do": "go_on"}))

    def updates(self, id: str) -> list[dict[str, Any]]:
        """What became of each station."""
        found: list[dict[str, Any]] = []
        while True:
            path = f"{self._base}/firmware-campaigns/{id}/stations?skip={len(found)}"
            page = self._call("GET", path)
            found += page
            if len(page) < 100:
                return found

    def want_settings(self, model: str, settings: dict[str, str]) -> None:
        """Says what the settings of all stations of the model should be."""
        listed = [{"name": name, "value": value} for name, value in settings.items()]
        body = {"vendor": "Chargeweave", "model": model, "settings": listed}
        self._call("PUT", f"{self._base}/station-settings", body)

    def set_back(self, model: str) -> None:
        body = {"vendor": "Chargeweave", "model": model}
        self._call("POST", f"{self._base}/station-settings/set-back", body)

    def model_settings(self, model: str) -> list[dict[str, Any]]:
        """How many stations have which value."""
        models = self._call("GET", f"{self._base}/station-settings")
        return next((list(one["settings"]) for one in models if one["model"] == model), [])

    def station_settings(self, station: str) -> dict[str, str | None]:
        """What the station said about each setting it has."""
        found = self._call("GET", f"{self._base}/stations/{station}/settings")
        return {one["name"]: one["said"] for one in found if one["known"]}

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
