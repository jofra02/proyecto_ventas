from app.module_registry import Module
from .api.v1.router import router
from .domain import models

module = Module(
    name="admin",
    display_name="Admin",
    router=router,
    models=[models.SystemSetting]
)
