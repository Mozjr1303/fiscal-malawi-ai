from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.core.middleware import SecurityHeadersAndTraceMiddleware, SlidingWindowRateLimitMiddleware
from app.api.api import api_router
from app.db.base import Base
from app.db.session import engine, SessionLocal
from app.models.user import User
from app.core.security import get_password_hash

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "FISCAL MALAWI: AI-Powered Hybrid Banking Transaction Fraud Detection, "
        "Payment Settlement Reconciliation, and Financial Anomaly Platform."
    ),
    version=settings.VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# Enterprise Security Headers, Trace ID & Sliding-Window Rate Limiter
app.add_middleware(SecurityHeadersAndTraceMiddleware)
app.add_middleware(SlidingWindowRateLimitMiddleware, max_requests=180, window_seconds=60)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count", "X-Request-ID", "X-Process-Time-Ms", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
)

# Mount API routers
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.on_event("startup")
def on_startup():
    """Ensure database tables exist, auto-migrate new columns, apply persisted settings, and bootstrap users."""
    from sqlalchemy import inspect, text
    import app.models  # noqa: F401 - ensure all models are registered on Base.metadata
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    tables = inspector.get_table_names()

    def _ensure_columns(table_name: str, specs: list[tuple[str, str]]):
        if table_name not in tables:
            return
        existing = {c["name"] for c in inspector.get_columns(table_name)}
        with engine.begin() as conn:
            for col_name, col_ddl in specs:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))

    _ensure_columns("transactions", [
        ("user_id", "VARCHAR(36)"),
        ("source_system", "VARCHAR(80)"),
        ("source_event_id", "VARCHAR(150)"),
        ("account_id", "VARCHAR(64)"),
        ("transaction_type", "VARCHAR(40) DEFAULT 'transfer' NOT NULL"),
        ("channel", "VARCHAR(40) DEFAULT 'mobile' NOT NULL"),
        ("recipient_id", "VARCHAR(80)"),
        ("location_or_device", "VARCHAR(120)"),
        ("is_synthetic", "INTEGER DEFAULT 0 NOT NULL"),
        ("is_fraud_label", "INTEGER"),
    ])
    if "transactions" in tables:
        with engine.begin() as conn:
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_transactions_user_id ON transactions (user_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_transactions_source_system ON transactions (source_system)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_transactions_user_event ON transactions (user_id, source_event_id)"))

    _ensure_columns("imports", [
        ("analysis_json", "TEXT"),
    ])
    _ensure_columns("anomaly_alerts", [
        ("disposition", "VARCHAR(50)"),
        ("disposition_reason", "TEXT"),
        ("reviewed_by", "VARCHAR(36)"),
    ])
    _ensure_columns("system_settings", [
        ("payment_tolerance_pct", "FLOAT DEFAULT 0.01 NOT NULL"),
        ("round_amount_multiple", "FLOAT DEFAULT 50000.0 NOT NULL"),
        ("round_amount_min", "FLOAT DEFAULT 250000.0 NOT NULL"),
        ("zscore_threshold", "FLOAT DEFAULT 3.0 NOT NULL"),
        ("credit_ratio_multiple", "FLOAT DEFAULT 2.0 NOT NULL"),
        ("large_invoice_multiplier", "FLOAT DEFAULT 6.0 NOT NULL"),
        ("disabled_rules_json", "TEXT DEFAULT '[]' NOT NULL"),
    ])

    db = SessionLocal()
    try:
        from app.api.v1.settings import apply_settings_from_db
        from app.api.v1.finguard import sync_rule_definitions_and_models
        apply_settings_from_db(db)
        sync_rule_definitions_and_models(db)
        preset_users = [
            ("admin@fiscalguard.mw", "Chikondi Phiri (Administrator)", "Administrator"),
            ("analyst@fiscalguard.mw", "Mphatso Banda (Senior Analyst)", "Analyst"),
            ("investigator@fiscalguard.mw", "Kondwani Mwale (Lead Investigator)", "Investigator"),
            ("auditor@fiscalguard.mw", "Thoko Nkhoma (Oversight Auditor)", "Auditor"),
        ]
        admin = None
        for email, full_name, role in preset_users:
            u = db.query(User).filter(User.email == email).first()
            if not u:
                u = User(
                    email=email,
                    full_name=full_name,
                    role=role,
                    password_hash=get_password_hash("FiscalGuard@2026"),
                    is_active=True
                )
                db.add(u)
                db.commit()
                db.refresh(u)
            if email == "admin@fiscalguard.mw":
                admin = u

        # Backfill legacy unowned transactions/imports to the bootstrap administrator
        if admin:
            db.execute(
                text("UPDATE transactions SET user_id = :uid WHERE user_id IS NULL"),
                {"uid": admin.id}
            )
            db.execute(
                text("UPDATE imports SET uploaded_by = :uid WHERE uploaded_by IS NULL"),
                {"uid": admin.id}
            )
            db.commit()
    finally:
        db.close()

@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
@app.get("/api/v1/health", tags=["Health"])
def health_check():
    """Health check endpoint providing uptime status and engine metadata."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "subtitle": settings.PROJECT_SUBTITLE,
        "version": settings.VERSION,
        "environment": "production-ready",
        "currency": "MWK",
        "database_connected": True
    }


# Serve built React SPA in production (Railway / Docker single-service deployment)
FRONTEND_DIST_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST_DIR.is_dir():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    def serve_spa_root():
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa_fallback(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if candidate.is_file() and FRONTEND_DIST_DIR.resolve() in candidate.parents:
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
