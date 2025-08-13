from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, PositiveInt


def to_money(value: Decimal) -> Decimal:
	quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
	return quantized


class InvoiceItem(BaseModel):
	description: str = Field(..., min_length=1, max_length=200)
	quantity: PositiveInt = Field(..., description="Quantity of the item")
	unit_price: Decimal = Field(..., ge=Decimal("0"), description="Unit price in invoice currency")
	tax_rate: Decimal = Field(Decimal("0"), ge=Decimal("0"), le=Decimal("1"), description="Tax rate as a fraction, e.g. 0.2 for 20% VAT")

	model_config = ConfigDict(json_schema_extra={
		"example": {
			"description": "Design services",
			"quantity": 10,
			"unit_price": "75.00",
			"tax_rate": "0.2",
		}
	})


class Party(BaseModel):
	name: str = Field(..., min_length=1, max_length=120)
	address: str = Field(..., min_length=1, max_length=300)

	model_config = ConfigDict(json_schema_extra={
		"example": {"name": "Acme Corp", "address": "123 Business Rd, City, Country"}
	})


class InvoiceRequest(BaseModel):
	invoice_number: str = Field(..., min_length=1, max_length=60)
	issue_date: date
	due_date: Optional[date] = None
	currency: str = Field("USD", min_length=1, max_length=8)
	seller: Party
	buyer: Party
	items: List[InvoiceItem] = Field(..., min_items=1)
	notes: Optional[str] = Field(None, max_length=1000)

	model_config = ConfigDict(json_schema_extra={
		"example": {
			"invoice_number": "INV-2025-0001",
			"issue_date": "2025-08-01",
			"due_date": "2025-08-15",
			"currency": "USD",
			"seller": {"name": "Acme Corp", "address": "123 Business Rd, City, Country"},
			"buyer": {"name": "Globex LLC", "address": "456 Market St, City, Country"},
			"items": [
				{"description": "Design services", "quantity": 10, "unit_price": "75.00", "tax_rate": "0.2"},
				{"description": "Hosting (monthly)", "quantity": 1, "unit_price": "25.00", "tax_rate": "0.0"}
			],
			"notes": "Thank you for your business."
		}
	})


class InvoiceTotals(BaseModel):
	subtotal: Decimal
	tax: Decimal
	total: Decimal

	model_config = ConfigDict(json_encoders={Decimal: lambda v: str(to_money(v))})


def calculate_totals(items: List[InvoiceItem]) -> InvoiceTotals:
	subtotal_value = Decimal("0")
	tax_value = Decimal("0")
	for item in items:
		line = Decimal(item.quantity) * Decimal(item.unit_price)
		line_tax = line * Decimal(item.tax_rate)
		subtotal_value += line
		tax_value += line_tax
	return InvoiceTotals(
		subtotal=to_money(subtotal_value),
		tax=to_money(tax_value),
		total=to_money(subtotal_value + tax_value),
	)


def build_invoice_pdf(payload: InvoiceRequest, totals: InvoiceTotals) -> bytes:
	from reportlab.lib.pagesizes import LETTER
	from reportlab.lib.units import inch
	from reportlab.pdfgen import canvas

	buffer = BytesIO()
	c = canvas.Canvas(buffer, pagesize=LETTER)
	width, height = LETTER

	y = height - 1 * inch
	c.setFont("Helvetica-Bold", 20)
	c.drawString(1 * inch, y, "INVOICE")

	c.setFont("Helvetica", 10)
	y -= 0.35 * inch
	c.drawString(1 * inch, y, f"Invoice #: {payload.invoice_number}")
	y -= 0.2 * inch
	c.drawString(1 * inch, y, f"Issue date: {payload.issue_date}")
	y -= 0.2 * inch
	if payload.due_date:
		c.drawString(1 * inch, y, f"Due date: {payload.due_date}")
		y -= 0.2 * inch

	y -= 0.2 * inch
	c.setFont("Helvetica-Bold", 12)
	c.drawString(1 * inch, y, "Seller")
	c.drawString(3.8 * inch, y, "Buyer")

	c.setFont("Helvetica", 10)
	y -= 0.18 * inch
	c.drawString(1 * inch, y, payload.seller.name)
	c.drawString(3.8 * inch, y, payload.buyer.name)
	y -= 0.18 * inch
	c.drawString(1 * inch, y, payload.seller.address)
	c.drawString(3.8 * inch, y, payload.buyer.address)

	y -= 0.35 * inch
	c.setFont("Helvetica-Bold", 11)
	c.drawString(1 * inch, y, "Description")
	c.drawString(3.8 * inch, y, "Qty")
	c.drawString(4.5 * inch, y, "Unit")
	c.drawString(5.5 * inch, y, "Tax")
	c.drawString(6.2 * inch, y, "Line")

	c.setFont("Helvetica", 10)
	y -= 0.15 * inch
	c.line(1 * inch, y, 7.5 * inch, y)
	y -= 0.15 * inch

	for item in payload.items:
		if y < 1.5 * inch:
			c.showPage()
			y = height - 1 * inch
			c.setFont("Helvetica", 10)
		line_amount = Decimal(item.quantity) * Decimal(item.unit_price)
		line_tax = line_amount * Decimal(item.tax_rate)
		line_total = to_money(line_amount + line_tax)
		c.drawString(1 * inch, y, item.description[:60])
		c.drawRightString(4.3 * inch, y, str(item.quantity))
		c.drawRightString(5.3 * inch, y, f"{payload.currency} {to_money(Decimal(item.unit_price))}")
		c.drawRightString(6.0 * inch, y, f"{int(Decimal(item.tax_rate) * 100)}%")
		c.drawRightString(7.4 * inch, y, f"{payload.currency} {line_total}")
		y -= 0.22 * inch

	y -= 0.1 * inch
	c.line(4.8 * inch, y, 7.5 * inch, y)
	y -= 0.2 * inch
	c.setFont("Helvetica-Bold", 11)
	c.drawString(4.9 * inch, y, "Subtotal:")
	c.drawRightString(7.4 * inch, y, f"{payload.currency} {totals.subtotal}")
	y -= 0.22 * inch
	c.drawString(4.9 * inch, y, "Tax:")
	c.drawRightString(7.4 * inch, y, f"{payload.currency} {totals.tax}")
	y -= 0.25 * inch
	c.setFont("Helvetica-Bold", 12)
	c.drawString(4.9 * inch, y, "Total:")
	c.drawRightString(7.4 * inch, y, f"{payload.currency} {totals.total}")

	if payload.notes:
		y -= 0.4 * inch
		c.setFont("Helvetica-Oblique", 10)
		c.drawString(1 * inch, y, f"Notes: {payload.notes[:90]}")

	c.showPage()
	c.save()
	pdf_bytes = buffer.getvalue()
	buffer.close()
	return pdf_bytes


app = FastAPI(title="FastAPI Invoicer", version="1.0.0")


@app.get("/health")
def health() -> dict:
	return {"status": "ok"}


@app.post("/invoices/preview", response_model=InvoiceTotals)
def preview_invoice(payload: InvoiceRequest) -> InvoiceTotals:
	if not payload.items:
		raise HTTPException(status_code=400, detail="Invoice must contain at least one item")
	return calculate_totals(payload.items)


@app.post("/invoices/pdf")
def create_invoice_pdf(payload: InvoiceRequest) -> StreamingResponse:
	if not payload.items:
		raise HTTPException(status_code=400, detail="Invoice must contain at least one item")

	totals = calculate_totals(payload.items)
	pdf_content = build_invoice_pdf(payload, totals)
	filename = f"invoice-{payload.invoice_number}.pdf"
	return StreamingResponse(
		BytesIO(pdf_content),
		media_type="application/pdf",
		headers={"Content-Disposition": f"attachment; filename={filename}"},
	)


