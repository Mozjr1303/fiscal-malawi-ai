# Malawi FiscalGuard — Enterprise Architecture & Production Deployment Guide

## 1. Executive Architecture Overview

**Malawi FiscalGuard** is an enterprise fiscal intelligence, statutory **16.5% Standard Value-Added Tax (VAT)** reconciliation, Electronic Fiscal Device (**MRA EISAPI v1**) verification, and hybrid anomaly detection platform tailored for Malawi (`MWK`) and aligned with the **Malawi 2063** Domestic Revenue Mobilisation pillars.

```mermaid
flowchart LR
    CLIENT["React 19 SPA (Obsidian & Orange UI)"] -->|HTTPS / REST| MW["Security, Trace ID & Rate Limit Middleware"]
    EXT["External ERP / POS / E-Commerce"] -->|X-API-Key: fg_live_...| MW
    MW --> API["FastAPI v1 Router & Granular RBAC"]

    subgraph BRAIN["5-Engine Central Intelligence Brain"]
        R1["1. Deterministic Statutory Rule Engine (11 Rules)"]
        R2["2. Supervised Random Forest Classifier (UCI Retail II + MW)"]
        R3["3. Unsupervised Isolation Forest (6-Feature Outlier Engine)"]
        R4["4. MRA EISAPI v1 Electronic Invoicing Gateway"]
        R5["5. Air-Gapped Sovereign Forensic AI Copilot"]
    end

    API --> BRAIN
    API --> DB[("PostgreSQL / SQLite Relational Ledger & Audit Trail")]
```

---

## 2. Database Schema & Indexing Architecture

| Table | Purpose | Key Indexes & Constraints |
| :--- | :--- | :--- |
| `users` | Institutional accounts with PBKDF2-HMAC-SHA256 password hashes and RBAC roles (`Administrator`, `Analyst`, `Investigator`, `Auditor`) | `email` (Unique Index) |
| `businesses` | Registered taxpayers and suppliers (TPIN / Business Reference) | `business_reference` (Unique Index) |
| `imports` & `import_row_errors` | Idempotent CSV ingestion batches with SHA-256 file checksums and quarantined row diagnostics | `file_checksum` (Index), `import_id` (FK Index) |
| `transactions` | Fiscal invoice ledger in `MWK` (`taxable_amount`, `vat_amount`, `total_amount`, `payment_reference`, `payment_amount`) | Composite: `ix_transactions_biz_invoice`, `ix_transactions_date_total`, `ix_transactions_date_status` |
| `anomaly_alerts` | Triggered rule & ML findings with quantitative `evidence_json` and review states | Composite: `ix_alerts_risk_status`, `ix_alerts_method_type` |
| `investigations` & `investigation_notes` | Case dossiers (`INV-YYYY-XXXX`), investigator assignments, findings, resolution directives, and notes timeline | `case_reference` (Unique), `alert_id` (FK Index) |
| `api_keys` | SHA-256 hashed developer API keys (`fg_live_...`), JSON scopes, expiration, and live request counters | `key_hash` (Unique Index), `user_id` (FK Index) |
| `system_settings` | Live persisted statutory VAT tolerances, high-value thresholds, ML contamination, and MRA EIS terminal settings | `key` (Unique Index) |
| `consultation_requests` | Persisted institutional pilot & consultation requests submitted from the public landing page | `id` (PK) |
| `audit_logs` | Immutable compliance audit trail recording actor, action, entity, timestamp, and telemetry JSON | `action` (Index), `timestamp` (Index) |

---

## 3. Security Controls & Granular RBAC

1. **Cryptographic Credentials**:
   - User passwords use **100,000-iteration PBKDF2-HMAC-SHA256** with per-user 128-bit cryptographic salts and constant-time `hmac.compare_digest` verification.
   - Developer API keys (`fg_live_...`) are hashed via **SHA-256** prior to database storage; raw keys are displayed once upon generation.
2. **Role-Based Access Control (`require_role`, `require_write_access`, `require_api_scope`)**:
   - `Administrator`: Full system control, user provisioning, and live statutory parameter editing (`/api/v1/settings`, `/api/v1/users`).
   - `Analyst` & `Investigator`: Data ingestion, manual invoice creation, detection execution, alert review, and case management.
   - `Auditor`: Strictly **Read-Only Oversight** across ledgers, alerts, cases, reports, and audit logs (`403 Forbidden` on state-mutating operations).
   - **API Key Scopes**: External API keys validate granular scopes (`inspect:invoice`, `batch:validate`, `copilot:query`, `all`).
3. **Middleware Protection**:
   - Every response includes `X-Request-ID`, `X-Process-Time-Ms`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.
   - `SlidingWindowRateLimitMiddleware` protects `/api/v1/auth/*` and `/api/v1/developer/*` with `X-RateLimit-Limit` and `X-RateLimit-Remaining` headers.
   - CSV exports sanitize leading formula characters (`=`, `+`, `-`, `@`) to prevent spreadsheet formula injection (`CWE-1236`).

---

## 4. Local & Production Deployment Instructions

### 4.1 Local Development Startup
```bash
# 1. Start Backend API (Port 8001)
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001

# 2. Start Frontend Dev Server (Port 5173)
cd frontend
npm run dev
```

### 4.2 Containerized Production Deployment (Docker Compose)
```bash
cp .env.example .env
docker compose up -d --build
```

### 4.3 Running the Automated Verification Suite
```bash
cd backend
pytest

cd ../frontend
npm run build
```
