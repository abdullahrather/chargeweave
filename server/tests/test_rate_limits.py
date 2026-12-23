import pytest
from starlette.requests import Request

from chargeweave.rate_limits import network


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:3:4:5:6", "2001:db8:1:2::/64"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
    ],
)
def test_what_counts_as_one_network(host: str, expected: str) -> None:
    assert network(Request({"type": "http", "client": (host, 5000)})) == expected
