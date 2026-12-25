"""What guests see of an organisation: its name, its colour and its logo."""

import io
from typing import Any
from uuid import uuid4

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from PIL import Image
from sqlalchemy import Engine, text

from chargeweave.branding import INK, ON_DARK, ON_LIGHT, _rgb, colours_of, contrast, luminance
from chargeweave.mail import LOGO_CID

from .conftest import Api, picture
from .test_guests import Visit, visit
from .test_invoices import finished, invoices
from .test_recorder import bench

__all__ = ["bench", "visit"]

HEX = "0123456789abcdef"


def logo(colour: Any = "black", size: tuple[int, int] = (400, 100), edge: int = 0) -> bytes:
    """One colour, with an edge that can be seen through."""
    image = Image.new("RGBA", (size[0] + 2 * edge, size[1] + 2 * edge), (0, 0, 0, 0))
    image.paste(colour, (edge, edge, edge + size[0], edge + size[1]))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def shown(api: Api, brand: Any) -> Image.Image:
    answer = api._client.get(f"/guests/logos/{brand['logo']['id']}")
    assert (answer.status_code, answer.headers["content-type"]) == (200, "image/png")
    assert "immutable" in answer.headers["cache-control"]
    return Image.open(io.BytesIO(answer.content))


@given(st.text(HEX, min_size=6, max_size=6).map(lambda digits: f"#{digits}"))
@example("#757575")
@example("#767676")
@example("#ffffff")
@example("#000000")
def test_every_colour_can_be_read(colour: str) -> None:
    found = colours_of(colour)

    def between(one: str, other: tuple[int, int, int]) -> float:
        return contrast(luminance(_rgb(one)), luminance(other))

    assert found.fill == colour
    assert between(found.fill, _rgb(found.on_fill)) >= 4.5
    assert between(found.light, ON_LIGHT) >= 4.5
    assert between(found.light, (255, 255, 255)) >= 4.5
    assert between(found.dark, ON_DARK) >= 4.5
    assert between(found.dark, INK) >= 4.5


def test_a_colour_that_can_be_read_stays_as_it_is() -> None:
    assert colours_of("#0b5a37").light == "#0b5a37"
    assert colours_of("#c8f31d").dark == "#c8f31d"
    assert colours_of("#c8f31d").on_fill == "#000000"


@pytest.fixture
def base(api: Api) -> tuple[str, str]:
    mira = api.account("mira@example.com")
    return mira, f"/organisations/{api.organisation(mira, 'Nordlicht Laden')}/branding"


def test_choosing_a_colour(api: Api, base: tuple[str, str]) -> None:
    mira, path = base
    nothing = {"name": "Nordlicht Laden", "colours": None, "logo": None}
    assert api.call("GET", path, token=mira) == (200, nothing)
    status, brand = api.call("PUT", f"{path}/colour", {"colour": "#0B5A37"}, mira)
    assert (status, brand["colours"]["fill"]) == (200, "#0b5a37")
    assert api.call("GET", path, token=mira) == (200, brand)
    for wrong in ("green", "#fff", "#0b5a37; x", ""):
        assert api.call("PUT", f"{path}/colour", {"colour": wrong}, mira)[0] == 422
    assert api.call("PUT", f"{path}/colour", {"colour": None}, mira) == (200, nothing)


def test_a_logo_is_cut_to_its_edges_and_made_smaller(api: Api, base: tuple[str, str]) -> None:
    mira, path = base
    status, brand = api.call("PUT", f"{path}/logo", logo(size=(1600, 200), edge=50), mira)
    assert status == 200
    assert (brand["logo"]["width"], brand["logo"]["height"]) == (800, 100)
    assert shown(api, brand).size == (800, 100)
    # A photo of one works too, and nothing but the picture is kept.
    exif = Image.Exif()
    exif[0x010F] = "Phone maker"
    status, brand = api.call("PUT", f"{path}/logo", picture(exif=exif), mira)
    assert status == 200
    assert not dict(shown(api, brand).getexif())
    status, brand = api.call("DELETE", f"{path}/logo", token=mira)
    assert (status, brand["logo"]) == (200, None)
    assert api.call("DELETE", f"{path}/logo", token=mira)[0] == 200


@pytest.mark.parametrize(
    ("colour", "dark"),
    [("black", False), ("#0a7d4b", False), ("red", False), ("white", True), ("#c8f31d", True)],
)
def test_a_logo_that_white_would_hide(
    api: Api, base: tuple[str, str], colour: str, dark: bool
) -> None:
    mira, path = base
    assert api.call("PUT", f"{path}/logo", logo(colour), mira)[1]["logo"]["on_dark"] is dark


def test_what_is_no_logo(api: Api, base: tuple[str, str]) -> None:
    mira, path = base
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    for wrong in (b"", svg, logo()[:60], logo((0, 0, 0, 0))):
        status, problem = api.call("PUT", f"{path}/logo", wrong, mira)
        assert (status, problem["code"]) == (422, "no_logo")
    for large in (bytes(2_000_001), logo(size=(5000, 4000))):
        status, problem = api.call("PUT", f"{path}/logo", large, mira)
        assert (status, problem["code"]) == (413, "logo_too_large")
    assert api.call("GET", f"/guests/logos/{uuid4()}")[0] == 404


def test_guests_see_it_and_invoices_keep_it(visit: Visit, owner: Engine) -> None:
    api, token = visit.api, visit.bench.token
    path = f"/organisations/{visit.bench.organisation}/branding"
    api.call("PUT", f"{path}/colour", {"colour": "#c8f31d"}, token)
    first = api.call("PUT", f"{path}/logo", logo("white"), token)[1]
    guest = finished(visit)
    assert visit.look(guest)["brand"] == first
    [invoice] = invoices(visit.bench)
    content = invoice["content"]
    assert (content["colour"], content["logo"]) == ("#c8f31d", first["logo"]["id"])
    file = f"/guests/payments/{guest}/invoices/{invoice['id']}"
    before = api._client.get(file).content

    # Later ones aren't on it, and one that was on no invoice is gone.
    second = api.call("PUT", f"{path}/logo", logo("red"), token)[1]
    api.call("PUT", f"{path}/colour", {"colour": None}, token)
    third = api.call("PUT", f"{path}/logo", logo("blue", (90, 90)), token)[1]
    assert api._client.get(file).content == before
    with owner.connect() as db:
        kept = set(db.scalars(text("SELECT id::text FROM logos")))
    assert kept == {first["logo"]["id"], third["logo"]["id"]}
    assert second["logo"]["id"] not in kept

    send = f"/guests/payments/{guest}/invoices/email"
    assert api.call("POST", send, {"email": "gast@example.com"})[0] == 204
    mail = api.outbox.sent[-1]
    assert mail.files[0].pdf == before
    assert mail.logo is not None
    assert Image.open(io.BytesIO(mail.logo)).size == (90, 90)
    assert f'src="cid:{LOGO_CID}" width="40" height="40" alt="{third["name"]}"' in mail.html
    assert "Chargeweave" not in mail.html + mail.body


def test_a_name_is_no_markup_in_an_email(visit: Visit) -> None:
    api, token = visit.api, visit.bench.token
    organisation = f"/organisations/{visit.bench.organisation}"
    api.call("PATCH", organisation, {"name": '"><b>Bold</b>'}, token)
    guest = finished(visit)
    for change in (None, logo()):
        if change:
            api.call("PUT", f"{organisation}/branding/logo", change, token)
        send = f"/guests/payments/{guest}/invoices/email"
        assert api.call("POST", send, {"email": "gast@example.com"})[0] == 204
        assert "<b>" not in api.outbox.sent[-1].html
