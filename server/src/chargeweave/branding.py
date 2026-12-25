"""How an organisation looks to its guests: its name, a colour and a logo.

Whatever colour it takes, texts stay readable: the server says what to write on it, and how to
change it a little where it is a text itself (WCAG 2.2, contrast of 4.5).
"""

import asyncio
import io
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, Response
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import delete, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.database import Database
from chargeweave.models import Invoice, Logo, Organisation
from chargeweave.photos import studio
from chargeweave.problems import Problem, not_found, problems
from chargeweave.tenancy import InOrganisation, enter

MOST_BYTES = 2_000_000
MOST_PIXELS = 16_000_000
# Sharp on every screen at the size that it is shown in.
SIZE = (800, 200)

type Rgb = tuple[int, int, int]
WHITE: Rgb = (255, 255, 255)
BLACK: Rgb = (0, 0, 0)
INK: Rgb = (11, 16, 32)
# What a coloured text has behind it at worst, on light and on dark pages.
ON_LIGHT: Rgb = (235, 239, 248)
ON_DARK: Rgb = (27, 36, 64)
READABLE = 4.5

Colour = Annotated[str, StringConstraints(to_lower=True, pattern=r"^#[0-9a-fA-F]{6}$")]


class Colours(BaseModel):
    fill: str = Field(description="As it was chosen, for areas such as buttons.")
    on_fill: str = Field(description="For texts on it: black or white.")
    light: str = Field(description="For texts and lines on light pages.")
    dark: str = Field(description="For texts and lines on dark pages.")


class LogoOut(BaseModel):
    id: UUID = Field(description="Another one with each new logo.")
    width: int
    height: int
    on_dark: bool = Field(description="Whether it needs something dark behind it to be seen.")


class Brand(BaseModel):
    name: str
    colours: Colours | None = Field(description="Null if none was chosen.")
    logo: LogoOut | None


class ColourIn(BaseModel):
    colour: Colour | None = Field(description="Such as `#0a7d4b`. Null for the usual one.")


def luminance(colour: Rgb) -> float:
    def linear(part: int) -> float:
        value = part / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = map(linear, colour)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: float, other: float) -> float:
    """Of two luminances."""
    return (max(one, other) + 0.05) / (min(one, other) + 0.05)


def _rgb(colour: str) -> Rgb:
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def _readable(colour: Rgb, behind: Rgb, towards: Rgb) -> str:
    """The colour, as little closer to black or white as it takes."""
    ground = luminance(behind)
    for percent in range(101):
        red, green, blue = (
            round(a + (b - a) * percent / 100) for a, b in zip(colour, towards, strict=True)
        )
        if contrast(luminance((red, green, blue)), ground) >= READABLE:
            return f"#{red:02x}{green:02x}{blue:02x}"
    raise AssertionError("black and white can always be read")


def colours_of(colour: str) -> Colours:
    rgb = _rgb(colour)
    light = luminance(rgb)
    white_on_it = contrast(light, luminance(WHITE)) >= contrast(light, luminance(BLACK))
    return Colours(
        fill=colour,
        on_fill="#ffffff" if white_on_it else "#000000",
        light=_readable(rgb, ON_LIGHT, BLACK),
        dark=_readable(rgb, ON_DARK, WHITE),
    )


async def brand_of(db: AsyncSession, organisation_id: UUID) -> Brand:
    organisation = await db.get_one(Organisation, organisation_id)
    logo = None
    if organisation.logo_id:
        found = await db.execute(
            select(Logo.id, Logo.width, Logo.height, Logo.on_dark).where(
                Logo.organisation_id == organisation_id, Logo.id == organisation.logo_id
            )
        )
        logo = LogoOut.model_validate(found.one(), from_attributes=True)
    colour = organisation.colour
    return Brand(name=organisation.name, colours=colours_of(colour) if colour else None, logo=logo)


async def load_logo(db: AsyncSession, organisation_id: UUID, logo_id: UUID | None) -> Logo | None:
    if logo_id is None:
        return None
    return await db.get(Logo, (organisation_id, logo_id))


async def _receive(request: Request) -> Logo:
    """The logo in the body of a request, as it is kept."""
    body = bytearray()
    async for part in request.stream():
        body += part
        if len(body) > MOST_BYTES:
            raise Problem(413, "logo_too_large", "A logo can have 2 MB at most.")
    return await asyncio.get_running_loop().run_in_executor(studio, _draw, bytes(body))


def _draw(body: bytes) -> Logo:
    refused = Problem(422, "no_logo", "This isn't a picture as PNG, JPEG or WebP.")
    try:
        with Image.open(io.BytesIO(body), formats=("PNG", "JPEG", "WEBP")) as sent:
            if sent.width * sent.height > MOST_PIXELS:
                raise Problem(413, "logo_too_large", "A logo can have 16 megapixels at most.")
            image = ImageOps.exif_transpose(sent).convert("RGBA")
    # Whatever is wrong with a file, Pillow says it in many ways.
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise refused from error
    # Without an empty edge, so that all logos look equally large.
    edges = image.getchannel("A").getbbox()
    if edges is None:
        raise refused
    image = image.crop(edges)
    image.thumbnail(SIZE)
    image.info = {}
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return Logo(
        id=uuid4(),
        width=image.width,
        height=image.height,
        on_dark=_needs_dark(image),
        image=out.getvalue(),
    )


def _needs_dark(image: Image.Image) -> bool:
    """Only if it can hardly be seen on white."""
    small = image.copy()
    small.thumbnail((64, 64))
    total = weight = 0.0
    data = small.tobytes()
    for at in range(0, len(data), 4):
        red, green, blue, alpha = data[at : at + 4]
        total += luminance((red, green, blue)) * alpha
        weight += alpha
    mean = total / weight if weight else 0.0
    on_white = contrast(mean, luminance(WHITE))
    return on_white < 2 and contrast(mean, luminance(INK)) > on_white


_PICTURE: dict[str, Any] = {
    kind: {"schema": {"type": "string", "format": "binary"}}
    for kind in ("image/png", "image/jpeg", "image/webp")
}

router = APIRouter(prefix="/organisations/{organisation_id}/branding", tags=["Organisations"])
public = APIRouter(prefix="/guests/logos", tags=["Guests"])


@router.get(
    "",
    operation_id="getBranding",
    summary="How the organisation looks to its guests",
    responses=problems(401, 404, 422),
)
async def get_branding(tenant: InOrganisation) -> Brand:
    async with tenant.as_anyone() as db:
        return await brand_of(db, tenant.id)


@router.put(
    "/colour",
    operation_id="setColour",
    summary="Choose the colour that guests see (owners)",
    description="Any colour will do. The answer says how it is used so that all texts can be read.",
    responses=problems(401, 403, 404, 422),
)
async def set_colour(tenant: InOrganisation, body: ColourIn) -> Brand:
    async with tenant.may("organisation.manage", alone=True) as db:
        organisation = await db.get_one(Organisation, tenant.id)
        if organisation.colour != body.colour:
            organisation.colour = body.colour
            tenant.record(db, "branding.changed")
            await db.flush()
        return await brand_of(db, tenant.id)


@router.put(
    "/logo",
    operation_id="setLogo",
    summary="Give the organisation a logo (owners)",
    description="At most 2 MB. It is cut to its edges and made smaller. Invoices keep the logo "
    "that they were issued with.",
    openapi_extra={"requestBody": {"required": True, "content": _PICTURE}},
    responses=problems(401, 403, 404, 413, 422),
)
async def set_logo(tenant: InOrganisation, request: Request) -> Brand:
    # Whether it may be sent at all, before anything is read.
    async with tenant.may("organisation.manage"):
        pass
    logo = await _receive(request)
    async with tenant.may("organisation.manage", alone=True) as db:
        logo.organisation_id = tenant.id
        db.add(logo)
        await db.flush()
        await _use(db, tenant.id, logo.id)
        tenant.record(db, "branding.changed")
        return await brand_of(db, tenant.id)


@router.delete(
    "/logo",
    operation_id="deleteLogo",
    summary="Show the organisation's name instead of a logo (owners)",
    responses=problems(401, 403, 404, 422),
)
async def delete_logo(tenant: InOrganisation) -> Brand:
    async with tenant.may("organisation.manage", alone=True) as db:
        if await _use(db, tenant.id, None):
            tenant.record(db, "branding.changed")
        return await brand_of(db, tenant.id)


async def _use(db: AsyncSession, organisation_id: UUID, logo_id: UUID | None) -> bool:
    """Says whether there was one before. That is only kept if an invoice shows it."""
    organisation = await db.get_one(Organisation, organisation_id)
    before, organisation.logo_id = organisation.logo_id, logo_id
    await db.flush()
    if before is None:
        return False
    shown = exists().where(
        Invoice.organisation_id == organisation_id, Invoice.content["logo"].astext == str(before)
    )
    await db.execute(
        delete(Logo).where(Logo.organisation_id == organisation_id, Logo.id == before, ~shown)
    )
    return True


@public.get(
    "/{logo_id}",
    operation_id="getLogo",
    summary="A logo as a PNG file",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}} | problems(404, 422),
)
async def get_logo(sessions: Database, logo_id: UUID) -> Response:
    async with sessions.begin() as db:
        organisation_id = await db.scalar(select(func.find_logo(logo_id)))
        if organisation_id is None:
            raise not_found()
        await enter(db, organisation_id)
        logo = await db.get_one(Logo, (organisation_id, logo_id))
    return Response(
        logo.image,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )
