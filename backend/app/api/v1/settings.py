import json
from datetime import datetime, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.system_setting import SystemSetting
from app.models.audit_log import AuditLog
from app.models.user import User
from app.api.deps import get_current_user, require_role
from app.core.config import settings as app_settings
from app.detection.rules import rule_engine
from app.detection.isolation_forest import ml_detector

router = APIRouter(prefix="/settings", tags=["System Configuration"])


class SystemSettingsPayload(BaseModel):
    standard_vat_rate: float = Field(0.165, ge=0.0, le=0.50, description="Statutory standard VAT rate (0.165 = 16.5%)")
    vat_tolerance_absolute: float = Field(1.00, ge=0.0, le=10000.0, description="Absolute VAT rounding tolerance in MWK")
    vat_tolerance_relative: float = Field(0.015, ge=0.0, le=0.25, description="Relative VAT tolerance for mixed baskets")
    high_value_threshold_mwk: float = Field(100000.0, ge=1000.0, le=100000000.0, description="High-value invoice threshold requiring settlement reference")
    isolation_forest_contamination: float = Field(0.05, ge=0.005, le=0.45, description="Expected outlier contamination proportion (0.005 to 0.45)")
    mra_eis_terminal_id: str = Field("FG-MW-TERM-001", min_length=3, max_length=100)
    mra_eis_tax_office_code: str = Field("LLW-01", min_length=2, max_length=50)
    mra_eis_simulation_mode: bool = Field(True)
    auto_detect_on_import: bool = Field(True)
    payment_tolerance_pct: float = Field(0.01, ge=0.0, le=0.5, description="Allowed invoice vs payment variance (0.01 = 1%)")
    round_amount_multiple: float = Field(50000.0, ge=1000.0, le=10000000.0, description="Round-amount rule: flag exact multiples of this")
    round_amount_min: float = Field(250000.0, ge=0.0, le=100000000.0, description="Round-amount rule: only for invoices at or above this")
    zscore_threshold: float = Field(3.0, ge=1.0, le=20.0, description="Vendor baseline z-score spike threshold")
    credit_ratio_multiple: float = Field(2.0, ge=1.1, le=50.0, description="Flag payments exceeding this multiple of the invoice")
    large_invoice_multiplier: float = Field(6.0, ge=1.5, le=100.0, description="Flag invoices exceeding this multiple of vendor median")
    disabled_rules: List[str] = Field(default_factory=list, description="Rule IDs to switch off, e.g. ['RULE-ROUND-AMOUNT-011']")


class SystemSettingsResponse(SystemSettingsPayload):
    updated_by: Optional[str] = None
    updated_at: Optional[datetime] = None


def _get_or_create_settings(db: Session) -> SystemSetting:
    cfg = db.query(SystemSetting).filter(SystemSetting.key == "global").first()
    if not cfg:
        cfg = SystemSetting(
            key="global",
            standard_vat_rate=app_settings.STANDARD_VAT_RATE,
            vat_tolerance_absolute=app_settings.VAT_TOLERANCE_ABSOLUTE,
            vat_tolerance_relative=app_settings.VAT_TOLERANCE_RELATIVE,
            high_value_threshold_mwk=100000.0,
            isolation_forest_contamination=app_settings.ISOLATION_FOREST_CONTAMINATION,
            mra_eis_terminal_id=app_settings.MRA_EIS_TERMINAL_ID,
            mra_eis_tax_office_code=app_settings.MRA_EIS_TAX_OFFICE_CODE,
            mra_eis_simulation_mode=app_settings.MRA_EIS_SIMULATION_MODE,
            auto_detect_on_import=True,
            updated_by="System Bootstrap",
        )
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def _apply_runtime_settings(cfg: SystemSetting) -> None:
    app_settings.STANDARD_VAT_RATE = cfg.standard_vat_rate
    app_settings.VAT_TOLERANCE_ABSOLUTE = cfg.vat_tolerance_absolute
    app_settings.VAT_TOLERANCE_RELATIVE = cfg.vat_tolerance_relative
    app_settings.ISOLATION_FOREST_CONTAMINATION = cfg.isolation_forest_contamination
    app_settings.MRA_EIS_TERMINAL_ID = cfg.mra_eis_terminal_id
    app_settings.MRA_EIS_TAX_OFFICE_CODE = cfg.mra_eis_tax_office_code
    app_settings.MRA_EIS_SIMULATION_MODE = cfg.mra_eis_simulation_mode

    rule_engine.vat_rate = cfg.standard_vat_rate
    rule_engine.vat_tolerance_mwk = cfg.vat_tolerance_absolute
    rule_engine.vat_tolerance_rel = cfg.vat_tolerance_relative
    rule_engine.high_value_threshold_mwk = cfg.high_value_threshold_mwk
    ml_detector.contamination = cfg.isolation_forest_contamination
    rule_engine.payment_tolerance_pct = cfg.payment_tolerance_pct if cfg.payment_tolerance_pct is not None else 0.01
    rule_engine.round_amount_multiple = cfg.round_amount_multiple or 50000.0
    rule_engine.round_amount_min = cfg.round_amount_min if cfg.round_amount_min is not None else 250000.0
    rule_engine.zscore_threshold = cfg.zscore_threshold or 3.0
    rule_engine.credit_ratio_multiple = cfg.credit_ratio_multiple or 2.0
    rule_engine.large_invoice_multiplier = cfg.large_invoice_multiplier or 6.0
    rule_engine.disabled_rules = set(_disabled_rules(cfg))


def _disabled_rules(cfg: SystemSetting) -> List[str]:
    try:
        val = json.loads(cfg.disabled_rules_json or "[]")
        return [str(x) for x in val] if isinstance(val, list) else []
    except (ValueError, TypeError):
        return []


def apply_settings_from_db(db: Session) -> None:
    """Called at application startup so persisted thresholds take effect immediately."""
    _apply_runtime_settings(_get_or_create_settings(db))


def _to_response(cfg: SystemSetting) -> "SystemSettingsResponse":
    return SystemSettingsResponse(
        standard_vat_rate=cfg.standard_vat_rate,
        vat_tolerance_absolute=cfg.vat_tolerance_absolute,
        vat_tolerance_relative=cfg.vat_tolerance_relative,
        high_value_threshold_mwk=cfg.high_value_threshold_mwk,
        isolation_forest_contamination=cfg.isolation_forest_contamination,
        mra_eis_terminal_id=cfg.mra_eis_terminal_id,
        mra_eis_tax_office_code=cfg.mra_eis_tax_office_code,
        mra_eis_simulation_mode=cfg.mra_eis_simulation_mode,
        auto_detect_on_import=cfg.auto_detect_on_import,
        payment_tolerance_pct=cfg.payment_tolerance_pct if cfg.payment_tolerance_pct is not None else 0.01,
        round_amount_multiple=cfg.round_amount_multiple or 50000.0,
        round_amount_min=cfg.round_amount_min if cfg.round_amount_min is not None else 250000.0,
        zscore_threshold=cfg.zscore_threshold or 3.0,
        credit_ratio_multiple=cfg.credit_ratio_multiple or 2.0,
        large_invoice_multiplier=cfg.large_invoice_multiplier or 6.0,
        disabled_rules=_disabled_rules(cfg),
        updated_by=cfg.updated_by,
        updated_at=cfg.updated_at,
    )


@router.get("", response_model=SystemSettingsResponse)
def get_system_settings(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Retrieve active runtime fiscal and ML system configuration."""
    cfg = _get_or_create_settings(db)
    _apply_runtime_settings(cfg)
    return _to_response(cfg)


@router.put("", response_model=SystemSettingsResponse)
def update_system_settings(
    payload: SystemSettingsPayload,
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["Administrator"])),
):
    """Update runtime fiscal and machine learning parameters (Administrators only)."""
    cfg = _get_or_create_settings(db)

    cfg.standard_vat_rate = payload.standard_vat_rate
    cfg.vat_tolerance_absolute = payload.vat_tolerance_absolute
    cfg.vat_tolerance_relative = payload.vat_tolerance_relative
    cfg.high_value_threshold_mwk = payload.high_value_threshold_mwk
    cfg.isolation_forest_contamination = payload.isolation_forest_contamination
    cfg.mra_eis_terminal_id = payload.mra_eis_terminal_id.strip()
    cfg.mra_eis_tax_office_code = payload.mra_eis_tax_office_code.strip()
    cfg.mra_eis_simulation_mode = payload.mra_eis_simulation_mode
    cfg.auto_detect_on_import = payload.auto_detect_on_import
    cfg.payment_tolerance_pct = payload.payment_tolerance_pct
    cfg.round_amount_multiple = payload.round_amount_multiple
    cfg.round_amount_min = payload.round_amount_min
    cfg.zscore_threshold = payload.zscore_threshold
    cfg.credit_ratio_multiple = payload.credit_ratio_multiple
    cfg.large_invoice_multiplier = payload.large_invoice_multiplier
    cfg.disabled_rules_json = json.dumps(sorted(set(payload.disabled_rules)))
    cfg.updated_by = admin.full_name or admin.email
    cfg.updated_at = datetime.now(timezone.utc)

    _apply_runtime_settings(cfg)

    audit = AuditLog(
        actor_id=admin.id,
        action="SYSTEM_SETTINGS_UPDATE",
        entity_type="SystemSetting",
        entity_id=cfg.id,
        metadata_json=json.dumps({
            "standard_vat_rate": cfg.standard_vat_rate,
            "vat_tolerance_absolute": cfg.vat_tolerance_absolute,
            "high_value_threshold_mwk": cfg.high_value_threshold_mwk,
            "isolation_forest_contamination": cfg.isolation_forest_contamination,
            "mra_eis_terminal_id": cfg.mra_eis_terminal_id,
            "payment_tolerance_pct": cfg.payment_tolerance_pct,
            "round_amount_multiple": cfg.round_amount_multiple,
            "zscore_threshold": cfg.zscore_threshold,
            "credit_ratio_multiple": cfg.credit_ratio_multiple,
            "disabled_rules": _disabled_rules(cfg),
        }),
    )
    db.add(audit)
    db.commit()
    db.refresh(cfg)

    return _to_response(cfg)


@router.post("/reset", response_model=SystemSettingsResponse)
def reset_system_settings(
    db: Session = Depends(get_db),
    admin: User = Depends(require_role(["Administrator"])),
):
    """Reset all parameters to statutory Malawi Taxation Act defaults."""
    default_payload = SystemSettingsPayload()
    return update_system_settings(default_payload, db=db, admin=admin)
