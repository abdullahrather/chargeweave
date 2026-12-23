"""The command line: see --help."""

import argparse
import asyncio
import contextlib
import logging
import os
import random
import sys

from chargeweave_simulator.load import Api, load
from chargeweave_simulator.station import Settings, Station, Talk
from chargeweave_simulator.v16 import Talk16
from chargeweave_simulator.v201 import Talk201

VERSIONS: dict[str, type[Talk]] = {"1.6": Talk16, "2.0.1": Talk201}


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
        description="Simulated charging stations and cars that speak OCPP 1.6 and 2.0.1.",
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
    one.add_argument("--cars", action="store_true", help="cars come and go by themselves")
    one.add_argument(
        "--card",
        action="append",
        help="a card the cars' drivers use; can be given again (SIM-1, SIM-2 and SIM-3)",
    )
    one.add_argument(
        "--speed", type=float, default=1, help="batteries fill this many times as fast"
    )
    one.add_argument("--meter", type=float, default=10, help="seconds between readings")
    one.add_argument("--seed", type=int, help="the same number brings the same cars")

    many = commands.add_parser(
        "load",
        help="connect many stations to a Chargeweave server and measure its answers",
        description="Adds stations to an organisation, connects them, measures, and removes them. "
        "Signs in with CHARGEWEAVE_EMAIL and CHARGEWEAVE_PASSWORD.",
    )
    many.set_defaults(do=_load)
    many.add_argument("organisation", help="the ID of the organisation the stations are added to")
    many.add_argument("--api", default="http://localhost:8400")
    many.add_argument("--gateway", default="ws://localhost:8401")
    many.add_argument("--stations", type=int, default=5000, help="%(default)s")
    many.add_argument("--per-second", type=float, default=100, help="new ones (%(default)s)")
    many.add_argument("--charging", type=float, default=0.2, help="share of them (%(default)s)")
    many.add_argument("--heartbeat", type=float, help="seconds, in place of the server's")
    many.add_argument("--meter", type=float, default=60, help="seconds between readings")
    many.add_argument("--seconds", type=float, default=120, help="to measure (%(default)s)")
    return parser


def _run(arguments: argparse.Namespace) -> None:
    settings = Settings(
        points=arguments.points,
        power_w=arguments.kilowatts * 1000,
        speed=arguments.speed,
        meter_seconds=arguments.meter,
        cars=arguments.cars,
    )
    if arguments.card:
        settings.cards = arguments.card
    chance = random.Random(arguments.seed)  # noqa: S311
    station = Station(arguments.identity, settings, VERSIONS[arguments.version], chance)
    asyncio.run(station.run(arguments.address, _secret("STATION_PASSWORD")))


def _load(arguments: argparse.Namespace) -> None:
    logging.getLogger("chargeweave_simulator").setLevel(logging.WARNING)
    api = Api(
        arguments.api,
        _secret("CHARGEWEAVE_EMAIL"),
        _secret("CHARGEWEAVE_PASSWORD"),
        arguments.organisation,
    )
    site, stations = api.add(arguments.stations)
    try:
        report = asyncio.run(
            load(
                f"{arguments.gateway}/ocpp/{arguments.organisation}",
                stations,
                list(VERSIONS.values()),
                card=api.card,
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
        api.remove(site)


def _secret(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        sys.exit(f"Please set {name}.")
    return value


if __name__ == "__main__":
    main()
