import os
import sys
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal

# Add root and backend directory to sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
backend_path = ROOT_DIR / "backend"
sys.path.insert(0, str(backend_path))
sys.path.insert(0, str(ROOT_DIR))

from app.db.base import Base
from app.db.session import engine, SessionLocal
from app.models.user import User
from app.models.business import Business
from app.models.import_batch import ImportBatch
from app.models.transaction import Transaction
from app.models.audit_log import AuditLog
from app.core.security import get_password_hash
from app.detection.engine import detection_engine
from scripts.generate_demo_data import BUSINESSES, generate_dataset

def seed_database():
    print("Creating database schema...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # 1. Seed Initial Role Users
        users_to_seed = [
            ("admin@fiscalguard.mw", "Chikondi Phiri (Administrator)", "Administrator", "FiscalGuard@2026"),
            ("analyst@fiscalguard.mw", "Taonga Banda (Senior Analyst)", "Analyst", "FiscalGuard@2026"),
            ("investigator@fiscalguard.mw", "Kondwani Mwale (Lead Investigator)", "Investigator", "FiscalGuard@2026"),
            ("auditor@fiscalguard.mw", "Grace Chiumia (Oversight Auditor)", "Auditor", "FiscalGuard@2026"),
        ]

        created_users = {}
        for email, name, role, pwd in users_to_seed:
            existing = db.query(User).filter(User.email == email).first()
            if not existing:
                u = User(
                    email=email,
                    full_name=name,
                    role=role,
                    password_hash=get_password_hash(pwd),
                    is_active=True
                )
                db.add(u)
                db.flush()
                created_users[role] = u
                print(f"Created user: {email} [{role}]")
            else:
                created_users[role] = existing

        # 2. Seed Taxpayer Businesses
        biz_map = {}
        for b in BUSINESSES:
            existing_biz = db.query(Business).filter(Business.business_reference == b["ref"]).first()
            if not existing_biz:
                biz = Business(
                    business_reference=b["ref"],
                    display_name=b["name"],
                    business_category=b["cat"],
                    registration_reference=f"REG-MW-{b['ref'][-6:]}"
                )
                db.add(biz)
                db.flush()
                biz_map[b["ref"]] = biz
            else:
                biz_map[b["ref"]] = existing_biz
        db.commit()
        print(f"Verified {len(biz_map)} registered businesses.")

        # 3. Check if transactions already exist; if not, generate demo dataset and seed
        tx_count = db.query(Transaction).count()
        if tx_count == 0:
            print("Database has no transactions. Generating demonstration batch (1,500 initial records)...")
            demo_csv = Path("ml/data/malawi_fiscal_demo_transactions.csv")
            if not demo_csv.exists():
                generate_dataset(total_records=2000, anomaly_rate=0.08)

            # Create import batch record
            batch = ImportBatch(
                original_filename="malawi_fiscal_demo_seed.csv",
                file_checksum="seed-checksum-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S"),
                uploaded_by=created_users["Administrator"].id,
                total_rows=0,
                accepted_rows=0,
                rejected_rows=0,
                processing_status="Processing"
            )
            db.add(batch)
            db.flush()

            # Read and load rows
            import csv
            loaded_txs = []
            with open(demo_csv, mode="r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                row_idx = 1
                for row in reader:
                    if row_idx > 1500: # Seed first 1,500 records initially
                        break
                    b_ref = row["business_reference"]
                    biz = biz_map.get(b_ref)
                    if not biz:
                        continue

                    dt = datetime.strptime(row["transaction_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                    pay_amt = Decimal(row["payment_amount"]) if row.get("payment_amount") else None

                    tx = Transaction(
                        import_id=batch.id,
                        business_id=biz.id,
                        invoice_number=row["invoice_number"],
                        transaction_date=dt,
                        taxable_amount=Decimal(row["taxable_amount"]),
                        vat_amount=Decimal(row["vat_amount"]),
                        total_amount=Decimal(row["total_amount"]),
                        currency=row["currency"],
                        payment_reference=row.get("payment_reference") or None,
                        payment_amount=pay_amt,
                        validation_status="Valid",
                        source_row_number=row_idx
                    )
                    db.add(tx)
                    loaded_txs.append(tx)
                    row_idx += 1

            batch.total_rows = len(loaded_txs)
            batch.accepted_rows = len(loaded_txs)
            batch.rejected_rows = 0
            batch.processing_status = "Completed"
            batch.completed_at = datetime.now(timezone.utc)
            db.commit()
            print(f"Persisted {len(loaded_txs)} transactions into database.")

            # 4. Run Detection Engine on initial batch
            print("Running anomaly detection engine on seeded records...")
            alerts = detection_engine.run_detection_for_transactions(db, loaded_txs)
            print(f"Generated {len(alerts)} initial anomaly alerts.")

            # 5. Log audit trail
            audit = AuditLog(
                actor_id=created_users["Administrator"].id,
                action="DATABASE_SEED",
                entity_type="System",
                entity_id="init-seed",
                request_reference="SEED-INITIAL",
                metadata_json='{"action": "seed_initial_data", "records_seeded": 1500}'
            )
            db.add(audit)
            db.commit()

        print("\n=== Malawi FiscalGuard Database Seeding Complete ===")
        print("Default credentials:")
        print("  Administrator : admin@fiscalguard.mw / FiscalGuard@2026")
        print("  Analyst       : analyst@fiscalguard.mw / FiscalGuard@2026")
        print("  Investigator  : investigator@fiscalguard.mw / FiscalGuard@2026")
        print("  Auditor       : auditor@fiscalguard.mw / FiscalGuard@2026")

    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
