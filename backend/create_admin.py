import asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from core.database import Base, settings
from modules.iam.domain.models import User, UserRole
from modules.iam.application.security import get_password_hash

async def create_admin():
    engine = create_async_engine(settings.DATABASE_URL)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        # Check if users already exist
        from sqlalchemy import select, delete
        
        # Delete existing admin if they exist
        existing = await session.execute(select(User).where(User.username == "admin"))
        existing_admin = existing.scalar_one_or_none()
        
        if existing_admin:
            await session.delete(existing_admin)
            await session.commit()
            print("Existing admin user deleted.")

        admin = User(
            username="admin",
            hashed_password=get_password_hash("admin123"), # Default password
            role=UserRole.ADMIN.value
        )
        session.add(admin)
        await session.commit()
        print("Admin user created/reset: admin / admin123")

if __name__ == "__main__":
    asyncio.run(create_admin())
