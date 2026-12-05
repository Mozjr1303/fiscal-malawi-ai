import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from decimal import Decimal

# Fixed random seed for repeatability
RANDOM_SEED = 42
random.seed(RANDOM_SEED)

BUSINESSES = [
    {"ref": "MRA-TPIN-100234", "name": "Nyika Agro Supplies Ltd", "cat": "Agriculture & Inputs", "median": 125000},
    {"ref": "MRA-TPIN-100582", "name": "Viphya Timber & Woodworks", "cat": "Manufacturing", "median": 450000},
    {"ref": "MRA-TPIN-100891", "name": "Lakeview Freight Logistics", "cat": "Transport & Freight", "median": 850000},
    {"ref": "MRA-TPIN-101044", "name": "Zomba Technical Consultants", "cat": "Professional Services", "median": 280000},
    {"ref": "MRA-TPIN-101429", "name": "Majete Hardware & Construction", "cat": "Construction & Hardware", "median": 620000},
    {"ref": "MRA-TPIN-101903", "name": "Blantyre Wholesale Dist Ltd", "cat": "Wholesale Trade", "median": 1400000},
    {"ref": "MRA-TPIN-102211", "name": "Lilongwe Pharma Distributors", "cat": "Pharmaceuticals", "median": 950000},
    {"ref": "MRA-TPIN-102789", "name": "Mulanje Tea Processors", "cat": "Agro-processing", "median": 1850000},
    {"ref": "MRA-TPIN-103342", "name": "Dwangwa Sugarcane Hauliers", "cat": "Logistics & Transport", "median": 340000},
    {"ref": "MRA-TPIN-103890", "name": "Mchinji Grain Traders Ltd", "cat": "Grain & Produce", "median": 520000},
    {"ref": "MRA-TPIN-104112", "name": "Kasungu Seed Specialists", "cat": "Agriculture & Inputs", "median": 175000},
    {"ref": "MRA-TPIN-104567", "name": "Chintheche Eco-Lodge & Safaris", "cat": "Hospitality & Tourism", "median": 310000},
    {"ref": "MRA-TPIN-105021", "name": "Mangochi Cold Storage Fish", "cat": "Fisheries & Refrigeration", "median": 780000},
    {"ref": "MRA-TPIN-105634", "name": "Salima Solar Energy Systems", "cat": "Renewable Energy", "median": 1100000},
    {"ref": "MRA-TPIN-106189", "name": "Karonga Mining Equipment Ltd", "cat": "Mining & Industrial", "median": 2400000},
]

STANDARD_VAT_RATE = 0.165 # 16.5% statutory rate in Malawi

def generate_dataset(total_records: int = 5000, anomaly_rate: float = 0.08):
    records = []
    base_date = datetime(2026, 1, 1, 8, 0, 0, tzinfo=timezone.utc)
    
    num_anomalies = int(total_records * anomaly_rate)
    normal_records_count = total_records - num_anomalies

    # 1. Generate Clean / Normal Records
    print(f"Generating {normal_records_count} clean records...")
    for i in range(normal_records_count):
        biz = random.choice(BUSINESSES)
        # Lognormal distribution around business median
        multiplier = random.lognormvariate(0.0, 0.5)
        taxable = round(biz["median"] * multiplier, 2)
        vat = round(taxable * STANDARD_VAT_RATE, 2)
        total = round(taxable + vat, 2)
        
        # Transaction date spread over past 300 days
        days_offset = random.randint(0, 300)
        minutes_offset = random.randint(0, 1440)
        tx_date = base_date + timedelta(days=days_offset, minutes=minutes_offset)

        invoice_seq = i + 10001
        invoice_num = f"INV-{biz['ref'][-6:]}-{invoice_seq}"
        payment_ref = f"PAY-NBM-{random.randint(100000, 999999)}"
        payment_amount = total

        records.append({
            "business_reference": biz["ref"],
            "business_name": biz["name"],
            "invoice_number": invoice_num,
            "transaction_date": tx_date.strftime("%Y-%m-%d %H:%M:%S"),
            "taxable_amount": f"{taxable:.2f}",
            "vat_amount": f"{vat:.2f}",
            "total_amount": f"{total:.2f}",
            "currency": "MWK",
            "payment_reference": payment_ref,
            "payment_amount": f"{payment_amount:.2f}",
            "is_anomaly": 0,
            "anomaly_type": "None"
        })

    # 2. Generate Planted Anomalies (Distributed across realistic fraud/manipulation patterns)
    print(f"Planting {num_anomalies} deliberate anomalies with varied patterns...")
    anomaly_types = [
        "Arithmetic Mismatch",
        "Non-Standard VAT Calculation",
        "Duplicate Invoice Reference",
        "Payment Amount Discrepancy",
        "High-Value Missing Payment Trace",
        "Extreme Value Outlier",
        "Suspicious Credit Adjustment",
        "Velocity Burst Outlier"
    ]

    for j in range(num_anomalies):
        atype = anomaly_types[j % len(anomaly_types)]
        biz = random.choice(BUSINESSES)
        days_offset = random.randint(0, 300)
        minutes_offset = random.randint(0, 1440)
        tx_date = base_date + timedelta(days=days_offset, minutes=minutes_offset)
        invoice_seq = normal_records_count + j + 20000
        invoice_num = f"INV-{biz['ref'][-6:]}-{invoice_seq}"

        taxable = round(biz["median"] * random.uniform(0.8, 2.5), 2)
        vat = round(taxable * STANDARD_VAT_RATE, 2)
        total = round(taxable + vat, 2)
        payment_ref = f"PAY-STD-{random.randint(100000, 999999)}"
        payment_amount = total

        if atype == "Arithmetic Mismatch":
            # Total does not equal taxable + vat (e.g. padded total)
            padding = random.choice([25000.0, 50000.0, 150000.0, -18000.0])
            total = round(taxable + vat + padding, 2)
            payment_amount = total

        elif atype == "Non-Standard VAT Calculation":
            # Arbitrary VAT rate (e.g. 5%, 30%, or flat fake VAT)
            fake_rate = random.choice([0.05, 0.08, 0.25, 0.35])
            vat = round(taxable * fake_rate, 2)
            total = round(taxable + vat, 2)
            payment_amount = total

        elif atype == "Duplicate Invoice Reference":
            # Reuse an existing invoice number from this taxpayer
            prev_tx = random.choice([r for r in records if r["business_reference"] == biz["ref"]])
            invoice_num = prev_tx["invoice_number"]

        elif atype == "Payment Amount Discrepancy":
            # Invoice total differs significantly from actual payment voucher
            payment_amount = round(total * random.choice([0.65, 0.80, 1.40]), 2)

        elif atype == "High-Value Missing Payment Trace":
            # High value transaction but blank payment reference and zero payment
            taxable = round(biz["median"] * random.uniform(5.0, 9.0), 2)
            vat = round(taxable * STANDARD_VAT_RATE, 2)
            total = round(taxable + vat, 2)
            payment_ref = ""
            payment_amount = ""

        elif atype == "Extreme Value Outlier":
            # 15x to 25x normal taxpayer magnitude
            taxable = round(biz["median"] * random.uniform(15.0, 25.0), 2)
            vat = round(taxable * STANDARD_VAT_RATE, 2)
            total = round(taxable + vat, 2)
            payment_amount = total

        elif atype == "Suspicious Credit Adjustment":
            # Negative amount or refund voucher
            taxable = -round(biz["median"] * random.uniform(0.5, 1.8), 2)
            vat = round(taxable * STANDARD_VAT_RATE, 2)
            total = round(taxable + vat, 2)
            payment_amount = total

        elif atype == "Velocity Burst Outlier":
            # Clustered transactions on the exact same date and hour
            taxable = round(biz["median"] * 3.5, 2)
            vat = round(taxable * STANDARD_VAT_RATE, 2)
            total = round(taxable + vat, 2)
            payment_amount = total

        records.append({
            "business_reference": biz["ref"],
            "business_name": biz["name"],
            "invoice_number": invoice_num,
            "transaction_date": tx_date.strftime("%Y-%m-%d %H:%M:%S"),
            "taxable_amount": f"{taxable:.2f}",
            "vat_amount": f"{vat:.2f}",
            "total_amount": f"{total:.2f}",
            "currency": "MWK",
            "payment_reference": payment_ref,
            "payment_amount": f"{payment_amount:.2f}" if payment_amount != "" else "",
            "is_anomaly": 1,
            "anomaly_type": atype
        })

    # Shuffle dataset so anomalies are evenly distributed
    random.shuffle(records)

    # Write output files
    out_dir = Path("ml/data")
    out_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Demonstration CSV for User Import (Excludes ground truth labels to ensure authentic blind evaluation)
    import_csv_path = out_dir / "malawi_fiscal_demo_transactions.csv"
    with open(import_csv_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "business_reference", "business_name", "invoice_number",
            "transaction_date", "taxable_amount", "vat_amount",
            "total_amount", "currency", "payment_reference", "payment_amount"
        ])
        for r in records:
            writer.writerow([
                r["business_reference"], r["business_name"], r["invoice_number"],
                r["transaction_date"], r["taxable_amount"], r["vat_amount"],
                r["total_amount"], r["currency"], r["payment_reference"], r["payment_amount"]
            ])

    # 2. Ground Truth Evaluation Dataset (Contains planted labels for benchmark verification)
    gt_csv_path = out_dir / "malawi_fiscal_ground_truth.csv"
    with open(gt_csv_path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "business_reference", "business_name", "invoice_number",
            "transaction_date", "taxable_amount", "vat_amount",
            "total_amount", "currency", "payment_reference", "payment_amount",
            "is_anomaly", "anomaly_type"
        ])
        for r in records:
            writer.writerow([
                r["business_reference"], r["business_name"], r["invoice_number"],
                r["transaction_date"], r["taxable_amount"], r["vat_amount"],
                r["total_amount"], r["currency"], r["payment_reference"], r["payment_amount"],
                r["is_anomaly"], r["anomaly_type"]
            ])

    print(f"Generated {len(records)} records successfully.")
    print(f"Importable demo file: {import_csv_path}")
    print(f"Ground truth dataset: {gt_csv_path}")

if __name__ == "__main__":
    generate_dataset(5000, anomaly_rate=0.08)
