from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from core.database import get_db
from core.validators import validate_cuit, TaxIdValidationError
from modules.admin.application.service import SettingsService
from modules.iam.api.v1.router import RoleChecker
from modules.iam.domain.models import UserRole
from pydantic import BaseModel

router = APIRouter(prefix="/admin", tags=["Admin"])

class SettingUpdate(BaseModel):
    value: str
    description: str | None = None

class BatchSettingsUpdate(BaseModel):
    settings: dict[str, str]


def _validate_setting(key: str, value: str) -> str:
    """Apply per-key validation. Returns normalized value (e.g. CUIT digits-only)."""
    if key == "store_cuit" and value:
        try:
            return validate_cuit(value)
        except TaxIdValidationError as e:
            raise HTTPException(status_code=422, detail=f"store_cuit: {e}")
    return value


@router.get("/settings/{key}", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def get_setting(key: str, db: AsyncSession = Depends(get_db)):
    service = SettingsService(db)
    val = await service.get_setting(key)
    return {"key": key, "value": val}

@router.post("/settings/{key}", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def update_setting(key: str, data: SettingUpdate, db: AsyncSession = Depends(get_db)):
    normalized = _validate_setting(key, data.value)
    service = SettingsService(db)
    setting = await service.set_setting(key, normalized, data.description)
    return setting

@router.post("/settings/batch/update", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def update_settings_batch(data: BatchSettingsUpdate, db: AsyncSession = Depends(get_db)):
    service = SettingsService(db)
    results = []
    for key, value in data.settings.items():
        normalized = _validate_setting(key, value)
        setting = await service.set_setting(key, normalized)
        results.append(setting)
    return {"status": "success", "updated": len(results)}

from app.module_registry import registry

@router.get("/modules", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def list_modules():
    return [{"name": m.name, "display_name": m.display_name} for m in registry.modules]
