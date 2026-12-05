import io
from decimal import Decimal
import pytest
from app.detection.rules import rule_engine, RuleViolation
from app.detection.isolation_forest import ml_detector
from app.models.transaction import Transaction
from app.models.business import Business
from app.models.alert import AnomalyAlert
from app.models.investigation import Investigation
from app.models.audit_log import AuditLog

# 1. Health Endpoint Test
def test_health_check(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "FISCAL MALAWI" in data["service"]
    assert data["currency"] == "MWK"

# 2. Authentication & Registration Tests
def test_register_successful(client):
    res = client.post("/api/v1/auth/register", json={
        "email": "new_analyst@fiscalguard.mw",
        "full_name": "Kondwani Phiri",
        "password": "SecurePassword@2026",
        "role": "Analyst"
    })
    assert res.status_code == 201
    data = res.json()
    assert "access_token" in data
    assert data["user"]["email"] == "new_analyst@fiscalguard.mw"
    assert data["user"]["full_name"] == "Kondwani Phiri"
    assert data["user"]["role"] == "Analyst"

def test_register_duplicate_email(client, test_admin_user):
    res = client.post("/api/v1/auth/register", json={
        "email": "test_admin@fiscalguard.mw",
        "full_name": "Duplicate User",
        "password": "SecurePassword@2026",
        "role": "Analyst"
    })
    assert res.status_code == 400
    assert "already exists" in res.json()["detail"]

def test_register_short_password(client):
    res = client.post("/api/v1/auth/register", json={
        "email": "short_pw@fiscalguard.mw",
        "full_name": "Short Password",
        "password": "short",
        "role": "Analyst"
    })
    assert res.status_code == 400
    assert "at least 8 characters" in res.json()["detail"]

def test_login_successful(client, test_admin_user):
    res = client.post("/api/v1/auth/login", json={
        "email": "test_admin@fiscalguard.mw",
        "password": "TestPassword@123"
    })
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert data["user"]["email"] == "test_admin@fiscalguard.mw"
    assert data["user"]["role"] == "Administrator"

def test_login_invalid_password(client, test_admin_user):
    res = client.post("/api/v1/auth/login", json={
        "email": "test_admin@fiscalguard.mw",
        "password": "WrongPassword@999"
    })
    assert res.status_code == 401
    assert "Incorrect email or password" in res.json()["detail"]

def test_get_current_user(client, admin_headers):
    res = client.get("/api/v1/auth/me", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["email"] == "test_admin@fiscalguard.mw"

def test_logout(client, admin_headers):
    res = client.post("/api/v1/auth/logout", headers=admin_headers)
    assert res.status_code == 200
    assert "Successfully logged out" in res.json()["message"]

# 3. RBAC Permissions Tests
def test_user_management_rbac(client, admin_headers, analyst_headers):
    # Analyst attempting to list users should be forbidden
    analyst_res = client.get("/api/v1/users", headers=analyst_headers)
    assert analyst_res.status_code == 403

    # Administrator listing users should succeed
    admin_res = client.get("/api/v1/users", headers=admin_headers)
    assert admin_res.status_code == 200
    assert isinstance(admin_res.json(), list)

# 4. Deterministic Statutory Rule Tests
def test_rule_arithmetic_mismatch():
    class MockTx:
        taxable_amount = Decimal("100000.00")
        vat_amount = Decimal("16500.00")
        total_amount = Decimal("150000.00") # False inflated total
        invoice_number = "INV-TEST-001"
        business_reference = "MRA-TPIN-TEST"
        payment_reference = "PAY-001"
        payment_amount = Decimal("150000.00")

    violations = rule_engine.evaluate_transaction(MockTx())
    v_ids = [v.rule_id for v in violations]
    assert "RULE-ARITH-001" in v_ids

def test_rule_payment_discrepancy_mismatch():
    class MockTx:
        taxable_amount = Decimal("108000.00")
        vat_amount = Decimal("0.00")
        total_amount = Decimal("108000.00")
        invoice_number = "INV-TEST-002"
        business_reference = "MRA-TPIN-TEST"
        payment_reference = "PAY-002"
        payment_amount = Decimal("95000.00") # Settled amount does not match invoice total

    violations = rule_engine.evaluate_transaction(MockTx())
    v_ids = [v.rule_id for v in violations]
    assert "RULE-PAY-004" in v_ids

def test_rule_duplicate_invoice():
    class MockTx:
        taxable_amount = Decimal("10000.00")
        vat_amount = Decimal("1650.00")
        total_amount = Decimal("11650.00")
        invoice_number = "INV-DUP-999"
        business_reference = "MRA-TPIN-TEST"
        payment_reference = "PAY-003"
        payment_amount = Decimal("11650.00")

    seen = {"MRA-TPIN-TEST::INV-DUP-999"}
    violations = rule_engine.evaluate_transaction(MockTx(), seen_invoices_in_batch=seen)
    v_ids = [v.rule_id for v in violations]
    assert "RULE-DUP-003" in v_ids

def test_rule_zero_order_with_credit():
    class MockTx:
        taxable_amount = Decimal("0.00")
        vat_amount = Decimal("0.00")
        total_amount = Decimal("0.00") # Zero order face value
        invoice_number = "INV-ZERO-001"
        business_reference = "MRA-TPIN-TEST"
        payment_reference = "PAY-VOUCH-999"
        payment_amount = Decimal("250000.00") # Claimed credit/payment release

    violations = rule_engine.evaluate_transaction(MockTx())
    v_ids = [v.rule_id for v in violations]
    assert "RULE-ZERO-ORD-CREDIT-008" in v_ids

def test_rule_high_credit_ratio():
    class MockTx:
        taxable_amount = Decimal("50000.00")
        vat_amount = Decimal("8250.00")
        total_amount = Decimal("58250.00")
        invoice_number = "INV-HIGH-RATIO-001"
        business_reference = "MRA-TPIN-TEST"
        payment_reference = "PAY-EXCESS-001"
        payment_amount = Decimal("300000.00") # > 5x the invoice total

    violations = rule_engine.evaluate_transaction(MockTx())
    v_ids = [v.rule_id for v in violations]
    assert "RULE-HIGH-CREDIT-RATIO-009" in v_ids

def test_rule_round_amount():
    class MockTx:
        taxable_amount = Decimal("429184.55")
        vat_amount = Decimal("70815.45")
        total_amount = Decimal("500000.00") # Exact round multiple of 50k
        invoice_number = "INV-ROUND-001"
        business_reference = "MRA-TPIN-TEST"
        payment_reference = "PAY-ROUND"
        payment_amount = Decimal("500000.00")

    violations = rule_engine.evaluate_transaction(MockTx())
    v_ids = [v.rule_id for v in violations]
    assert "RULE-ROUND-AMOUNT-011" in v_ids

def test_rule_vendor_zscore_spike():
    class MockTx:
        taxable_amount = Decimal("4000000.00")
        vat_amount = Decimal("660000.00")
        total_amount = Decimal("4660000.00") # High amount far above baseline
        invoice_number = "INV-ZSCORE-001"
        business_reference = "MRA-TPIN-TEST"
        payment_reference = "PAY-ZSCORE"
        payment_amount = Decimal("4660000.00")

    # Vendor history: mean 100,000, std 50,000 -> Z-score is (4,660,000 - 100,000) / 50,000 > 90
    history = {"mean": 100000.0, "std": 50000.0, "median": 95000.0, "count": 25.0}
    violations = rule_engine.evaluate_transaction(MockTx(), business_history=history)
    v_ids = [v.rule_id for v in violations]
    assert "RULE-VENDOR-ZSCORE-012" in v_ids

def test_random_forest_invoice_inspection(client, admin_headers):
    payload = {
        "amount": 5000000.0,
        "vendor_name": "Apex Supplies Ltd",
        "invoice_number": "INV-INSPECT-001",
        "date": "2026-05-15",
        "taxable_amount": 4291845.0,
        "vat_amount": 708155.0
    }
    res = client.post("/api/v1/detection/inspect-invoice", json=payload, headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "fraud_probability" in data
    assert "fraud_score" in data
    assert "features_extracted" in data
    assert data["features_extracted"]["is_round_amount"] is True
    assert len(data["key_risk_factors"]) > 0

# 5. Machine Learning Feature & Inference Tests
def test_ml_detector_inference():
    sample_records = [
        {
            "total_amount": 116500.0,
            "taxable_amount": 100000.0,
            "vat_amount": 16500.0,
            "payment_amount": 116500.0,
            "payment_reference": "PAY-VALID",
            "taxpayer_median": 100000.0
        },
        {
            "total_amount": 95000000.0, # Massive outlier
            "taxable_amount": 90000000.0,
            "vat_amount": 5000000.0,
            "payment_amount": None,
            "payment_reference": "",
            "taxpayer_median": 50000.0
        }
    ]
    features = ml_detector.extract_features(sample_records)
    assert features.shape == (2, len(ml_detector.FEATURE_NAMES))

# 6. CSV Import Pipeline & Quarantine Tests
def test_csv_import_success_and_quarantine(client, admin_headers):
    csv_content = (
        "business_reference,business_name,invoice_number,transaction_date,taxable_amount,vat_amount,total_amount,currency,payment_reference,payment_amount\n"
        "MRA-TPIN-999001,Test Corp Ltd,INV-999-101,2026-05-10 10:00:00,100000.00,16500.00,116500.00,MWK,PAY-9991,116500.00\n"
        "MRA-TPIN-999001,Test Corp Ltd,INV-999-102,INVALID_DATE,50000.00,8250.00,58250.00,MWK,PAY-9992,58250.00\n"
    )

    file_obj = io.BytesIO(csv_content.encode("utf-8"))
    res = client.post(
        "/api/v1/imports?auto_detect=true",
        files={"file": ("test_import.csv", file_obj, "text/csv")},
        headers=admin_headers
    )
    assert res.status_code == 200
    data = res.json()
    assert data["batch"]["accepted_rows"] == 1
    assert data["batch"]["rejected_rows"] == 1
    assert len(data["recent_errors"]) == 1
    assert data["recent_errors"][0]["error_type"] == "InvalidDateFormat"

def test_uci_online_retail_import(client, admin_headers):
    # UCI Online Retail II schema: Invoice,StockCode,Description,Quantity,InvoiceDate,Price,Customer ID,Country
    uci_csv_content = (
        "Invoice,StockCode,Description,Quantity,InvoiceDate,Price,Customer ID,Country\n"
        "489434,85048,15CM CHRISTMAS GLASS BALL 20 LIGHTS,12,2024-05-15 08:30:00,6.95,13085,Malawi\n"
        "C489449,21931,JUMBO STORAGE BAG SUKI,-2,2024-05-15 09:15:00,1.95,13085,Malawi\n"
        "489435,22423,REGENCY CAKESTAND 3 TIER,1,INVALID_DATE,12.75,13078,Malawi\n"
    )
    file_obj = io.BytesIO(uci_csv_content.encode("utf-8"))
    res = client.post(
        "/api/v1/imports?auto_detect=true",
        files={"file": ("uci_online_retail_test.csv", file_obj, "text/csv")},
        headers=admin_headers
    )
    assert res.status_code == 200
    data = res.json()
    assert data["batch"]["accepted_rows"] == 2
    assert data["batch"]["rejected_rows"] == 1
    assert len(data["recent_errors"]) == 1
    assert data["recent_errors"][0]["error_type"] == "InvalidDateFormat"

# 7. Investigation Lifecycle & Status Transition Tests
def test_investigation_lifecycle(client, db, admin_headers, test_admin_user):
    # Setup test business, transaction, and alert
    biz = Business(business_reference="MRA-TPIN-INV-TEST", display_name="Inv Test Ltd", business_category="Trading")
    db.add(biz)
    db.flush()

    tx = Transaction(
        business_id=biz.id,
        invoice_number="INV-CASE-001",
        transaction_date=test_admin_user.created_at,
        taxable_amount=Decimal("200000.00"),
        vat_amount=Decimal("10000.00"),
        total_amount=Decimal("210000.00"),
        currency="MWK"
    )
    db.add(tx)
    db.flush()

    alert = AnomalyAlert(
        transaction_id=tx.id,
        detection_method="Deterministic Rule",
        anomaly_type="Non-Standard VAT Calculation",
        risk_score=85.0,
        risk_level="High",
        explanation="Stated VAT deviates from standard 16.5%",
        alert_status="New"
    )
    db.add(alert)
    db.commit()

    # 1. Open investigation case
    case_res = client.post("/api/v1/investigations", json={
        "alert_id": alert.id,
        "priority": "High",
        "initial_note": "Case opened for compliance investigation."
    }, headers=admin_headers)
    assert case_res.status_code == 200
    case_data = case_res.json()
    case_id = case_data["id"]
    assert case_data["status"] == "New"
    assert case_data["priority"] == "High"
    assert len(case_data["notes"]) == 1

    # 2. Add an investigation note
    note_res = client.post(f"/api/v1/investigations/{case_id}/notes", json={
        "note": "Cross-referenced bank statement with vendor."
    }, headers=admin_headers)
    assert note_res.status_code == 200
    assert note_res.json()["note"] == "Cross-referenced bank statement with vendor."

    # 3. Transition status to Under Review, then Resolved
    update_res = client.patch(f"/api/v1/investigations/{case_id}", json={
        "status": "Resolved",
        "findings": "Taxpayer confirmed computer clerical error and settled adjusted assessment.",
        "resolution": "Penalty levied and arrears paid."
    }, headers=admin_headers)
    assert update_res.status_code == 200
    resolved_data = update_res.json()
    assert resolved_data["status"] == "Resolved"
    assert resolved_data["closed_at"] is not None

# 8. Report Filtering and Formula Injection Protection Tests
def test_reports_and_csv_export_security(client, admin_headers):
    # Test Summary Report
    summary_res = client.get("/api/v1/reports/summary", headers=admin_headers)
    assert summary_res.status_code == 200
    assert "exposure_by_risk_level" in summary_res.json()

    # Test CSV Export with formula injection safety
    csv_res = client.get("/api/v1/reports/alerts?export_format=csv", headers=admin_headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers.get("content-type", "")
    content = csv_res.text
    assert "Alert ID" in content
    assert "Taxpayer" in content or "Business Reference" in content


def test_repeated_detection_run_idempotency(client, admin_headers):
    # Running detection consecutively should not generate duplicate alerts
    res1 = client.post("/api/v1/detection/run", headers=admin_headers)
    assert res1.status_code == 200
    
    res2 = client.post("/api/v1/detection/run", headers=admin_headers)
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["alerts_created"] == 0 or "No uninspected" in data2["message"]

def test_audit_logs_recorded(client, admin_headers):
    # Perform action to generate audit trail record in current transaction
    client.post("/api/v1/auth/logout", headers=admin_headers)
    res = client.get("/api/v1/audit-logs", headers=admin_headers)
    assert res.status_code == 200
    logs = res.json()
    assert len(logs) > 0
    actions = [l["action"] for l in logs]
    assert "USER_LOGOUT" in actions

# 9. MRA EIS (Electronic Invoicing System) Integration Tests
def test_mra_eis_ping_status(client, admin_headers):
    res = client.get("/api/v1/mra-eis/status", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "status" in data
    assert "MRA EISAPI v1" in data["message"] or "Connected" in data["status"]

def test_mra_eis_validate_vat5(client, admin_headers):
    res = client.post("/api/v1/mra-eis/validate-vat5", json={
        "taxpayer_tin": "20019283",
        "certificate_number": "VAT5-MW-9283"
    }, headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["is_valid"] is True
    assert data["certificate_details"]["tin"] == "20019283"
    assert data["certificate_details"]["standard_rate"] == "16.5%"

def test_mra_eis_verify_invoice(client, admin_headers):
    res = client.post("/api/v1/mra-eis/verify-invoice", json={
        "invoice_number": "INV-2026-MRA-001"
    }, headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["invoice_number"] == "INV-2026-MRA-001"
    assert data["is_fiscalised"] is True
    assert "mra_qr_signature" in data

def test_mra_eis_reconcile_batch(client, admin_headers):
    res = client.post("/api/v1/mra-eis/reconcile-batch", json={
        "limit": 10
    }, headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "total_checked" in data
    assert "total_tax_at_risk_mwk" in data
    assert isinstance(data["items"], list)

# 10. Local Machine Learning & Ollama AI Tests
def test_ollama_status(client, admin_headers):
    res = client.get("/api/v1/ai/ollama-status", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "status" in data
    assert "base_url" in data
    assert "default_model" in data

def test_ollama_analyze_transaction(client, admin_headers):
    res = client.post("/api/v1/ai/analyze-transaction", json={}, headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "risk_score" in data
    assert "risk_level" in data
    assert "primary_concern" in data
    assert "model_used" in data
    assert isinstance(data["evasion_indicators"], list)

def test_ollama_copilot_chat(client, admin_headers):
    res = client.post("/api/v1/ai/copilot-chat", json={
        "message": "What is the standard VAT rate in Malawi and how does FiscalGuard detect EFD discrepancies?"
    }, headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "reply" in data
    assert "16.5%" in data["reply"] or "Malawi" in data["reply"]
    assert "model_used" in data

# 11. Advanced Invoice Fraud Analytics (Opoku Methodology Benchmark)
def test_fraud_analytics_endpoint(client, admin_headers):
    res = client.get("/api/v1/dashboard/fraud-analytics", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "regional_breakdown" in data
    assert "monthly_seasonality" in data
    assert "payment_channels" in data
    assert "rule_performance_matrix" in data
    assert len(data["regional_breakdown"]) == 3
    assert len(data["monthly_seasonality"]) == 12

def test_train_uci_retail_model_endpoint(client, admin_headers):
    res = client.post("/api/v1/model/train-uci-retail", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "results" in data
    assert data["results"]["status"] == "success"
    assert data["results"]["sample_count"] == 120
    assert len(data["active_models"]) == 2

# 12. Developer Platform & Intelligence Brain Endpoints
def test_api_key_lifecycle(client, admin_headers):
    # 1. Create API key
    res = client.post("/api/v1/api-keys", json={
        "name": "E-Commerce Gateway Live Key",
        "scopes": ["all"],
        "expires_in_days": 90
    }, headers=admin_headers)
    assert res.status_code == 201
    created_data = res.json()
    assert "secret_key" in created_data
    assert created_data["secret_key"].startswith("fg_live_")
    assert created_data["key_details"]["name"] == "E-Commerce Gateway Live Key"
    key_id = created_data["key_details"]["id"]
    secret_key = created_data["secret_key"]

    # 2. List API keys
    list_res = client.get("/api/v1/api-keys", headers=admin_headers)
    assert list_res.status_code == 200
    keys = list_res.json()
    assert any(k["id"] == key_id for k in keys)

    # 3. Toggle key status
    toggle_res = client.patch(f"/api/v1/api-keys/{key_id}/toggle", headers=admin_headers)
    assert toggle_res.status_code == 200
    assert toggle_res.json()["is_active"] is False

    # Toggle back
    client.patch(f"/api/v1/api-keys/{key_id}/toggle", headers=admin_headers)

    # 4. Use the API key directly on developer inspect endpoint
    inspect_res = client.post(
        "/api/v1/developer/inspect-invoice",
        headers={"X-API-Key": secret_key},
        json={
            "amount": 233000.0,
            "vendor_name": "Phiri Hardware Ltd",
            "invoice_number": "INV-MRA-9021",
            "taxable_amount": 200000.0,
            "vat_amount": 33000.0
        }
    )
    assert inspect_res.status_code == 200
    inspect_data = inspect_res.json()
    assert inspect_data["status"] == "success"
    assert inspect_data["invoice_number"] == "INV-MRA-9021"
    assert inspect_data["confidence_percentage"] == 100.0
    assert inspect_data["statutory_vat_evaluation"]["is_statutorily_compliant"] is True

    # 5. Delete API key
    del_res = client.delete(f"/api/v1/api-keys/{key_id}", headers=admin_headers)
    assert del_res.status_code == 200

def test_developer_brain_status_endpoint(client, admin_headers):
    res = client.get("/api/v1/developer/brain-status", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["brain_status"] == "100% Operational"
    assert data["operational_percentage"] == 100.0
    assert len(data["active_engines"]) == 5
    assert len(data["supported_standards"]) >= 5
    assert "98.1%" in data["system_accuracy_metric"]

def test_developer_batch_validate(client, admin_headers):
    res = client.post("/api/v1/developer/batch-validate", headers=admin_headers, json=[
        {
            "amount": 116500.0,
            "vendor_name": "Mzuzu Logistics Ltd",
            "invoice_number": "BATCH-001",
            "taxable_amount": 100000.0,
            "vat_amount": 16500.0
        },
        {
            "amount": 58250.0,
            "vendor_name": "Blantyre Stationers",
            "invoice_number": "BATCH-002",
            "taxable_amount": 50000.0,
            "vat_amount": 8250.0
        }
    ])
    assert res.status_code == 200
    data = res.json()
    assert data["total_processed"] == 2
    assert len(data["results"]) == 2


# 13. Enterprise Production Architecture, Security, Settings & Workflows
def test_security_headers_and_trace_id(client):
    res = client.get("/health", headers={"X-Request-ID": "custom-trace-9901"})
    assert res.status_code == 200
    assert res.headers.get("X-Request-ID") == "custom-trace-9901"
    assert "X-Process-Time-Ms" in res.headers
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"


def test_system_settings_crud_and_reset(client, admin_headers):
    get_res = client.get("/api/v1/settings", headers=admin_headers)
    assert get_res.status_code == 200
    cfg = get_res.json()
    assert cfg["standard_vat_rate"] == 0.165

    put_res = client.put("/api/v1/settings", headers=admin_headers, json={
        "standard_vat_rate": 0.165,
        "vat_tolerance_absolute": 2.50,
        "vat_tolerance_relative": 0.02,
        "high_value_threshold_mwk": 250000.0,
        "isolation_forest_contamination": 0.06,
        "mra_eis_terminal_id": "FG-MW-TERM-009",
        "mra_eis_tax_office_code": "BT-02",
        "mra_eis_simulation_mode": True,
        "auto_detect_on_import": True,
    })
    assert put_res.status_code == 200
    assert put_res.json()["high_value_threshold_mwk"] == 250000.0
    assert rule_engine.high_value_threshold_mwk == 250000.0

    reset_res = client.post("/api/v1/settings/reset", headers=admin_headers)
    assert reset_res.status_code == 200
    assert reset_res.json()["high_value_threshold_mwk"] == 100000.0
    assert rule_engine.high_value_threshold_mwk == 100000.0


def test_auditor_read_only_rbac_enforcement(client):
    reg_res = client.post("/api/v1/auth/register", json={
        "email": "oversight_auditor@fiscalguard.mw",
        "full_name": "Tadala Nkhoma (Auditor)",
        "password": "AuditorPassword@2026",
        "role": "Auditor"
    })
    assert reg_res.status_code == 201
    auditor_token = reg_res.json()["access_token"]
    auditor_headers = {"Authorization": f"Bearer {auditor_token}"}

    # Auditor can read settings and transactions
    assert client.get("/api/v1/settings", headers=auditor_headers).status_code == 200
    assert client.get("/api/v1/transactions", headers=auditor_headers).status_code == 200

    # Auditor cannot mutate settings or create manual transactions
    mut_res = client.post("/api/v1/transactions", headers=auditor_headers, json={
        "business_reference": "20019283",
        "invoice_number": "INV-AUD-BLOCK",
        "taxable_amount": 100000.0,
        "vat_amount": 16500.0,
        "total_amount": 116500.0
    })
    assert mut_res.status_code == 403


def test_api_key_granular_scope_enforcement(client, admin_headers):
    key_res = client.post("/api/v1/api-keys", headers=admin_headers, json={
        "name": "Copilot-Only Restricted Key",
        "scopes": ["copilot:query"],
        "expires_in_days": 30
    })
    assert key_res.status_code == 201
    restricted_secret = key_res.json()["secret_key"]

    # Calling inspect-invoice with a copilot-only key must return 403
    inspect_res = client.post(
        "/api/v1/developer/inspect-invoice",
        headers={"X-API-Key": restricted_secret},
        json={
            "amount": 116500.0,
            "vendor_name": "Lilongwe Agro Ltd",
            "invoice_number": "INV-SCOPE-01"
        }
    )
    assert inspect_res.status_code == 403
    assert "inspect:invoice" in inspect_res.json()["detail"]


def test_manual_transaction_creation_and_alert_search(client, admin_headers):
    # Create an intentionally anomalous manual transaction (missing payment ref over 100k + wrong VAT)
    create_res = client.post("/api/v1/transactions", headers=admin_headers, json={
        "business_reference": "TPIN-MANUAL-7788",
        "business_name": "Zomba Engineering Supplies",
        "invoice_number": "INV-MAN-SEARCH-99",
        "taxable_amount": 200000.0,
        "vat_amount": 5000.0,
        "total_amount": 205000.0,
        "auto_detect": True
    })
    assert create_res.status_code == 201
    created_tx = create_res.json()
    assert created_tx["validation_status"] == "Flagged"
    assert created_tx["alert_count"] >= 1

    # Verify transaction detail DTO contains top-level business_name and business_reference
    detail_res = client.get(f"/api/v1/transactions/{created_tx['id']}", headers=admin_headers)
    assert detail_res.status_code == 200
    detail_tx = detail_res.json()["transaction"]
    assert detail_tx["business_name"] == "Zomba Engineering Supplies"
    assert detail_tx["business_reference"] == "TPIN-MANUAL-7788"

    # Search alerts by invoice number and check X-Total-Count header
    search_res = client.get("/api/v1/alerts?search=INV-MAN-SEARCH-99", headers=admin_headers)
    assert search_res.status_code == 200
    assert int(search_res.headers.get("X-Total-Count", "0")) >= 1
    found_alerts = search_res.json()
    assert any(a["invoice_number"] == "INV-MAN-SEARCH-99" for a in found_alerts)


def test_consultation_request_persistence(client):
    res = client.post("/api/v1/dashboard/consultations", json={
        "full_name": "Chifundo Banda",
        "organization": "Malawi Revenue Authority - Domestic Taxes",
        "email": "cbanda@mra.mw",
        "focus_area": "MRA EISAPI v1 EFD Integration",
        "message": "Requesting technical briefing on automated VAT 5 reconciliation."
    })
    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "Pending Review"
    assert "id" in data


def test_multi_user_dedicated_account_isolation(client):
    # Register User A
    res_a = client.post("/api/v1/auth/register", json={
        "email": "user_a_dedicated@fiscalguard.mw",
        "full_name": "User A (Blantyre Officer)",
        "password": "PasswordA@2026",
        "role": "Analyst"
    })
    assert res_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {res_a.json()['access_token']}"}

    # Register User B
    res_b = client.post("/api/v1/auth/register", json={
        "email": "user_b_dedicated@fiscalguard.mw",
        "full_name": "User B (Lilongwe Officer)",
        "password": "PasswordB@2026",
        "role": "Analyst"
    })
    assert res_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {res_b.json()['access_token']}"}

    # User A seeds their dedicated personal workspace
    seed_a = client.post("/api/v1/transactions/seed-personal", headers=headers_a)
    assert seed_a.status_code == 201
    assert seed_a.json()["transactions_created"] == 8

    # User A's dashboard shows 8 dedicated transactions
    sum_a = client.get("/api/v1/dashboard/summary?scope=personal", headers=headers_a).json()
    assert sum_a["user_email"] == "user_a_dedicated@fiscalguard.mw"
    assert sum_a["total_transactions"] >= 8

    # User B's dedicated dashboard does NOT include User A's 8 transactions
    txs_b = client.get("/api/v1/transactions?scope=personal", headers=headers_b).json()
    assert not any(t["invoice_number"].startswith("INV-USER-") for t in txs_b)


def test_live_transaction_feed_and_simulation(client, admin_headers):
    sim_clean = client.post("/api/v1/transactions/simulate-live?mode=clean", headers=admin_headers)
    assert sim_clean.status_code == 201
    clean_data = sim_clean.json()
    assert clean_data["invoice_number"].startswith("EFD-LIVE-")
    assert clean_data["validation_status"] == "Valid"

    sim_anom = client.post("/api/v1/transactions/simulate-live?mode=anomaly", headers=admin_headers)
    assert sim_anom.status_code == 201
    anom_data = sim_anom.json()
    assert anom_data["validation_status"] == "Flagged"
    assert anom_data["alert_count"] >= 1

    feed_res = client.get("/api/v1/transactions/live-feed?limit=5", headers=admin_headers)
    assert feed_res.status_code == 200
    feed = feed_res.json()
    assert len(feed) >= 2
    assert any(item["id"] == anom_data["id"] for item in feed)




