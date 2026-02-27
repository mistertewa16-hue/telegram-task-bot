from functools import wraps
from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select
from bot.database import AsyncSessionLocal, get_or_create_user
from bot.models import User


def require_user(func):
    """Decorator that ensures user exists in DB and is not banned."""
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        tg_user = update.effective_user
        async with AsyncSessionLocal() as session:
            user = await get_or_create_user(
                session,
                tg_user.id,
                tg_user.full_name,
                tg_user.username,
            )
            if user.is_banned:
                await update.effective_message.reply_text(
                    "🚫 You have been banned from this bot. Contact an admin."
                )
                return
            context.user_data["db_user_id"] = user.id
        return await func(update, context, *args, **kwargs)
    return wrapper


def require_admin(func):
    """Decorator that only allows admins."""
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        from bot.config import ADMIN_IDS
        if update.effective_user.id not in ADMIN_IDS:
            await update.effective_message.reply_text("🚫 Admin only command.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapper
