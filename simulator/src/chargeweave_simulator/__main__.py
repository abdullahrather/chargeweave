"""The command line: see --help."""

import argparse
import asyncio
import contextlib
import logging
import os
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from chargeweave_simulator.api import Api
from chargeweave_simulator.check import check
from chargeweave_simulator.city import SCENARIO, read
from chargeweave_simulator.guest import Phones
from chargeweave_simulator.load import load
from chargeweave_simulator.rollout import rollout
from chargeweave_simulator.station import Settings, Span, Station, Talk
from chargeweave_simulator.town import Town, run
from chargeweave_simulator.v16 import Talk16
from chargeweave_simulator.v21 import Talk21
from chargeweave_simulator.v201 import Talk201

VERSIONS: dict[str, type[Talk]] = {"1.6": Talk16, "2.0.1": Talk201, "2.1": Talk21}


def main() -> None:
    arguments = _parser().parse_args()
    # The library writes every message into the log.
    logging.basicConfig(format="%(asctime)s %(message)s", level=logging.INFO)
    logging.getLogger("ocpp").setLevel(logging.INFO if arguments.messages else logging.WARNING)
    with contextlib.suppress(KeyboardInterrupt):
        arguments.do(arguments)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chargeweave-simulator",
        description="Simulated charging stations and cars that speak OCPP 1.6, 2.0.1 and 2.1.",
    )
    parser.add_argument("--messages", action="store_true", help="show every OCPP message")
    commands = parser.add_subparsers(required=True, metavar="command")

    one = commands.add_parser(
        "run",
        help="run one charging station",
        description="Runs one charging station. Its password comes from STATION_PASSWORD.",
    )
    one.set_defaults(do=_run)
    one.add_argument("address", help="where it connects, without its identity: ws://…/ocpp/…")
    one.add_argument("identity")
    one.add_argument("--version", choices=VERSIONS, default="2.0.1", help="of OCPP (%(default)s)")
    one.add_argument("--points", type=int, default=2, help="charging points (%(default)s)")
    one.add_argument("--kilowatts", type=float, default=22, help="of each point (%(default)s)")
    one.add_argument("--outside", type=float, default=15, help="degrees Celsius (%(default)s)")
    one.add_argument("--cars", action="store_true", help="cars come and go by themselves")
    one.add_argument(
        "--card",
        action="append",
        help="a card the cars' drivers use; can be given again (SIM-1, SIM-2 and SIM-3)",
    )
    one.add_argument(
        "--speed", type=float, default=1, help="batteries fill this many times as fast"
    )
    one.add_argument(
        "--both-ways",
        action="store_true",
        help="cars can give something back when the server asks for it (only in OCPP 2.1)",
    )
    one.add_argument("--meter", type=float, default=10, help="seconds between readings")
    one.add_argument(
        "--trouble",
        action="store_true",
        help="the connection breaks now and then, answers get lost, and the clock is wrong",
    )
    one.add_argument("--seed", type=int, help="the same number brings the same cars")

    many = commands.add_parser(
        "load",
        help="connect many stations to a Chargeweave server and measure its answers",
        description="Adds stations to an organisation, connects them, measures, and removes them. "
        "Signs in with CHARGEWEAVE_EMAIL and CHARGEWEAVE_PASSWORD.",
    )
    many.set_defaults(do=_load)
    _add_server(many)
    many.add_argument("--stations", type=int, default=5000, help="%(default)s")
    many.add_argument("--per-second", type=float, default=100, help="new ones (%(default)s)")
    many.add_argument("--charging", type=float, default=0.2, help="share of them (%(default)s)")
    many.add_argument("--heartbeat", type=float, help="seconds, in place of the server's")
    many.add_argument("--meter", type=float, default=60, help="seconds between readings")
    many.add_argument("--seconds", type=float, default=120, help="to measure (%(default)s)")

    town = commands.add_parser(
        "city",
        help="run a whole city of stations at real speed",
        description="Adds the sites, stations and cards of a scenario to an organisation, or finds "
        "them there again, and lets cars come and go as they would at this time of the day, until "
        "Ctrl+C. Signs in like load does.",
    )
    town.set_defaults(do=_city)
    _add_server(town)
    town.add_argument("--scenario", type=Path, default=SCENARIO, help="a file (%(default)s)")
    town.add_argument("--size", type=int, default=1, help="this many times as many sites")
    town.add_argument(
        "--at",
        type=datetime.fromisoformat,
        help="as if it were this time there, such as 2027-01-08T17:30; the server is told the "
        "real time",
    )
    town.add_argument("--per-second", type=float, default=100, help="connect (%(default)s)")
    town.add_argument("--meter", type=float, default=60, help="seconds between readings")
    town.add_argument("--seconds", type=float, help="end after this long")
    town.add_argument(
        "--check",
        action="store_true",
        help="in the end, compare every session and reading with the server's, like check does",
    )
    town.add_argument(
        "--cut",
        type=float,
        default=0,
        metavar="SHARE",
        help="halfway through the --seconds, cut the connections of this share of the stations "
        "for a minute, such as 0.2",
    )
    town.add_argument("--remove", action="store_true", help="take the city away again, and exit")

    test = commands.add_parser(
        "check",
        help="compare what stations with trouble did with what the server knows",
        description="Adds stations to an organisation. Their connections break, answers get lost "
        "and clocks are wrong while cars come and go. Then compares every session and reading "
        "with the server's, and removes the stations. Signs in like load does. "
        "Exits with 1 if something differs, and then leaves the stations where they are.",
    )
    test.set_defaults(do=_check)
    _add_server(test)
    test.add_argument("--stations", type=int, default=10, help="%(default)s")
    test.add_argument("--seconds", type=float, default=60, help="cars come (%(default)s)")
    test.add_argument("--seed", type=int, help="the same number brings the same cars and trouble")

    update = commands.add_parser(
        "update",
        help="have the server give stations new firmware, and compare what became of them",
        description="Adds stations to an organisation, some of which can't take new firmware, and "
        "starts a campaign for them. Then compares each station with what the server says, and "
        "removes the stations. Signs in like load does. Exits with 1 if something differs, and "
        "then leaves the stations where they are.",
    )
    update.set_defaults(do=_update)
    _add_server(update)
    update.add_argument("--stations", type=int, default=30, help="%(default)s")
    update.add_argument("--bad", type=int, default=3, help="can't take it (%(default)s)")
    return parser


def _add_server(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("organisation", help="the ID of the organisation the stations are added to")
    parser.add_argument("--api", default="http://localhost:8400")
    parser.add_argument("--gateway", default="ws://localhost:8401")


def _sign_in(arguments: argparse.Namespace) -> Api:
    return Api(
        arguments.api,
        _secret("CHARGEWEAVE_EMAIL"),
        _secret("CHARGEWEAVE_PASSWORD"),
        arguments.organisation,
    )


def _run(arguments: argparse.Namespace) -> None:
    settings = Settings(
        points=arguments.points,
        power_w=arguments.kilowatts * 1000,
        outside_c=arguments.outside,
        speed=arguments.speed,
        meter_seconds=arguments.meter,
        cars=arguments.cars,
        outages=arguments.trouble,
        lost_answers=0.1 if arguments.trouble else 0,
        wrong_clock=arguments.trouble,
        both_ways=arguments.both_ways,
    )
    if arguments.card:
        settings.cards = arguments.card
    chance = random.Random(arguments.seed)  # noqa: S311
    station = Station(arguments.identity, settings, VERSIONS[arguments.version], chance)
    asyncio.run(station.run(arguments.address, _secret("STATION_PASSWORD")))


def _load(arguments: argparse.Namespace) -> None:
    logging.getLogger("chargeweave_simulator").setLevel(logging.WARNING)
    api = _sign_in(arguments)
    stations = api.add("Load test", arguments.stations)
    try:
        report = asyncio.run(
            load(
                f"{arguments.gateway}/ocpp/{arguments.organisation}",
                stations,
                list(VERSIONS.values()),
                card=api.cards[0],
                per_second=arguments.per_second,
                charging=arguments.charging,
                seconds=arguments.seconds,
                settings=Settings(
                    points=1,
                    meter_seconds=arguments.meter,
                    heartbeat_seconds=arguments.heartbeat,
                ),
            )
        )
        print(report)
    finally:
        api.remove()


def _city(arguments: argparse.Namespace) -> None:
    logging.getLogger("chargeweave_simulator").setLevel(logging.ERROR)
    try:
        city = read(arguments.scenario)
    except ValueError as error:
        sys.exit(str(error))
    sites = city.sites(arguments.size)
    api = _sign_in(arguments)
    if arguments.remove:
        api.clear(city, sites)
        return
    shift = timedelta()
    if arguments.at:
        shift = arguments.at.replace(tzinfo=city.timezone) - datetime.now(UTC)
    added, keys = api.settle(city, sites, shift)
    cut = {}
    if arguments.cut:
        if not arguments.seconds:
            sys.exit("--cut needs --seconds.")
        half = datetime.now(UTC) + timedelta(seconds=arguments.seconds / 2)
        unlucky = random.Random(city.seed).sample(  # noqa: S311
            sorted(added), round(arguments.cut * len(added))
        )
        cut = dict.fromkeys(unlucky, Span(half, half + timedelta(minutes=1)))
    town = Town(
        address=f"{arguments.gateway}/ocpp/{arguments.organisation}",
        city=city,
        added=added,
        keys=keys,
        versions=list(VERSIONS.values()),
        shift=shift,
        per_second=arguments.per_second,
        meter_seconds=arguments.meter,
        cut=cut,
        phones=Phones(arguments.api) if any(site.guests for site in sites) else None,
        api=api if arguments.check else None,
    )
    print(f"{len(town.added)} stations at {len(sites)} sites. Ctrl+C ends it.", flush=True)
    result = run(town, sites, arguments.seconds)
    if result:
        print(result.report)
        longest = sorted(result.grid.overloads, key=lambda one: one.seconds, reverse=True)
        if wrong := result.differences + [str(one) for one in longest if not one.cut_off]:
            sys.exit("\n".join(wrong[:100]))


def _check(arguments: argparse.Namespace) -> None:
    logging.getLogger("chargeweave_simulator").setLevel(logging.ERROR)
    seed = random.randrange(1_000_000) if arguments.seed is None else arguments.seed  # noqa: S311
    print(f"Seed {seed}")
    api = _sign_in(arguments)
    stations = api.add("Check", arguments.stations, cards=3)
    try:
        result = asyncio.run(
            check(
                f"{arguments.gateway}/ocpp/{arguments.organisation}",
                api,
                stations,
                list(VERSIONS.values()),
                seconds=arguments.seconds,
                seed=seed,
            )
        )
    except BaseException:
        api.remove()
        raise
    print(result.report)
    if result.differences:
        sys.exit("\n".join(result.differences))
    api.remove()


def _update(arguments: argparse.Namespace) -> None:
    logging.getLogger("chargeweave_simulator").setLevel(logging.ERROR)
    api = _sign_in(arguments)
    stations = api.add("Update", arguments.stations, cards=0)
    try:
        report, differences = asyncio.run(
            rollout(
                f"{arguments.gateway}/ocpp/{arguments.organisation}",
                api,
                stations,
                list(VERSIONS.values()),
                bad=arguments.bad,
            )
        )
    except BaseException:
        api.remove()
        raise
    print(report)
    if differences:
        sys.exit("\n".join(differences))
    print("The server says the same of every station.")
    api.remove()


def _secret(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"Please set {name}.")
    return value


if __name__ == "__main__":
    main()
