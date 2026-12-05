"""
Generate synthetic benchmark dataset matching the UCI Online Retail II schema:
Attributes: Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country
Includes standard retail transactions, cancellations ('C' prefix), negative returns, and high-value orders.
"""
import csv
import os
import random
from datetime import datetime, timedelta

OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "ml", "data", "uci_online_retail_ii_sample.csv")

SAMPLE_ITEMS = [
    ("21212", "PACK OF 72 RETRO SPOT PAPER CHAINS", 1.25),
    ("85123A", "WHITE HANGING HEART T-LIGHT HOLDER", 2.55),
    ("84879", "ASSORTED COLOUR BIRD ORNAMENT", 1.69),
    ("22423", "REGENCY CAKESTAND 3 TIER", 12.75),
    ("47566", "PARTY BUNTING", 4.95),
    ("20725", "LUNCH BAG RED RETROSPOT", 1.65),
    ("22383", "LUNCH BAG SUKI  DESIGN", 1.65),
    ("85099B", "JUMBO BAG RED RETROSPOT", 1.95),
    ("21931", "JUMBO STORAGE BAG SUKI", 1.95),
    ("20727", "LUNCH BAG  BLACK SKULL.", 1.65),
    ("22086", "PAPER CHAIN KIT 50'S CHRISTMAS", 2.55),
    ("POST", "POSTAGE", 18.00),
    ("M", "MANUAL", 55.00),
    ("BANK CHARGES", "Bank Charges", 15.00),
]

COUNTRIES = ["Malawi", "United Kingdom", "South Africa", "Zambia", "Germany", "France"]

def generate_uci_retail_sample(num_records=100):
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    records = []
    
    start_date = datetime(2024, 1, 15, 8, 30, 0)
    customer_ids = [13085, 13078, 15362, 18102, 14646, 14911, 12415, 17841, 12569]
    
    invoice_seq = 489434
    
    for i in range(num_records):
        cust_id = random.choice(customer_ids)
        country = random.choice(COUNTRIES)
        item = random.choice(SAMPLE_ITEMS)
        stock_code, desc, unit_price = item
        
        tx_date = start_date + timedelta(days=random.randint(0, 180), hours=random.randint(0, 8), minutes=random.randint(0, 59))
        date_str = tx_date.strftime("%Y-%m-%d %H:%M:%S")
        
        # 10% chance of cancellation / credit note (starts with 'C' and negative quantity)
        is_cancellation = (i % 10 == 0 and i > 0)
        
        if is_cancellation:
            invoice_no = f"C{invoice_seq - random.randint(1, 5)}"
            quantity = -random.randint(1, 12)
        else:
            invoice_seq += 1
            invoice_no = str(invoice_seq)
            quantity = random.randint(1, 48)
            
        records.append({
            "Invoice": invoice_no,
            "StockCode": stock_code,
            "Description": desc,
            "Quantity": quantity,
            "InvoiceDate": date_str,
            "Price": unit_price,
            "Customer ID": cust_id,
            "Country": country
        })

    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as f:
        fieldnames = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price", "Customer ID", "Country"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    print(f"Generated {len(records)} UCI Online Retail II records at {OUTPUT_PATH}")

if __name__ == "__main__":
    generate_uci_retail_sample(120)
