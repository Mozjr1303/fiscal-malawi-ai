# Malawi Revenue Authority (MRA) EISAPI v1 Integration Architecture

## 1. Specification Overview
- **Service Name**: Malawi Revenue Authority Electronic Invoicing System API (EISAPI v1)
- **Specification Standard**: OpenAPI Specification 3.0 (OAS3)
- **Official Host**: `https://eis-api.mra.mw`
- **Swagger JSON Specification**: `https://eis-api.mra.mw/swagger/v1/swagger.json`
- **Core Standard VAT Rate**: 16.5% according to the Malawi Taxation Act (VAT Schedule)

---

## 2. Implemented Endpoint Taxonomy & Service Mapping

| EIS Module | MRA EIS Endpoint | HTTP Method | Malawi FiscalGuard Module | Functional Purpose |
|---|---|---|---|---|
| **Utilities** | `/api/v1/utilities/ping` | `POST` | `MraEisClient.ping()` | Verifies live connectivity, latency, and heartbeat with Lilongwe MRA gateway node. |
| **Utilities** | `/api/v1/utilities/validate-vat5-certificate` | `POST` | `MraEisClient.validate_vat5_certificate()` | Authenticates taxpayer VAT 5 registration certificates and active filing status. |
| **Utilities** | `/api/v1/utilities/product-status` | `POST` | `MraEisClient.check_product_unspsc_status()` | Validates whether internal inventory barcodes/SKUs map to MRA's UNSPSC commodity classification. |
| **Sales** | `/api/v1/sales/get-invoice-by-number` | `POST` | `MraEisClient.get_invoice_by_number()` | Fetches official electronic fiscal device (EFD) invoice records, QR signatures, and tax breakdowns. |
| **Sales** | `/api/v1/sales/submit-sales-transaction` | `POST` | `MraEisClient.submit_sales_transaction()` | Dispatches fiscalized sales records to MRA EIS with statutory 16.5% VAT and levy itemization. |
| **Sales** | `/api/v1/sales/process-credit-debit-note` | `POST` | `MraEisClient.process_credit_debit_note()` | Generates credit/debit notes for returned or amended supplies with adjusted VAT. |
| **Onboarding** | `/api/v1/onboarding/activate-terminal` | `POST` | `MraEisClient.activate_terminal()` | Cryptographically registers and activates terminal tokens (`FG-MW-TERM-001`) with MRA. |
| **Stock** | `/api/v1/stock/warehouse-inventory` | `GET` | `MraEisClient.get_warehouse_inventory()` | Reconciles raw material and finished goods physical inventory against recorded tax deductions. |

---

## 3. Discrepancy & Anomaly Detection Pipeline

Malawi FiscalGuard runs continuous reconciliation against MRA EIS registers:
1. **VAT 5 Registration Check**: Checks if the vendor's Taxpayer Identification Number (TIN) holds an active VAT 5 certificate. Flags non-registered suppliers claiming VAT deductions.
2. **Standard 16.5% Rate Consistency**: Validates that commercial transactions apply standard Malawi VAT (\(\text{VAT} = \text{Taxable} \times 0.165\)) within statutory tolerance (\(\pm \text{MWK } 1.00\)).
3. **Electronic Signature Integrity**: Validates MRA EIS QR verification strings and cryptographic hash signatures.
4. **Missing EFD Fiscal Records**: Detects internal expense vouchers where no corresponding fiscal invoice exists on MRA EIS registers.

---

## 4. Prototype & Production Readiness

- **Simulation & Gateway Fallback**: Out-of-the-box local testing operates via validated synthetic responses compliant with the OAS3 DTO schema.
- **Production Pilot Cutover**: Switching `MRA_EIS_SIMULATION_MODE=false` routes traffic directly through mutual TLS to `https://eis-api.mra.mw` using authorized MRA-issued taxpayer private keys and terminal tokens.
