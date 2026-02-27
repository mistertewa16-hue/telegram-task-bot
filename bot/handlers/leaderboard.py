from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select
from bot.database import AsyncSessionLocal
from bot.models import User
from bot.utils.decorators import require_user
from bot.utils.formatters import format_leaderboard


@require_user
async def leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.is_banned == False)
            .order_by(User.tasks_completed.desc(), User.points.desc())
            .limit(10)
        )
        top_users = result.scalars().all()

    if not top_users:
        await update.message.reply_text("No users yet!")
        return

    text = format_leaderboard(top_users, current_user_id=update.effective_user.id)
    await update.message.reply_text(text, parse_mode="HTML")
