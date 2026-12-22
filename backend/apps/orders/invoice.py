from fpdf import FPDF

from .models import Order


def _ascii_safe(value: str) -> str:
    return (value or "").encode("latin-1", "replace").decode("latin-1")


def build_invoice_pdf(order: Order) -> bytes:
    """Build a downloadable invoice PDF strictly from order snapshots."""
    from apps.dashboard.settings_service import get_site_settings

    site_settings = get_site_settings()
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 10, _ascii_safe(site_settings.store_name), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 90, 90)
    header_sub = "Tax Invoice"
    if site_settings.contact_email:
        header_sub = f"Tax Invoice - {_ascii_safe(site_settings.contact_email)}"
    pdf.cell(0, 6, header_sub, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    pdf.set_text_color(20, 20, 20)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(100, 7, f"Order: {_ascii_safe(order.order_number)}")
    pdf.set_font("Helvetica", "", 10)
    placed = order.created_at.strftime("%Y-%m-%d %H:%M UTC")
    pdf.cell(0, 7, f"Date: {placed}", align="R", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(
        100,
        6,
        f"Payment: {_ascii_safe(order.get_payment_method_display())} ({order.payment_status})",
    )
    pdf.cell(
        0,
        6,
        f"Status: {_ascii_safe(order.status.capitalize())}",
        align="R",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(6)

    addr = order.shipping_address_snapshot or {}
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 6, "Shipping Address", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for line in [
        addr.get("recipient_name", ""),
        addr.get("line1", ""),
        addr.get("line2", ""),
        f"{addr.get('city', '')}, {addr.get('state', '')} {addr.get('postal_code', '')}".strip(
            ", "
        ),
        addr.get("country", ""),
        f"Phone: {addr.get('phone', '')}" if addr.get("phone") else "",
    ]:
        if line:
            pdf.cell(0, 5, _ascii_safe(line), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    pdf.set_fill_color(240, 236, 230)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(85, 8, "Item", border=1, fill=True)
    pdf.cell(35, 8, "SKU", border=1, fill=True)
    pdf.cell(20, 8, "Qty", border=1, align="C", fill=True)
    pdf.cell(25, 8, "Unit (INR)", border=1, align="R", fill=True)
    pdf.cell(25, 8, "Total (INR)", border=1, align="R", fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 9)
    for item in order.items.all():
        name = item.product_name_snapshot
        if item.variant_label_snapshot:
            name = f"{name} ({item.variant_label_snapshot})"
        name_text = _ascii_safe(name[:42])
        pdf.cell(85, 8, name_text, border=1)
        pdf.cell(35, 8, _ascii_safe(item.sku_snapshot[:18]), border=1)
        pdf.cell(20, 8, str(item.quantity), border=1, align="C")
        pdf.cell(25, 8, f"{item.unit_price:.2f}", border=1, align="R")
        pdf.cell(
            25, 8, f"{item.line_total:.2f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT"
        )

    pdf.ln(4)
    summary_rows = [("Subtotal", f"INR {order.subtotal:.2f}")]
    if order.discount_amount > 0:
        label = (
            f"Discount ({order.coupon_code_snapshot})" if order.coupon_code_snapshot else "Discount"
        )
        summary_rows.append((label, f"-INR {order.discount_amount:.2f}"))
    summary_rows.append(("Shipping", f"INR {order.shipping_fee:.2f}"))
    summary_rows.append(("Tax", f"INR {order.tax_amount:.2f}"))

    for label, value in summary_rows:
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(140, 6, "")
        pdf.cell(25, 6, _ascii_safe(label), align="R")
        pdf.cell(25, 6, value, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(140, 8, "")
    pdf.cell(25, 8, "Total", align="R")
    pdf.cell(25, 8, f"INR {order.total_amount:.2f}", align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(8)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(110, 110, 110)
    pdf.cell(
        0,
        5,
        "Prices are inclusive of applicable taxes. Generated from immutable order snapshots.",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    return bytes(pdf.output())
