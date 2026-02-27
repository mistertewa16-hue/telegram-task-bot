from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select
from bot.models import Base, User, Task, Transaction
from bot.config import DATABASE_URL
import logging

logger = logging.getLogger(__name__)

# Convert standard postgres URL to async version
def get_async_url(url: str) -> str:
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):  # Render uses this format
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url

engine = create_async_engine(
    get_async_url(DATABASE_URL),
    echo=False,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def init_db():
    """Create all tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("✅ Database tables created.")


async def get_session() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session


async def get_or_create_user(session: AsyncSession, telegram_id: int, full_name: str, username: str = None) -> User:
    """Get existing user or create a new one with starter points."""
    result = await session.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()

    if not user:
        user = User(
            telegram_id=telegram_id,
            full_name=full_name,
            username=username,
        )
        session.add(user)

        # Log starter points transaction
        tx = Transaction(
            user=user,
            amount=50,
            reason="🎉 Welcome bonus"
        )
        session.add(tx)
        await session.commit()
        await session.refresh(user)
        logger.info(f"New user created: {full_name} ({telegram_id})")
    else:
        # Update name/username if changed
        user.full_name = full_name
        if username:
            user.username = username
        await session.commit()

    return user


async def add_points(session: AsyncSession, user: User, amount: int, reason: str, task_id: int = None):
    """Add (or subtract) points and log the transaction."""
    user.points += amount
    tx = Transaction(
        user_id=user.id,
        amount=amount,
        reason=reason,
        task_id=task_id
    )
    session.add(tx)
    await session.commit()
