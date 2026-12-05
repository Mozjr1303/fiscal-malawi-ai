from fastapi import APIRouter
from app.api.v1 import (
    auth, dashboard, imports, transactions, detection,
    alerts, investigations, reports, users, audit, mra_eis, ai,
    api_keys, developer, settings, ingest, reconciliation, finguard
)

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(imports.router)
api_router.include_router(transactions.router)
api_router.include_router(detection.router)
api_router.include_router(alerts.router)
api_router.include_router(investigations.router)
api_router.include_router(reports.router)
api_router.include_router(users.router)
api_router.include_router(audit.router)
api_router.include_router(mra_eis.router)
api_router.include_router(ai.router)
api_router.include_router(api_keys.router)
api_router.include_router(developer.router)
api_router.include_router(settings.router)
api_router.include_router(ingest.router)
api_router.include_router(reconciliation.router)
api_router.include_router(finguard.router)

