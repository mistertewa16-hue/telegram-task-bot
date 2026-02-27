from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, MessageHandler, filters
from bot.database import AsyncSessionLocal, get_or_create_user
from bot.utils.keyboards import main_menu_keyboard
from bot.utils.decorators import require_user
import logging

logger = logging.getLogger(__name__)

HELP_TEXT = """
🤖 <b>TaskBot Help</b>

<b>How it works:</b>
1. You start with <b>50 points</b> 🎉
2. <b>Post tasks</b> → spend your points as a reward
3. <b>Claim & complete tasks</b> → earn points
4. Use earned points to post more tasks!

<b>Commands & Buttons:</b>
• 📋 <b>Browse Tasks</b> — see open tasks you can do
• ➕ <b>Post Task</b> — create a task others can complete
• 🎒 <b>My Jobs</b> — tasks you've claimed/submitted
• 📤 <b>My Posts</b> — tasks you've posted
• 💰 <b>Balance</b> — check your points & stats
• 🏆 <b>Leaderboard</b> — top earners
• 🎁 <b>Daily Bonus</b> — claim 5 free points daily!

<b>Rules:</b>
• Minimum reward: 10 pts | Maximum: 500 pts
• You can hold up to 3 active jobs at once
• Poster must approve/reject within 48h or auto-approved
• Disputes are reviewed by admins
"""


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tg_user = update.effective_user
    async with AsyncSessionLocal() as session:
        user = await get_or_create_user(
            session,
            tg_user.id,
            tg_user.full_name,
            tg_user.username,
        )
        is_new = user.tasks_completed == 0 and user.tasks_posted == 0

    if is_new:
        text = (
            f"👋 Welcome to <b>TaskBot</b>, {tg_user.first_name}!\n\n"
            f"You've received <b>50 starter points</b> 🎉\n\n"
            f"Post tasks for others to complete, or browse open tasks to earn points!\n\n"
            f"Use the menu below to get started 👇"
        )
    else:
        text = f"👋 Welcome back, <b>{tg_user.first_name}</b>! You have <b>{user.points} pts</b>."

    await update.message.reply_text(
        text,
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP_TEXT, parse_mode="HTML", reply_markup=main_menu_keyboard())


@require_user
async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from bot.database import AsyncSessionLocal
    from bot.models import User
    from sqlalchemy import select
    from bot.utils.formatters import format_balance

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == update.effective_user.id)
        )
        user = result.scalar_one()
    await update.message.reply_text(format_balance(user), parse_mode="HTML")


@require_user
async def daily_bonus_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from bot.models import User
    from bot.database import AsyncSessionLocal, add_points
    from sqlalchemy import select
    from datetime import datetime, timedelta
    from bot.config import DAILY_BONUS_POINTS

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == update.effective_user.id)
        )
        user = result.scalar_one()

        now = datetime.utcnow()
        if user.last_daily_bonus and (now - user.last_daily_bonus) < timedelta(hours=24):
            remaining = timedelta(hours=24) - (now - user.last_daily_bonus)
            hours = int(remaining.total_seconds() // 3600)
            minutes = int((remaining.total_seconds() % 3600) // 60)
            await update.message.reply_text(
                f"⏳ You already claimed your daily bonus!\n"
                f"Come back in <b>{hours}h {minutes}m</b>.",
                parse_mode="HTML",
            )
            return

        user.last_daily_bonus = now
        await add_points(session, user, DAILY_BONUS_POINTS, "🎁 Daily bonus")
        await update.message.reply_text(
            f"🎁 <b>Daily bonus claimed!</b>\n\n"
            f"+{DAILY_BONUS_POINTS} pts added! Your balance: <b>{user.points} pts</b>",
            parse_mode="HTML",
        )
