"""Photos on tickets. Only the picture itself is kept, not where or with what it was taken."""

import asyncio
import io
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from fastapi import Request
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chargeweave.models import Ticket, TicketChecklist, TicketPhoto, TicketStep, User
from chargeweave.problems import Problem, not_found

MOST_BYTES = 8_000_000
MOST_PIXELS = 64_000_000
MOST_PHOTOS = 40
SIDE, SMALL_SIDE = 2000, 480

# A large photo takes a lot of memory while it is open, so only two are at a time.
_studio = ThreadPoolExecutor(2, "photos")


class TicketPhotoOut(BaseModel):
    id: UUID
    step_id: UUID | None = Field(description="The step of a checklist that it belongs to.")
    at: datetime
    by: str | None = Field(description="Null if the person has no account any more.")
    width: int
    height: int


@dataclass
class Drawn:
    width: int
    height: int
    image: bytes
    small: bytes


async def receive(request: Request) -> Drawn:
    """The photo in the body of a request, as it is kept."""
    body = bytearray()
    async for part in request.stream():
        body += part
        if len(body) > MOST_BYTES:
            raise Problem(413, "photo_too_large", "A photo can have 8 MB at most.")
    return await asyncio.get_running_loop().run_in_executor(_studio, _draw, bytes(body))


def _draw(body: bytes) -> Drawn:
    refused = Problem(422, "no_photo", "This isn't a photo as JPEG, PNG or WebP.")
    try:
        with Image.open(io.BytesIO(body), formats=("JPEG", "PNG", "WEBP")) as sent:
            if sent.width * sent.height > MOST_PIXELS:
                raise Problem(413, "photo_too_large", "A photo can have 64 megapixels at most.")
            # A JPEG can be opened smaller than it is, which takes far less memory.
            sent.draft("RGB", (SIDE, SIDE))
            turned = ImageOps.exif_transpose(sent)
            turned.thumbnail((SIDE, SIDE))
            if turned.has_transparency_data:
                turned = turned.convert("RGBA")
                paper = Image.new("RGBA", turned.size, "white")
                paper.alpha_composite(turned)
                turned = paper
            image = turned.convert("RGB")
    # Whatever is wrong with a file, Pillow says it in many ways.
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise refused from error
    image.info = {}
    width, height = image.size
    whole = _jpeg(image)
    image.thumbnail((SMALL_SIDE, SMALL_SIDE))
    return Drawn(width, height, whole, _jpeg(image))


def _jpeg(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "JPEG", quality=82, optimize=True, progressive=True)
    return out.getvalue()


async def is_there(db: AsyncSession, ticket: Ticket, photo_id: UUID) -> bool:
    """Whether it was sent before. Also says no if there is no room for another one."""
    owner = await db.scalar(
        select(TicketPhoto.ticket_id).where(
            TicketPhoto.organisation_id == ticket.organisation_id, TicketPhoto.id == photo_id
        )
    )
    if owner == ticket.id:
        return True
    if owner is not None:
        raise Problem(409, "photo_known", "Another ticket has a photo with this id.")
    count = await db.scalar(
        select(func.count()).where(
            TicketPhoto.organisation_id == ticket.organisation_id,
            TicketPhoto.ticket_id == ticket.id,
        )
    )
    if (count or 0) >= MOST_PHOTOS:
        raise Problem(409, "photos_full", "A ticket can have 40 photos at most.")
    return False


async def step_of(db: AsyncSession, ticket: Ticket, step_id: UUID) -> TicketStep:
    step = await db.scalar(
        select(TicketStep)
        .join(TicketChecklist, TicketChecklist.id == TicketStep.checklist_id)
        .where(
            TicketStep.organisation_id == ticket.organisation_id,
            TicketChecklist.ticket_id == ticket.id,
            TicketStep.id == step_id,
        )
    )
    if step is None:
        raise not_found()
    return step


async def keep(
    db: AsyncSession, ticket: Ticket, photo_id: UUID, step_id: UUID | None, drawn: Drawn, by: UUID
) -> None:
    step = await step_of(db, ticket, step_id) if step_id else None
    db.add(
        TicketPhoto(
            organisation_id=ticket.organisation_id,
            id=photo_id,
            ticket_id=ticket.id,
            step_id=step_id,
            by_id=by,
            width=drawn.width,
            height=drawn.height,
            image=drawn.image,
            small=drawn.small,
        )
    )
    if step and step.answer == "photo" and step.value is None:
        step.value, step.answered_at, step.answered_by = True, func.now(), by
    await db.flush()


async def throw_away(db: AsyncSession, ticket: Ticket, photo_id: UUID) -> None:
    """A step that asks for a photo has no answer any more once its last one is gone."""
    gone = (
        await db.execute(
            delete(TicketPhoto)
            .where(
                TicketPhoto.organisation_id == ticket.organisation_id,
                TicketPhoto.ticket_id == ticket.id,
                TicketPhoto.id == photo_id,
            )
            .returning(TicketPhoto.step_id)
        )
    ).one_or_none()
    if gone is None:
        raise not_found()
    if gone.step_id:
        others = select(TicketPhoto.id).where(
            TicketPhoto.organisation_id == ticket.organisation_id,
            TicketPhoto.step_id == gone.step_id,
        )
        await db.execute(
            update(TicketStep)
            .where(
                TicketStep.organisation_id == ticket.organisation_id,
                TicketStep.id == gone.step_id,
                TicketStep.answer == "photo",
                ~others.exists(),
            )
            .values(value=None, answered_at=None, answered_by=None)
        )


async def photos_of(
    db: AsyncSession, organisation_id: UUID, ticket_id: UUID
) -> list[TicketPhotoOut]:
    rows = await db.execute(
        select(
            TicketPhoto.id,
            TicketPhoto.step_id,
            TicketPhoto.at,
            User.name.label("by"),
            TicketPhoto.width,
            TicketPhoto.height,
        )
        .outerjoin(User, User.id == TicketPhoto.by_id)
        .where(TicketPhoto.organisation_id == organisation_id, TicketPhoto.ticket_id == ticket_id)
        .order_by(TicketPhoto.at, TicketPhoto.id)
    )
    return [TicketPhotoOut.model_validate(row, from_attributes=True) for row in rows]


async def load(
    db: AsyncSession, organisation_id: UUID, ticket_id: UUID, photo_id: UUID, small: bool
) -> bytes:
    found = await db.scalar(
        select(TicketPhoto.small if small else TicketPhoto.image).where(
            TicketPhoto.organisation_id == organisation_id,
            TicketPhoto.ticket_id == ticket_id,
            TicketPhoto.id == photo_id,
        )
    )
    if found is None:
        raise not_found()
    return found
