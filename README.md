---
title: FISCAL MALAWI
emoji: 🛡️
colorFrom: green
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
short_description: AI-Powered Hybrid Banking Transaction Fraud Detection Platform
---

# FISCAL MALAWI

> **Subtitle**: AI-Powered Hybrid Banking Transaction Fraud Detection Platform  
> **Status**: Independent Prototype Demonstrator — Built for Malawian Banking & Financial Integrity (MWK)  
> **Notice**: This system operates using clearly labelled synthetic demonstration data and uploaded CSV ledgers/statements. It is not connected to a live commercial bank or official MRA endpoint.

---

## 1. Project Overview & Problem Statement

In developing economies, domestic revenue mobilisation is critical for financing social and economic development. A major challenge in fiscal administration is identifying unusual transactions, duplicate invoice claims, arithmetic manipulation, and VAT calculation discrepancies across high-volume invoicing data.

**Malawi FiscalGuard** is an end-to-end web application that ingests fiscal invoice records, isolates data quality defects in a quarantine pipeline, evaluates records through deterministic tax rules (Malawi statutory 16.5% standard VAT) and unsupervised machine learning (Isolation Forest), and provides investigators with transparent case dossiers and audit trails.

---

## 2. Key Capabilities & Core Features

1. **Secure Authentication & RBAC**:
   - Salted PBKDF2-HMAC-SHA256 password hashing.
   - 4 institutional roles: *Administrator*, *Senior Analyst*, *Investigator*, *Oversight Auditor*.
2. **Executive Telemetry Dashboard**:
   - Real-time KPI summary (total transactions, flagged anomalies, open investigations, quarantine counts).
   - Interactive Recharts visualisations: transaction trajectories, risk severity donut, anomaly type distribution.
3. **Data Ingestion & Quarantine Pipeline**:
   - SHA-256 batch checksumming for idempotent uploads.
   - Row-level format validation (taxable amounts, dates, VAT totals).
   - Quarantines malformed records with line numbers and diagnostic logs without silently discarding batches.
4. **Dual Detection Engine**:
   - **Deterministic Statutory Rules**: 7 rules covering arithmetic discrepancies, 16.5% VAT calculation errors, duplicate invoice numbers, missing payment vouchers, extreme values, and suspicious credits.
   - **Unsupervised Machine Learning**: Scikit-Learn Isolation Forest trained on scaled numerical fiscal features.
   - **Explainable Scoring**: Transparent 0–100 risk score with documented evidence and suggested reviewer next steps.
5. **Investigation Case Management**:
   - Full case workflow (`New` -> `Under Review` -> `Escalated` -> `Resolved` / `Dismissed`).
   - Investigator assignment, findings documentation, resolution notes, and multi-user threaded notes.
6. **Regulatory Reporting & Export**:
   - Executive exposure summaries by severity level and top flagged taxpayers.
   - Spreadsheet formula injection protection (CWE-1236) on CSV exports.
7. **Empirical Model Evaluation**:
   - Precision, Recall, F1-Score, False Positive Rate, and Confusion Matrix benchmarks evaluated against ground-truth synthetic data.
8. **Immutable Audit Trail**:
   - Automatic recording of user logins, uploads, case state transitions, and exports.

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS v4, React Router 7, Recharts, Lucide Icons |
| **Backend** | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Uvicorn |
| **Machine Learning** | Scikit-Learn (Isolation Forest), NumPy, Pandas, Joblib |
| **Database** | PostgreSQL 16 (Production) / SQLite with forward-slash URI (Local Portability) |
| **Testing** | Pytest 8, HTTPX, Starlette TestClient |
| **DevOps** | Docker, Docker Compose, Nginx |

---

## 4. Local Quickstart (Windows PowerShell)

### Prerequisites
- Python 3.11+
- Node.js v20+ and npm

### 1. Generate Synthetic Data & Seed Database
```powershell
# Generate 5,000 synthetic records with planted anomalies
python scripts/generate_demo_data.py

# Train and persist the Isolation Forest artifact
python ml/train.py

# Benchmark detection metrics
python ml/evaluate.py

# Seed database with initial users, taxpayers, and transactions
python scripts/seed_database.py
```

### 2. Run Database Migrations
```powershell
cd backend
alembic upgrade head
cd ..
```

### 3. Launch Backend API
```powershell
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- Interactive API Documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health Check: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

### 4. Launch Frontend Web UI
In a separate terminal:
```powershell
cd frontend
npm run dev
```
- Open application in browser: [http://localhost:5173](http://localhost:5173)

---

## 5. Preset Demonstration Credentials

| Role | Email Address | Password |
|---|---|---|
| **Administrator** | `admin@fiscalguard.mw` | `FiscalGuard@2026` |
| **Senior Analyst** | `analyst@fiscalguard.mw` | `FiscalGuard@2026` |
| **Lead Investigator** | `investigator@fiscalguard.mw` | `FiscalGuard@2026` |
| **Oversight Auditor** | `auditor@fiscalguard.mw` | `FiscalGuard@2026` |

---

## 6. Automated Testing

Execute the comprehensive automated test suite:
```powershell
cd backend
pytest -v
```
All 15 automated test cases verify health endpoints, token authentication, RBAC restrictions, statutory rules, ML inference, CSV quarantine, case lifecycles, formula-safe exports, and audit logging.

---

## 7. Docker Deployment

Deploy the complete multi-container stack with PostgreSQL:
```bash
docker-compose up --build -d
```
- **Frontend Web UI**: `http://localhost:3000`
- **Backend API**: `http://localhost:8000`
- **PostgreSQL Database**: `localhost:5432`

---

## 8. Documentation Index

- [Architecture Blueprint](docs/architecture.md)
- [REST API Specification](docs/api.md)
- [Database Schema & Data Dictionary](docs/data_dictionary.md)
- [Cybersecurity & RBAC Controls](docs/security.md)
- [Deployment & Operations Manual](docs/deployment.md)
- [Malawi 2063 Alignment & Institutional Pilot Proposal](docs/pilot_proposal.md)
- [Implementation Milestone Tracking](docs/implementation-status.md)
