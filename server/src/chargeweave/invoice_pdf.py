"""Draws an invoice as a PDF file, with Typst.

The template is only layout and gets finished texts, so nothing that a guest or a company has
typed in is ever read as markup. The file is made for keeping (PDF/A) and can be read aloud by
screen readers (PDF/UA).
"""

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID

import typst
from pydantic import BaseModel, Field, StringConstraints

from chargeweave.accounts import Line
from chargeweave.branding import colours_of
from chargeweave.models import Invoice, Logo
from chargeweave.prices import MARKET
from chargeweave.pricing import PartKind

log = logging.getLogger(__name__)

# Several lines, but no other control characters.
Address = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=300, pattern=r"^[^\x00-\x09\x0b-\x1f\x7f]*$"
    ),
]


class InvoiceDetailsIO(BaseModel):
    """Who the invoices are from."""

    name: Annotated[Line, Field(min_length=1)] = Field(description="The full name of the company.")
    address: Address
    tax_number: Annotated[Line, Field(min_length=1)] = Field(
        description="The tax number or the VAT identification number."
    )
    prefix: Annotated[
        str, StringConstraints(max_length=10, pattern=r"^([A-Za-z0-9/-]*[A-Za-z/-])?$")
    ] = Field(
        description="What the invoice numbers begin with. It doesn't end with a digit, so that "
        "no two numbers can look the same."
    )


class ContentLine(BaseModel):
    """`not_charged` takes off what was more than the guest had reserved."""

    kind: PartKind | Literal["not_charged"]
    price: float | None = None
    quantity: float | None = None
    amount: int


class Content(BaseModel):
    """What an invoice says besides its number, its date and its sums. Never changed."""

    seller: InvoiceDetailsIO
    language: Literal["en", "de"]
    bill_to: str | None
    site: str
    address: str | None
    station: str
    evse: int
    started_at: datetime
    ended_at: datetime
    tax_percent: float
    lines: list[ContentLine]
    # The number of the one that it cancels. The amounts are those of that one.
    cancels: str | None = None
    # How the seller looked then.
    colour: str | None = None
    logo: UUID | None = None


_FOLDER = Path(__file__).with_name("invoice")
_FONTS = typst.Fonts(include_system_fonts=False, font_paths=[_FOLDER])

_TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "invoice": "Invoice",
        "cancellation": "Cancellation",
        "cancels": "Cancels invoice {number}",
        "number": "Number",
        "date": "Date",
        "place": "Charging point",
        "point": "{station}, point {evse}",
        "from": "Begin",
        "until": "End",
        "what": "Service",
        "quantity": "Quantity",
        "price": "Price",
        "amount": "Amount",
        "start": "Start",
        "energy": "Energy",
        "charging": "Charging time",
        "idle": "Standing without charging",
        "not_charged": "Not charged",
        "net": "Net",
        "tax": "VAT {percent} %",
        "total": "Total",
        "paid": "Paid by card.",
        "given_back": "The amount is given back to the card, or a new invoice replaces this one.",
        "tax_number": "VAT or tax number: {number}",
        "contained": "All prices contain the tax.",
    },
    "de": {
        "invoice": "Rechnung",
        "cancellation": "Stornorechnung",
        "cancels": "Storniert Rechnung {number}",
        "number": "Nummer",
        "date": "Datum",
        "place": "Ladepunkt",
        "point": "{station}, Ladepunkt {evse}",
        "from": "Beginn",
        "until": "Ende",
        "what": "Leistung",
        "quantity": "Menge",
        "price": "Preis",
        "amount": "Betrag",
        "start": "Start",
        "energy": "Energie",
        "charging": "Ladezeit",
        "idle": "Stehen ohne zu laden",
        "not_charged": "Nicht berechnet",
        "net": "Netto",
        "tax": "MwSt. {percent} %",
        "total": "Gesamt",
        "paid": "Mit Karte bezahlt.",
        "given_back": "Der Betrag wird auf die Karte erstattet oder neu in Rechnung gestellt.",
        "tax_number": "USt-IdNr. / St.-Nr.: {number}",
        "contained": "Alle Preise enthalten die Steuer.",
    },
}


def file_name(invoice: Invoice) -> str:
    # Numbers may contain slashes.
    return re.sub(r"[^A-Za-z0-9-]", "-", invoice.number) + ".pdf"


def draw(invoice: Invoice, logo: Logo | None) -> bytes:
    """With the logo that its content names."""
    look: dict[str, Any] = {}
    if colour := invoice.content.get("colour"):
        look["colour"] = colours_of(colour).light
    if logo:
        # At most 60 by 14 mm.
        width = min(60, 14 * logo.width / logo.height)
        look["logo"] = {"image": list(logo.image), "width": width, "on_dark": logo.on_dark}
    return draw_page(_words(invoice) | look, invoice.issued_at)


def draw_page(words: dict[str, Any], at: datetime) -> bytes:
    """Of what the template needs, see _words."""
    page = json.dumps(words)
    standards: list[Any] = ["a-2a", "ua-1"]
    try:
        return _compile(page, standards, at)
    except typst.TypstError as error:
        # Names can have letters that the font doesn't, which these standards don't allow.
        log.warning("a page doesn't meet the PDF standards: %s", error.message)
        return _compile(page, [], at)


def _compile(page: str, standards: list[Any], at: datetime) -> bytes:
    file: bytes = typst.compile(
        _FOLDER / "invoice.typ",
        format="pdf",
        font_paths=_FONTS,
        sys_inputs={"page": page},
        pdf_standards=standards,
        timestamp=int(at.timestamp()),
    )
    return file


def _words(invoice: Invoice) -> dict[str, Any]:
    content = Content.model_validate(invoice.content)
    lang, texts = content.language, _TEXTS[content.language]
    sign = -1 if content.cancels else 1

    def money(hundredths: int) -> str:
        return write_money(lang, hundredths / 100, invoice.currency)

    rows = []
    for line in content.lines:
        quantity = price = ""
        if line.kind not in ("start", "not_charged"):
            energy = line.kind == "energy"
            quantity = write_number(lang, sign * (line.quantity or 0), 3 if energy else 2)
            quantity += " kWh" if energy else " h"
            price = write_money(lang, line.price or 0, invoice.currency, most=4)
        rows.append([texts[line.kind], quantity, price, money(sign * line.amount)])
    percent = write_number(lang, content.tax_percent, 0, most=2)
    facts = [
        [texts["number"], invoice.number],
        [texts["date"], write_moment(lang, invoice.issued_at).split(",")[0]],
        [
            texts["place"],
            "\n".join(
                filter(
                    None,
                    [
                        content.site,
                        content.address,
                        texts["point"].format(station=content.station, evse=content.evse),
                    ],
                )
            ),
        ],
        [texts["from"], write_moment(lang, content.started_at)],
        [texts["until"], write_moment(lang, content.ended_at)],
    ]
    return {
        "lang": lang,
        "title": texts["cancellation" if content.cancels else "invoice"],
        "cancels": texts["cancels"].format(number=content.cancels) if content.cancels else "",
        "seller": content.seller.name,
        "seller_address": content.seller.address,
        "seller_tax": texts["tax_number"].format(number=content.seller.tax_number),
        "bill_to": content.bill_to or "",
        "facts": facts,
        "head": [texts["what"], texts["quantity"], texts["price"], texts["amount"]],
        "rows": rows,
        "sums": [
            [texts["net"], money(invoice.total - invoice.tax)],
            [texts["tax"].format(percent=percent), money(invoice.tax)],
        ],
        "total": [texts["total"], money(invoice.total)],
        "notes": [texts["contained"], texts["given_back" if content.cancels else "paid"]],
    }


def write_number(lang: str, value: float, decimals: int, *, most: int | None = None) -> str:
    """With `most`, up to so many decimals if they aren't zero."""
    whole, _, rest = f"{value:,.{most or decimals}f}".partition(".")
    rest = rest[:decimals] + rest[decimals:].rstrip("0")
    if lang == "de":
        return whole.replace(",", ".") + ("," + rest if rest else "")
    return whole + ("." + rest if rest else "")


def write_money(lang: str, value: float, currency: str, *, most: int = 2) -> str:
    symbol = "€" if currency == "EUR" else currency
    if lang == "de":
        return f"{write_number(lang, value, 2, most=most)}\u00a0{symbol}"
    number = write_number(lang, abs(value), 2, most=most)
    return ("-" if value < 0 else "") + symbol + ("" if symbol == "€" else "\u00a0") + number


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def write_moment(lang: str, at: datetime) -> str:
    """By the clock at the site."""
    here = at.astimezone(MARKET)
    if lang == "de":
        return f"{here:%d.%m.%Y, %H:%M}"
    return f"{here.day} {_MONTHS[here.month - 1]} {here:%Y, %H:%M}"
