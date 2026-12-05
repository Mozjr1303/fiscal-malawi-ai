# Malawi FiscalGuard: Cybersecurity & Integrity Controls

## 1. Authentication & Identity Management
- **Password Storage**: Uses salted PBKDF2-HMAC-SHA256 with 100,000 iterations and 128-bit cryptographically secure random salt (`secrets.token_hex`), conforming to NIST SP 800-63B guidelines.
- **Session Tokens**: Cryptographically signed JSON Web Tokens (PyJWT) using HMAC-SHA256 with expiration periods and subject validation.
- **RBAC Matrix**:
  - `Administrator`: Full system access, user provisioning, system parameters, data ingestion.
  - `Analyst`: Upload batches, run detection models, view transactions, explore alerts.
  - `Investigator`: Open and manage investigation cases, record notes, transition case statuses.
  - `Auditor`: Read-only access to audit logs, transactions, alerts, and model evaluation metrics.

## 2. Input Validation & Data Ingestion Security
- **CSV Formula Injection Mitigation (CWE-1236)**:
  - Exported spreadsheets sanitize cells starting with formula trigger tokens (`=`, `+`, `-`, `@`, `\t`, `\r`) by prepending a single quote (`'`).
- **File Upload Protection**:
  - Validates MIME type and file extension (`.csv`).
  - Limits file payload to 50MB and row count to 50,000 to prevent Denial of Service (DoS) from resource exhaustion.
- **SQL Injection Defense**:
  - Strictly parameterized database queries through SQLAlchemy ORM 2.0. No raw string interpolation.

## 3. Audit Logging & Immutable Evidence
- Mutating operations (`USER_LOGIN_SUCCESS`, `USER_LOGOUT`, `IMPORT_UPLOAD`, `DETECTION_RUN`, `INVESTIGATION_OPEN`, `INVESTIGATION_UPDATE`, `REPORT_EXPORT_CSV`) automatically persist to `audit_logs`.
- Audit logs contain user ID, timestamp, target entity, and telemetry JSON diffs.
- Ordinary application endpoints do not expose update or delete operations on audit records.

## 4. Compliance with Malawi Data Protection Act
- The system operates purely on synthetic, fictional taxpayer entities during demonstration.
- Real taxpayer identities, confidential fiscal records, or unapproved institutional records are strictly prohibited from this demonstration prototype.
