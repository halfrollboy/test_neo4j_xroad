from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from weasyprint import HTML

from app.config import settings
from app.models.receipt import Receipt
from app.services.receipt_service import ReceiptItem


def format_money_minor(amount: int, currency: str) -> str:
    major = amount / 100.0
    return f"{major:,.2f} {currency}".replace(",", " ")


@dataclass(frozen=True)
class PdfReceiptItemView:
    product: Any
    quantity: int
    unit_price_fmt: str
    subtotal_fmt: str


def _templates_dir() -> Path:
    # app/services -> app
    return Path(__file__).resolve().parents[1] / "templates"


def render_receipt_html(receipt: Receipt, items: list[ReceiptItem]) -> str:
    env = Environment(
        loader=FileSystemLoader(str(_templates_dir())),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("receipt.html")

    view_items: list[PdfReceiptItemView] = []
    for it in items:
        view_items.append(
            PdfReceiptItemView(
                product=it.product,
                quantity=it.quantity,
                unit_price_fmt=format_money_minor(
                    it.unit_price,
                    receipt.currency,
                ),
                subtotal_fmt=format_money_minor(it.subtotal, receipt.currency),
            )
        )

    def _dt(v: Any) -> str:
        if isinstance(v, datetime):
            return v.isoformat(sep=" ", timespec="seconds")
        return str(v)

    return template.render(
        company_name=settings.pdf_company_name,
        receipt={
            **receipt.model_dump(),
            "created_at": _dt(receipt.created_at),
            "status": getattr(receipt.status, "value", str(receipt.status)),
        },
        items=[asdict(v) for v in view_items],
        total_fmt=format_money_minor(receipt.total_amount, receipt.currency),
    )


def render_receipt_pdf(receipt: Receipt, items: list[ReceiptItem]) -> bytes:
    html = render_receipt_html(receipt, items)
    return HTML(string=html, base_url=str(_templates_dir())).write_pdf()
