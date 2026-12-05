# Malawi FiscalGuard: REST API Documentation

Base URL: `/api/v1`

## 1. Authentication

### `POST /auth/login`
- **Request**: `{ "email": "admin@fiscalguard.mw", "password": "..." }`
- **Response**: `{ "access_token": "...", "token_type": "bearer", "user": { ... } }`

### `POST /auth/logout`
- **Headers**: `Authorization: Bearer <token>`
- **Response**: `{ "message": "Successfully logged out" }`

### `GET /auth/me`
- **Response**: Current authenticated user profile with active role.

---

## 2. Executive Dashboard

### `GET /dashboard/summary`
- **Response**:
  ```json
  {
    "total_transactions": 1500,
    "total_import_batches": 1,
    "total_anomalies_detected": 174,
    "high_risk_awaiting_review": 48,
    "open_investigations": 12,
    "resolved_investigations": 4,
    "rejected_records_count": 0,
    "anomaly_rate_percentage": 11.6
  }
  ```

### `GET /dashboard/trends`
- Returns time-series telemetry (transaction counts, amounts, daily anomaly counts), risk level distribution, and investigation status breakdowns.

### `GET /dashboard/anomaly-breakdown`
- Returns count and average risk score grouped by statutory anomaly type and detection engine.

---

## 3. Data Imports

### `POST /imports`
- **Content-Type**: `multipart/form-data`
- **Form Parameters**: `file` (CSV), `auto_detect` (boolean, default true)
- **Response**: Import summary with accepted rows, quarantined rows, and recent errors.

### `GET /imports`
- Returns historical import batches with SHA-256 checksums and row statistics.

### `GET /imports/{id}/errors`
- Returns quarantined row errors with line number, invoice reference, and error diagnostics.

---

## 4. Transactions

### `GET /transactions`
- **Query Parameters**: `search`, `business_id`, `import_id`, `validation_status`, `page`, `page_size`.
- **Response**: Paginated transactions with business references and alert counts.

### `GET /transactions/{id}`
- Returns full transaction line item details, taxpayer entity profile, and all triggered anomaly alerts.

---

## 5. Detection Engine & Benchmarks

### `POST /detection/run`
- **Query Parameters**: `import_id` (optional), `force_rerun` (boolean).
- Executes rules and Isolation Forest, creates alerts, and flags transaction records.

### `GET /model/performance`
- Returns benchmark precision, recall, F1, false positive rate, confusion matrix, and category detection rates.

---

## 6. Case Investigations

### `POST /investigations`
- Opens a new investigation case dossier linked to an alert.

### `PATCH /investigations/{id}`
- Updates status (`New`, `Under Review`, `Escalated`, `Resolved`, `Dismissed`), reviewer, findings, and resolution.

### `POST /investigations/{id}/notes`
- Appends an investigation note to the threaded case history.

---

## 7. Reports & Exports

### `GET /reports/summary`
- Risk exposure aggregated by severity level and top flagged taxpayers.

### `GET /reports/alerts?export_format=csv`
- Formula-injection-safe CSV export (`attachment; filename=fiscalguard-alerts-...csv`).
