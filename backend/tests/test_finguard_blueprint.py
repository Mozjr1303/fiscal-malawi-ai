from datetime import datetime, timedelta, timezone
from app.detection.features import compute_transaction_features
from app.detection.trainer import train_and_evaluate_hybrid_suite


def test_unauthenticated_requests_rejected_with_401(client):
    assert client.get("/api/v1/users").status_code == 401
    assert client.get("/api/v1/finguard/overview").status_code == 401
    assert client.get("/api/v1/transactions").status_code == 401


def test_past_only_feature_engineering_and_insufficient_history():
    now = datetime(2026, 11, 30, 14, 0, tzinfo=timezone.utc)
    # Insufficient history (< 3) must explicitly mark NOT_AVAILABLE
    feats_short, b_short, status_short, _ = compute_transaction_features(
        amount=50000.0,
        timestamp=now,
        channel="mobile",
        recipient_id="REC-1",
        past_records=[{"amount": 40000.0, "timestamp": now - timedelta(days=1), "channel": "mobile", "recipient_id": "REC-1"}],
    )
    assert status_short == "NOT_AVAILABLE"
    assert b_short is None
    assert feats_short["behaviour_available"] is False

    # Sufficient past history (with velocity + future record ignored!)
    past = [
        {"amount": 50000.0, "timestamp": now - timedelta(days=3), "channel": "mobile", "recipient_id": "REC-OLD"},
        {"amount": 55000.0, "timestamp": now - timedelta(minutes=25), "channel": "mobile", "recipient_id": "REC-OLD"},
        {"amount": 48000.0, "timestamp": now - timedelta(minutes=15), "channel": "mobile", "recipient_id": "REC-OLD"},
        {"amount": 52000.0, "timestamp": now - timedelta(minutes=5), "channel": "mobile", "recipient_id": "REC-OLD"},
        {"amount": 999999.0, "timestamp": now + timedelta(minutes=10), "channel": "atm", "recipient_id": "REC-FUTURE"},
    ]
    feats, b_score, status, reasons = compute_transaction_features(
        amount=600000.0,
        timestamp=now,
        channel="web",
        recipient_id="REC-NEW-99",
        past_records=past,
    )
    assert status == "AVAILABLE"
    assert b_score is not None and b_score >= 50.0
    assert feats["transactions_1h"] == 3  # Future record excluded
    assert feats["new_recipient"] == 1
    assert feats["channel_change"] == 1
    assert feats["amount_vs_customer_median"] > 10.0
    assert len(reasons) >= 3


def test_chronological_ml_suite_and_finguard_modules(client, admin_headers):
    # Run chronological 60/20/20 held-out test evaluation
    eval_res = train_and_evaluate_hybrid_suite()
    assert "Chronological 60/20/20" in eval_res["split_strategy"]
    for key in ("logistic_regression", "random_forest", "isolation_forest", "hybrid_combined"):
        m = eval_res[key]
        assert 0.0 <= m["precision"] <= 1.0
        assert 0.0 <= m["recall"] <= 1.0
        assert 0.0 <= m["pr_auc"] <= 1.0
        assert sum(m["confusion_matrix"].values()) == m["test_samples"]

    # Simulate Section 8.1 scenarios dynamically through the 7-step engine
    for sc in ("normal", "unusual_amount", "rapid_burst", "new_recipient", "combined"):
        res = client.post(f"/api/v1/transactions/simulate-live?scenario={sc}", headers=admin_headers)
        assert res.status_code == 201
        body = res.json()
        assert body["scenario"] == sc
        assert 0.0 <= body["combined_risk"] <= 100.0

    # Verify all FinGuard blueprint module APIs return valid real-data payloads
    for path in (
        "/api/v1/finguard/overview",
        "/api/v1/finguard/anomaly-detection",
        "/api/v1/finguard/behaviour-analytics",
        "/api/v1/finguard/risk-analytics",
        "/api/v1/finguard/predictions",
        "/api/v1/finguard/customers",
        "/api/v1/finguard/accounts",
        "/api/v1/finguard/models",
        "/api/v1/finguard/rules",
        "/api/v1/finguard/notifications",
    ):
        r = client.get(path, headers=admin_headers)
        assert r.status_code == 200, f"{path} failed with {r.status_code}: {r.text}"

    # Verify live transaction scoring endpoint
    score_res = client.post(
        "/api/v1/finguard/score-transaction",
        json={"customer_reference": "CUST-2001", "amount": 1500000.0, "channel": "web", "transaction_type": "transfer", "recipient_id": "REC-NEW-1"},
        headers=admin_headers,
    )
    assert score_res.status_code == 200
    assert "combined_risk" in score_res.json()

    # Verify notification acknowledgement + rule toggle with audit reason
    notifs = client.get("/api/v1/finguard/notifications", headers=admin_headers).json()["notifications"]
    if notifs:
        ack = client.post(f"/api/v1/finguard/notifications/{notifs[0]['id']}/acknowledge", headers=admin_headers)
        assert ack.status_code == 200
        assert ack.json()["status"] == "Acknowledged"

    r_upd = client.patch(
        "/api/v1/finguard/rules/RULE-WEEKEND-ORDER-010",
        json={"enabled": False, "reason": "Weekday/weekend calibration test"},
        headers=admin_headers,
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["enabled"] is False
    # Re-enable clean
    client.patch(
        "/api/v1/finguard/rules/RULE-WEEKEND-ORDER-010",
        json={"enabled": True, "reason": "Restore rule after test"},
        headers=admin_headers,
    )
