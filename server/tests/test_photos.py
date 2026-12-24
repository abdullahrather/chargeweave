"""Photos on tickets."""

import io
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import pytest
from PIL import Image
from sqlalchemy import Engine

from .conftest import Api, picture
from .test_alarms import Network
from .test_checklists import call, checklist
from .test_tickets import add, change


@pytest.fixture
def network(api: Api, owner: Engine) -> Network:
    token = api.account("mira@example.com")
    network = Network(api, owner, token, f"/organisations/{api.organisation(token)}")
    network.station("One")
    return network


def send(
    network: Network, ticket: Any, body: bytes, want: int = 200, photo: str = "", step: str = ""
) -> Any:
    path = f"/tickets/{ticket['id']}/photos/{photo or uuid4()}"
    return call(network, "PUT", path + (f"?step_id={step}" if step else ""), body, want)


def shown(network: Network, ticket: Any, photo: Any, query: str = "") -> Image.Image:
    path = f"/tickets/{ticket['id']}/photos/{photo['id']}{query}"
    return Image.open(io.BytesIO(call(network, "GET", path)))


def test_only_the_picture_is_kept(network: Network) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # held upright: the right side is down
    exif[0x010F] = "Phone maker"
    exif.get_ifd(0x8825).update({1: "N", 2: (52.0, 22.0, 30.0)})
    body = picture(3000, 1500, exif=exif, comment=b"Mira's phone", quality=95)
    assert b"Phone maker" in body
    ticket = add(network)
    [photo] = send(network, ticket, body)["photos"]
    assert (photo["width"], photo["height"], photo["step_id"]) == (1000, 2000, None)
    assert photo["by"]
    image = shown(network, ticket, photo)
    assert (image.format, image.size, dict(image.getexif())) == ("JPEG", (1000, 2000), {})
    assert not {"exif", "comment", "icc_profile"} & image.info.keys()
    top, bottom = (image.convert("RGB").getpixel((500, y)) for y in (300, 1700))
    assert isinstance(top, tuple)
    assert isinstance(bottom, tuple)
    assert top[0] > 200 > top[2]
    assert bottom[2] > 200 > bottom[0]
    assert shown(network, ticket, photo, "?small=true").size == (240, 480)


def test_what_is_seen_through_becomes_white(network: Network) -> None:
    out = io.BytesIO()
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(out, "PNG")
    ticket = add(network)
    for body in (out.getvalue(), picture(kind="WEBP")):
        send(network, ticket, body)
    white, _ = call(network, "GET", f"/tickets/{ticket['id']}")["photos"]
    assert shown(network, ticket, white).convert("RGB").getpixel((5, 5)) == (255, 255, 255)


def huge() -> bytes:
    """A small file that says it has far more pixels than anybody can open."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        check = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + check

    size = struct.pack(">IIBBBBB", 9000, 9000, 8, 2, 0, 0, 0)
    rest = chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", size) + rest


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        (b"", 422, "no_photo"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'/>", 422, "no_photo"),
        (picture(kind="GIF"), 422, "no_photo"),
        (picture(kind="TIFF"), 422, "no_photo"),
        (picture(400, 300)[:900], 422, "no_photo"),
        (huge(), 413, "photo_too_large"),
        (b"x" * 8_000_001, 413, "photo_too_large"),
    ],
    ids=["nothing", "svg", "gif", "tiff", "cut off", "too many pixels", "too many bytes"],
)
def test_what_is_no_photo(network: Network, body: bytes, status: int, code: str) -> None:
    ticket = add(network)
    assert send(network, ticket, body, status)["code"] == code
    assert call(network, "GET", f"/tickets/{ticket['id']}")["photos"] == []


def test_the_same_photo_sent_again_is_there_once(network: Network) -> None:
    ticket, photo = add(network), str(uuid4())
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: send(network, ticket, picture(), photo=photo), range(4)))
    assert all(len(answer["photos"]) == 1 for answer in answers)
    other = add(network, title="Another one")
    assert send(network, other, picture(), 409, photo)["code"] == "photo_known"


def test_a_step_that_asks_for_a_photo(network: Network) -> None:
    steps = [{"text": "The type plate", "answer": "photo"}, {"text": "Look", "required": False}]
    ticket = add(network, checklist_id=checklist(network, steps=steps)["id"])
    [copy] = ticket["checklists"]
    plate, look = (step["id"] for step in copy["steps"])
    path = f"/tickets/{ticket['id']}"
    call(network, "PUT", f"{path}/steps/{plate}", {"value": True}, 422)
    assert change(network, ticket, want=409, state="done")["code"] == "steps_missing"

    # Any other step can have photos too. They aren't its answer, but count as a beginning.
    seen = send(network, ticket, picture(), step=look)
    assert [step["value"] for step in seen["checklists"][0]["steps"]] == [None, None]
    begun = call(network, "DELETE", f"{path}/checklists/{copy['id']}", want=409)
    assert begun["code"] == "checklist_begun"

    send(network, ticket, picture(), step=plate)
    seen = send(network, ticket, picture(), step=plate)
    assert seen["checklists"][0]["steps"][0]["value"] is True
    assert seen["checklists"][0]["steps"][0]["answered_by"]
    _, first, second = seen["photos"]
    call(network, "DELETE", f"{path}/photos/{first['id']}")
    assert change(network, ticket, state="done")["state"] == "done"
    assert send(network, ticket, picture(), 409)["code"] == "ticket_done"
    last = f"{path}/photos/{second['id']}"
    assert call(network, "DELETE", last, want=409)["code"] == "ticket_done"
    change(network, ticket, state="open")
    gone = call(network, "DELETE", last)["checklists"][0]["steps"][0]
    assert (gone["value"], gone["answered_at"]) == (None, None)
    call(network, "DELETE", last, want=404)


def test_photos_are_reached_only_through_their_ticket(network: Network) -> None:
    ticket = add(network, checklist_id=checklist(network)["id"])
    other = add(network, title="Another one")
    [photo] = send(network, ticket, picture())["photos"]
    path = f"/tickets/{other['id']}/photos/{photo['id']}"
    call(network, "GET", path, want=404)
    call(network, "DELETE", path, want=404)
    step = ticket["checklists"][0]["steps"][0]["id"]
    send(network, other, picture(), 404, step=step)


def test_a_ticket_is_full_at_some_point(network: Network) -> None:
    ticket = add(network)
    network.sql(
        "INSERT INTO ticket_photos (organisation_id, id, ticket_id, width, height, image, small)"
        " SELECT organisation_id, uuidv7(), id, 1, 1, '', '' FROM tickets, generate_series(1, 39)"
    )
    send(network, ticket, picture())
    assert send(network, ticket, picture(), 409)["code"] == "photos_full"
