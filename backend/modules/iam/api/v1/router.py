from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from jose import jwt, JWTError
from pydantic import BaseModel

from core.database import get_db, settings
from modules.iam.domain.models import User, UserRole
from modules.iam.application.security import create_access_token, verify_password, get_password_hash

router = APIRouter(prefix="/auth", tags=["Authentication"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login")

class Token(BaseModel):
    access_token: str
    token_type: str

class UserCreate(BaseModel):
    username: str
    password: str
    role: UserRole = UserRole.EMPLOYEE
    permissions: list[str] = []

class UserRead(BaseModel):
    id: int
    username: str
    role: str
    custom_permissions: str | None
    is_active: bool | None = True

@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == form_data.username))
    user = result.scalar_one_or_none()
    
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return {
        "access_token": create_access_token(user.username),
        "token_type": "bearer",
    }

async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
        
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if user is None:
        raise credentials_exception
    return user

@router.get("/me", response_model=UserRead)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user

class RoleChecker:
    def __init__(self, allowed_roles: list[UserRole]):
        self.allowed_roles = allowed_roles

    def __call__(self, user: User = Depends(get_current_user)):
        if user.role not in [role.value for role in self.allowed_roles]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Operation not permitted"
            )
        return user

@router.post("/users", response_model=UserRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def create_user(data: UserCreate, db: AsyncSession = Depends(get_db)):
    # Check if exists
    existing = await db.execute(select(User).where(User.username == data.username))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Username already exists")
    
    user = User(
        username=data.username,
        hashed_password=get_password_hash(data.password),
        role=data.role.value,
        custom_permissions=",".join(data.permissions) if data.permissions else ""
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

@router.get("/users", response_model=list[UserRead], dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def list_users(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    stmt = select(User).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()

class UserUpdate(BaseModel):
    username: str | None = None
    password: str | None = None
    role: UserRole | None = None
    permissions: list[str] | None = None
    is_active: bool | None = None

@router.put("/users/{user_id}", response_model=UserRead, dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def update_user(user_id: int, data: UserUpdate, db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if data.username is not None:
        # Check uniqueness
        existing = await db.execute(select(User).where(User.username == data.username, User.id != user_id))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Username already exists")
        user.username = data.username
    if data.password is not None:
        user.hashed_password = get_password_hash(data.password)
    if data.role is not None:
        user.role = data.role.value
    if data.permissions is not None:
        user.custom_permissions = ",".join(data.permissions)
    if data.is_active is not None:
        user.is_active = data.is_active
    await db.commit()
    await db.refresh(user)
    return user

@router.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
):
    """Hard delete a user. Audit logs preserve actor_id as orphan integer (no FK)."""
    if user_id == current_user.id:
        raise HTTPException(status_code=403, detail="Cannot delete your own account")

    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Block if this would leave 0 active admins
    if user.role == UserRole.ADMIN.value and (user.is_active is None or user.is_active is True):
        from sqlalchemy import func as sql_func
        active_admin_count = (await db.execute(
            select(sql_func.count(User.id)).where(
                User.role == UserRole.ADMIN.value,
                User.is_active.is_(True),
                User.id != user_id,
            )
        )).scalar() or 0
        if active_admin_count == 0:
            raise HTTPException(status_code=409, detail="Cannot delete the last active admin")

    await db.delete(user)
    await db.commit()
    return {"status": "deleted", "user_id": user_id}


@router.post("/users/{user_id}/deactivate", dependencies=[Depends(RoleChecker([UserRole.ADMIN]))])
async def deactivate_user(user_id: int, db: AsyncSession = Depends(get_db)):
    """Soft-delete: set is_active=False. User remains in DB and audit history."""
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    await db.commit()
    return {"status": "deactivated", "user_id": user_id}
