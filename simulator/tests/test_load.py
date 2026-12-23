from typing import Any

import pytest

from chargeweave_simulator.api import Api


def test_stations_that_were_added_are_removed_when_adding_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    here: set[str] = set()

    def call(_: Api, method: str, path: str, body: Any = None) -> Any:
        match method, path.split("/")[-1]:
            case "POST", "sign-in":
                return {"token": "x"}
            case "POST", "sites":
                here.add("site")
                return {"id": "site"}
            case "POST", "stations":
                number = body["name"].split("-")[-1]
                if number == "7":
                    raise TimeoutError
                here.add(number)
                return {"id": number}
            case "POST", "cards":
                here.add("card")
                return {"id": "card"}
            case "GET", _:
                return [{"id": name} for name in here - {"site", "card"}]
            case "DELETE", name:
                here.remove(name)
        return None

    monkeypatch.setattr(Api, "_call", call)
    api = Api("http://api", "mira@example.com", "secret", "org")
    with pytest.raises(TimeoutError):
        api.add("Load test", 10)
    assert here == set()
