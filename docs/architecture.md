# Malawi FiscalGuard: Architectural Specification

## 1. System Overview

Malawi FiscalGuard is a multi-tier fiscal intelligence, invoice audit, and anomaly detection platform. It is engineered to identify tax manipulation, duplicate claiming, arithmetic discrepancy, and suspicious transaction velocities across fiscal invoice datasets.

```
+-----------------------------------------------------------------------------------------+
|                                    PRESENTATION LAYER                                   |
|   React 19 + TypeScript + Vite + Tailwind CSS + Recharts + Lucide + Context RBAC       |
+--------------------------------------------+--------------------------------------------+
                                             |  REST JSON / Multi-Part Streams
                                             v
+-----------------------------------------------------------------------------------------+
|                                    APPLICATION API                                      |
|    FastAPI (Async ASGI) + Pydantic v2 + OAuth2 JWT Bearer + Audit Middleware           |
+-------------------+------------------------+--------------------------------------------+
                    |                        |
                    v                        v
+-----------------------------------+   +-------------------------------------------------+
|       ANOMALY DETECTION CORE      |   |            DATA INGESTION PIPELINE              |
|  - Statutory Rule Engine (16.5%)  |   |  - SHA-256 Checksum Idempotency                 |
|  - Isolation Forest Outliers      |   |  - Row Quarantine Isolation                     |
|  - Risk Scoring & Action Hints    |   |  - Memory-Buffered CSV Stream                   |
+-------------------+---------------+   +--------------------+----------------------------+
                    |                                        |
                    +--------------------+-------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------------+
|                                  PERSISTENCE LAYER                                      |
|   SQLAlchemy 2.0 ORM + Alembic Migrations + PostgreSQL 16 (or SQLite Local Portability) |
|   Users | Businesses | Imports | Transactions | Alerts | Investigations | Audit Logs    |
+-----------------------------------------------------------------------------------------+
```

## 2. Core Subsystems

### 2.1 Ingestion & Quarantine Pipeline
1. **Idempotent Batch Checksumming**: Every upload is hashed with SHA-256. Re-uploading an identical batch returns existing statistics without duplicating transaction rows.
2. **Row-Level Quarantine**: Rows failing date parsing, monetary conversion, or required columns are diverted to `import_row_errors` table with row indices and diagnostic messages.
3. **Automated Taxpayer Registry**: Unrecognized business references (TPINs) are dynamically registered into the business directory without interrupting the batch.

### 2.2 Anomaly Detection Core
- **Deterministic Statutory Rules**:
  - `RULE-ARITH-001`: Stated invoice total != Taxable Amount + VAT Amount.
  - `RULE-VAT-002`: VAT calculation deviates from Malawi statutory 16.5% standard VAT rate outside configured margin.
  - `RULE-DUP-003`: Duplicate invoice numbers under the same taxpayer composite key.
  - `RULE-PAY-004`: Invoice amount diverges from bank settlement voucher.
  - `RULE-PAY-005`: High-value invoice (> MWK 100,000) lacking payment trace.
  - `RULE-REF-006`: Negative or credit adjustment claim requiring verified debit notes.
  - `RULE-STAT-007`: Magnitude > 6x taxpayer historical median amount.
- **Unsupervised Machine Learning (Isolation Forest)**:
  - Six numerical features: `log_total_amount`, `vat_to_taxable_ratio`, `payment_discrepancy_ratio`, `has_payment_ref`, `is_round_magnitude`, `amount_deviation_ratio`.
  - Feature scaling with `StandardScaler`.
  - Contamination set to 0.05.
  - Continuous outlier score converted into transparent 0-100 risk score with top contributing factors.

### 2.3 Investigation Case Dossier Workflow
- Permitted states: `New` -> `Under Review` -> `Escalated` -> `Resolved` / `Dismissed`.
- Every transition logs an immutable entry to `audit_logs`.
- Multi-user threaded notes attached to case records.
