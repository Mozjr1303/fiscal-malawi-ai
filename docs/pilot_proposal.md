# Malawi FiscalGuard: Institutional Pilot Proposal & Malawi 2063 Alignment

> **LEGAL NOTICE & INSTITUTIONAL DISCLAIMER**:
> Malawi FiscalGuard is an independent technical prototype developed to demonstrate fiscal data analytics, machine learning anomaly detection, and investigation workflow systems. It is not an official Malawi Revenue Authority (MRA) product, nor does it imply an existing government endorsement or live system integration. Demonstration operations utilize synthetic, non-confidential data.

---

## 1. Executive Summary & Strategic Alignment: Malawi 2063

Malawi's Vision 2063 (**MW2063**) outlines an ambitious national roadmap toward an inclusively wealthy, industrialized, and self-reliant nation. A central pillar of this transformation is **Domestic Revenue Mobilisation (DRM)** and **Public Sector Accountability** through modernized digital public infrastructure.

Fiscal leakage through invoice tampering, duplicate input tax claims, missing payment traces, and arithmetic manipulations undermines the state's capacity to fund essential public infrastructure, healthcare, and education.

**Malawi FiscalGuard** directly advances MW2063 strategic enablers:
1. **Enabler 2: Effective Governance Systems & Institutions**: Establishing transparent, auditable digital record systems that resist corruption and enforce rule of law.
2. **Enabler 4: Human Capital Development & Digital Transformation**: Cultivating indigenous technical capability in applied machine learning, fiscal data engineering, and automated auditing.
3. **Pillar 1 & 3: Agricultural Productivity & Industrialisation**: Providing a fair, predictable tax compliance environment where legitimate enterprises thrive while illicit evasion is detected swiftly.

---

## 2. Institutional Problem Statement

Revenue administrations face critical structural challenges in fiscal oversight:
- **Massive Invoicing Volume**: Manual compliance audits cannot scale to scrutinize millions of Electronic Fiscal Device (EFD) and VAT receipts issued annually.
- **Sophisticated Tax Evasion**: Duplicate invoice schemes (double-claiming input VAT), arithmetic tampering, and non-standard tax rates slip through random spot checks.
- **Disconnection Between Billing & Settlement**: High-value fiscal invoices frequently lack verified bank payment settlement linkages, obscuring round-tripping and false credit adjustments.
- **Delayed Intervention**: Without automated telemetry, compliance investigations occur months or years after revenue has already been diverted.

---

## 3. The Proposed Solution: Malawi FiscalGuard

FiscalGuard introduces an automated, two-tier intelligence engine tailored to Malawi's fiscal legislation:
- **Tier 1 (Deterministic Statutory Rules)**: Enforces the Malawi Taxation Act (e.g., standard 16.5% VAT schedules, arithmetic totals, composite uniqueness of business TPIN and invoice numbers, settlement reconciliation).
- **Tier 2 (Unsupervised Machine Learning)**: Leverages scikit-learn Isolation Forest on multi-dimensional fiscal features (taxpayer deviation ratios, logarithmic value spreads, payment settlement variances) to uncover novel evasion tactics without prior training labels.
- **Case Dossier Management**: Translates raw mathematical alerts into structured, explainable investigation dossiers with clear next review steps, reviewer assignment, and immutable audit logs.

---

## 4. Proposed Pilot Scope & Framework

### 4.1 Participating Stakeholders
- **Malawi Revenue Authority (MRA)**: Compliance & Domestic Taxes Divisions.
- **Ministry of Finance & Economic Affairs**: Revenue Policy Division.
- **National Audit Office (NAO)**: Oversight and external verification.

### 4.2 Pilot Duration & Phasing
A 6-month authorized phased pilot is proposed:
- **Phase 1: Environment & Sandbox Setup (Month 1)**: Deployment in an on-premises air-gapped sovereign cloud environment with strict role-based access control.
- **Phase 2: Historical Batch Ingestion (Months 2–3)**: Ingestion of authorized, de-identified historical VAT datasets from high-volume commercial sectors (e.g., wholesale, manufacturing, haulage).
- **Phase 3: Parallel Shadow Operation (Months 4–5)**: Running FiscalGuard anomaly detection in parallel with standard manual audits to measure detection delta.
- **Phase 4: Evaluation & Institutional Roadmap (Month 6)**: Presenting empirical findings, precision/recall metrics, and recommended regulatory amendments to the Ministry of Finance.

---

## 5. Governance, Security & Legal Compliance

1. **Malawi Data Protection Act Compliance**:
   - Zero exposure of real taxpayer identifying information during initial testing.
   - Pseudonymization and SHA-256 tokenization of Taxpayer Identification Numbers (TPINs) where real datasets are authorized.
2. **Strict Cryptographic Security**:
   - Salted PBKDF2-HMAC-SHA256 password hashing.
   - HTTPS TLS 1.3 encryption in transit and AES-256 encryption at rest.
   - Comprehensive, tamper-resistant audit logging (`audit_logs`) tracking every query, login, and case decision.
3. **Responsible AI & Explainability**:
   - No algorithmic decision determination: FiscalGuard flags anomalies and suggests review steps, but human investigators retain sole authority to determine compliance or legal action.

---

## 6. Pilot Success Metrics

| Key Performance Indicator (KPI) | Target Benchmark |
|---|---|
| Ingestion & Checksum Speed | > 10,000 transactions/minute |
| True Positive Detection Rate (Statutory Violations) | > 90% |
| False Positive Rate (Compliant Records Flagged) | < 2.5% |
| Audit File Preparation Time per Case | Reduced from 5 days to < 1 hour |
| Audit Trail Tamper Resistance | 100% immutable log verification |
