"""How a run of many processes ends."""

import multiprocessing
import signal
import subprocess
import sys
import time

import pytest

from chargeweave_simulator.town import wait

WAITS = """
import multiprocessing
from chargeweave_simulator.town import _signals, wait
with _signals() as heard:
    print("waiting", flush=True)
    wait(multiprocessing.Event(), heard, None)
print(heard)
"""


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
def test_a_signal_ends_it(number: signal.Signals) -> None:
    with subprocess.Popen(  # noqa: S603  # our own code
        [sys.executable, "-c", WAITS], stdout=subprocess.PIPE, text=True
    ) as process:
        assert process.stdout
        try:
            assert process.stdout.readline() == "waiting\n"
            process.send_signal(number)
            assert process.communicate(timeout=5)[0] == f"[{number.value}]\n"
        finally:
            process.kill()


def test_it_also_ends_by_itself() -> None:
    end = multiprocessing.Event()
    begin = time.monotonic()
    wait(end, [], 0.3)
    assert 0.3 <= time.monotonic() - begin < 1
    end.set()
    wait(end, [], None)
