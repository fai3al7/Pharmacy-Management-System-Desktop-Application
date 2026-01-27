import os

def generate_bill(sale_id, med_name, med_batch, quantity, unit_price, subtotal,
                  discount_pct, discount_amt, tax_pct, tax_amt, net_total, sale_date):
    if not os.path.exists("bills"):
        os.makedirs("bills")

    is_return = float(net_total) < 0
    filename = f"bills/bill_{sale_id}.txt"

    q_display = abs(int(quantity))
    unit = abs(float(unit_price))
    subtotal_display = abs(float(subtotal))
    discount_amt_display = abs(float(discount_amt)) if discount_amt is not None else 0.0
    tax_amt_display = abs(float(tax_amt)) if tax_amt is not None else 0.0
    net_display = abs(float(net_total))

    with open(filename, "w", encoding="utf-8") as f:
        f.write("=" * 40 + "\n")
        # Pharmacy Name at top
        title = "INSAF PHARMACY"
        f.write(f"{title.center(40)}\n")
        f.write("=" * 40 + "\n")
        f.write(f"Bill No: {sale_id}\n")
        f.write(f"Date: {sale_date}\n")
        f.write("-" * 40 + "\n")
        f.write(f"Medicine: {med_name}\n")
        # We removed batch in schema; show N/A if passed None
        med_batch = med_batch if med_batch else "N/A"
        f.write(f"Batch: {med_batch}\n")
        f.write(f"{'Returned Qty' if is_return else 'Quantity'}: {q_display}\n")
        f.write(f"Unit Price: Rs. {unit:.2f}\n")
        f.write(f"Subtotal: Rs. {subtotal_display:.2f}\n")
        if discount_amt_display > 0:
            f.write(f"Discount: Rs. {discount_amt_display:.2f} ({discount_pct:.2f}%)\n")
        if tax_amt_display > 0:
            f.write(f"Tax: Rs. {tax_amt_display:.2f} ({tax_pct:.2f}%)\n")
        f.write("-" * 40 + "\n")
        f.write(f"Total: Rs. {net_display:.2f}\n")
        f.write("=" * 40 + "\n")
        f.write("Thank you for your visit!\n")
        f.write("Note: This is a system-generated bill.\n")