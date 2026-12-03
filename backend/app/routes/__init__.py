from app.routes.leaves import router as leaves_router
from app.routes.org_pods import router as org_pods_router
from app.routes.org_rules import router as org_rules_router
from app.routes.organization import router as organization_router
from app.routes.roster import router as roster_router
from app.routes.roster_export import router as roster_export_router

all_routers = [
    org_pods_router,
    organization_router,
    org_rules_router,
    leaves_router,
    roster_export_router,
    roster_router,
]

__all__ = ["all_routers"]
