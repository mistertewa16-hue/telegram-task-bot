from telegram import Update
from telegram.ext import ContextTypes
from sqlalchemy import select, func
from bot.database import AsyncSessionLocal
from bot.models import User, Task, TaskStatus, Dispute, DisputeStatus
from bot.utils.decorators import require_admin
import logging

logger = logging.getLogger(__name__)


@require_admin
async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with AsyncSessionLocal() as session:
        user_count = (await session.execute(select(func.count(User.id)))).scalar()
        task_count = (await session.execute(select(func.count(Task.id)))).scalar()
        open_count = (await session.execute(
            select(func.count(Task.id)).where(Task.status == TaskStatus.OPEN)
        )).scalar()
        approved_count = (await session.execute(
            select(func.count(Task.id)).where(Task.status == TaskStatus.APPROVED)
        )).scalar()
        dispute_count = (await session.execute(
            select(func.count(Dispute.id)).where(Dispute.status == DisputeStatus.OPEN)
        )).scalar()

    await update.message.reply_text(
        f"📊 <b>Bot Statistics</b>\n\n"
        f"👥 Users: {user_count}\n"
        f"📋 Total Tasks: {task_count}\n"
        f"🟢 Open Tasks: {open_count}\n"
        f"✅ Completed: {approved_count}\n"
        f"🚨 Open Disputes: {dispute_count}",
        parse_mode="HTML",
    )


@require_admin
async def ban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Usage: /ban <telegram_user_id>"""
    if not context.args:
        await update.message.reply_text("Usage: /ban <user_telegram_id>")
        return

    try:
        target_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Invalid user ID.")
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.telegram_id == target_id))
        user = result.scalar_one_or_none()
        if not user:
            await update.message.reply_text("User not found.")
            return
        user.is_banned = True
        await session.commit()

    await update.message.reply_text(f"🚫 User {target_id} ({user.full_name}) has been banned.")


@require_admin
async def unban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /unban <user_telegram_id>")
        return

    try:
        target_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Invalid user ID.")
        return

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.telegram_id == target_id))
        user = result.scalar_one_or_none()
        if not user:
            await update.message.reply_text("User not found.")
            return
        user.is_banned = False
        await session.commit()

    await update.message.reply_text(f"✅ User {target_id} ({user.full_name}) unbanned.")


@require_admin
async def add_points_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Usage: /addpoints <user_id> <amount>"""
    if len(context.args) < 2:
        await update.message.reply_text("Usage: /addpoints <telegram_user_id> <amount>")
        return

    try:
        target_id = int(context.args[0])
        amount = int(context.args[1])
    except ValueError:
        await update.message.reply_text("Invalid arguments.")
        return

    from bot.database import add_points
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.telegram_id == target_id))
        user = result.scalar_one_or_none()
        if not user:
            await update.message.reply_text("User not found.")
            return
        await add_points(session, user, amount, f"🛠️ Admin adjustment by {update.effective_user.id}")

    await update.message.reply_text(f"✅ {amount} pts {'added to' if amount > 0 else 'removed from'} {user.full_name}.")
