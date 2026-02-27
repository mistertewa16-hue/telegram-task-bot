from telegram import Update
from telegram.ext import (
    ContextTypes, ConversationHandler, CommandHandler,
    MessageHandler, CallbackQueryHandler, filters
)
from sqlalchemy import select, func
from bot.database import AsyncSessionLocal, add_points
from bot.models import User, Task, TaskStatus
from bot.utils.keyboards import (
    main_menu_keyboard, cancel_keyboard, category_keyboard,
    task_list_keyboard, task_detail_keyboard, category_filter_keyboard
)
from bot.utils.formatters import format_task
from bot.utils.decorators import require_user
from bot.config import (
    MIN_TASK_REWARD, MAX_TASK_REWARD, MAX_DAILY_POSTS,
    NEW_USER_POST_LIMIT, TASK_CATEGORIES
)
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

# Conversation states
TITLE, DESCRIPTION, CATEGORY, REWARD, DEADLINE, CONFIRM = range(6)


async def post_task_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == update.effective_user.id)
        )
        user = result.scalar_one_or_none()
        if not user:
            await update.message.reply_text("Please /start first.")
            return ConversationHandler.END

        if user.points <= MIN_TASK_REWARD:
            await update.message.reply_text(
                f"❌ You need at least <b>{MIN_TASK_REWARD + 1} pts</b> to post a task.\n"
                f"Your balance: <b>{user.points} pts</b>",
                parse_mode="HTML",
            )
            return ConversationHandler.END

        # Check daily post limit
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0)
        count_result = await session.execute(
            select(func.count(Task.id)).where(
                Task.poster_id == user.id,
                Task.created_at >= today_start
            )
        )
        daily_count = count_result.scalar()
        if daily_count >= MAX_DAILY_POSTS:
            await update.message.reply_text(
                f"❌ You've reached the daily post limit ({MAX_DAILY_POSTS} tasks/day).",
                parse_mode="HTML",
            )
            return ConversationHandler.END

        context.user_data["post"] = {}
        context.user_data["user_points"] = user.points
        context.user_data["tasks_completed"] = user.tasks_completed

    await update.message.reply_text(
        "📝 <b>Create a New Task</b>\n\nStep 1/5 — Enter a <b>title</b> for your task (max 200 chars):",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )
    return TITLE


async def post_task_title(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel":
        return await cancel_post(update, context)

    title = update.message.text.strip()
    if len(title) > 200:
        await update.message.reply_text("❌ Title too long. Keep it under 200 characters.")
        return TITLE

    context.user_data["post"]["title"] = title
    await update.message.reply_text(
        "Step 2/5 — Write a <b>description</b>. Be specific about what you need:",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )
    return DESCRIPTION


async def post_task_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel":
        return await cancel_post(update, context)

    context.user_data["post"]["description"] = update.message.text.strip()
    await update.message.reply_text(
        "Step 3/5 — Choose a <b>category</b>:",
        parse_mode="HTML",
        reply_markup=category_keyboard(),
    )
    return CATEGORY


async def post_task_category(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel":
        return await cancel_post(update, context)

    if update.message.text not in TASK_CATEGORIES:
        await update.message.reply_text("Please select a valid category from the buttons.")
        return CATEGORY

    context.user_data["post"]["category"] = update.message.text
    user_pts = context.user_data["user_points"]
    tasks_done = context.user_data["tasks_completed"]

    max_reward = min(user_pts - 1, MAX_TASK_REWARD)
    if tasks_done < 2:
        max_reward = min(max_reward, NEW_USER_POST_LIMIT)
        note = f"\n⚠️ New user limit: max <b>{NEW_USER_POST_LIMIT} pts</b> until you complete 2 tasks."
    else:
        note = ""

    await update.message.reply_text(
        f"Step 4/5 — Set the <b>reward points</b> (min {MIN_TASK_REWARD}, max {max_reward}):{note}",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )
    return REWARD


async def post_task_reward(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel":
        return await cancel_post(update, context)

    try:
        reward = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("❌ Please enter a valid number.")
        return REWARD

    user_pts = context.user_data["user_points"]
    tasks_done = context.user_data["tasks_completed"]
    max_reward = min(user_pts - 1, MAX_TASK_REWARD)
    if tasks_done < 2:
        max_reward = min(max_reward, NEW_USER_POST_LIMIT)

    if reward < MIN_TASK_REWARD:
        await update.message.reply_text(f"❌ Minimum reward is {MIN_TASK_REWARD} pts.")
        return REWARD
    if reward > max_reward:
        await update.message.reply_text(f"❌ Maximum reward is {max_reward} pts.")
        return REWARD

    context.user_data["post"]["reward"] = reward
    await update.message.reply_text(
        "Step 5/5 — Set <b>deadline in hours</b> for the doer after claiming (e.g. 24, 48, 72):",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )
    return DEADLINE


async def post_task_deadline(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel":
        return await cancel_post(update, context)

    try:
        hours = int(update.message.text.strip())
        assert 1 <= hours <= 168  # max 7 days
    except (ValueError, AssertionError):
        await update.message.reply_text("❌ Please enter hours between 1 and 168.")
        return DEADLINE

    context.user_data["post"]["deadline"] = hours
    post = context.user_data["post"]

    summary = (
        f"✅ <b>Task Summary</b>\n\n"
        f"📌 Title: {post['title']}\n"
        f"📂 Category: {post['category']}\n"
        f"💰 Reward: <b>{post['reward']} pts</b>\n"
        f"⏳ Deadline: {post['deadline']}h after claim\n\n"
        f"📝 {post['description']}\n\n"
        f"<b>Post this task?</b> Reply <b>yes</b> to confirm or <b>no</b> to cancel."
    )
    await update.message.reply_text(summary, parse_mode="HTML", reply_markup=cancel_keyboard())
    return CONFIRM


async def post_task_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip().lower()
    if text in ("no", "❌ cancel"):
        return await cancel_post(update, context)
    if text != "yes":
        await update.message.reply_text("Reply <b>yes</b> to confirm or <b>no</b> to cancel.", parse_mode="HTML")
        return CONFIRM

    post = context.user_data["post"]
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == update.effective_user.id)
        )
        user = result.scalar_one()

        if user.points < post["reward"]:
            await update.message.reply_text("❌ Insufficient points!", reply_markup=main_menu_keyboard())
            return ConversationHandler.END

        task = Task(
            poster_id=user.id,
            title=post["title"],
            description=post["description"],
            category=post["category"],
            reward_points=post["reward"],
            deadline_hours=post["deadline"],
        )
        session.add(task)
        user.tasks_posted += 1
        await add_points(session, user, -post["reward"], f"📤 Posted task: {post['title'][:40]}")
        await session.refresh(task)

    await update.message.reply_text(
        f"✅ <b>Task posted!</b> #{task.id}\n\n"
        f"💰 <b>{post['reward']} pts</b> have been reserved.\n"
        f"You'll be notified when someone claims or completes it!",
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(),
    )
    context.user_data.pop("post", None)
    return ConversationHandler.END


async def cancel_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("post", None)
    await update.message.reply_text("❌ Task creation cancelled.", reply_markup=main_menu_keyboard())
    return ConversationHandler.END


# ─── Browse Tasks ──────────────────────────────────────────────────────────────

@require_user
async def browse_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show category filter first."""
    msg = update.message or update.callback_query.message
    await msg.reply_text(
        "📋 <b>Browse Tasks</b>\n\nFilter by category:",
        parse_mode="HTML",
        reply_markup=category_filter_keyboard(),
    )


async def browse_tasks_filtered(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    category_filter = query.data.replace("filter:", "")

    async with AsyncSessionLocal() as session:
        stmt = select(Task).where(Task.status == TaskStatus.OPEN)
        if category_filter != "all":
            stmt = stmt.where(Task.category == category_filter)
        stmt = stmt.order_by(Task.reward_points.desc()).limit(20)
        result = await session.execute(stmt)
        tasks = result.scalars().all()

    if not tasks:
        await query.edit_message_text(
            "😕 No open tasks found in this category. Check back later!",
            reply_markup=category_filter_keyboard(),
        )
        return

    label = "All Categories" if category_filter == "all" else category_filter
    await query.edit_message_text(
        f"📋 <b>Open Tasks — {label}</b>\n\nTap a task to view details:",
        parse_mode="HTML",
        reply_markup=task_list_keyboard(tasks),
    )


async def view_task_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    task_id = int(query.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if not task:
            await query.edit_message_text("❌ Task not found.")
            return

        poster_result = await session.execute(select(User).where(User.id == task.poster_id))
        poster = poster_result.scalar_one()
        viewer_result = await session.execute(
            select(User).where(User.telegram_id == query.from_user.id)
        )
        viewer = viewer_result.scalar_one_or_none()

    # Don't show claim button if it's their own task or already claimed
    can_claim = (
        task.status == TaskStatus.OPEN
        and viewer
        and viewer.id != task.poster_id
    )

    await query.edit_message_text(
        format_task(task, poster_name=poster.full_name),
        parse_mode="HTML",
        reply_markup=task_detail_keyboard(task_id, show_claim=can_claim),
    )


# ─── Build ConversationHandler ─────────────────────────────────────────────────

def get_post_task_handler():
    return ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex("^➕ Post Task$"), post_task_start),
            CommandHandler("post", post_task_start),
        ],
        states={
            TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, post_task_title)],
            DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, post_task_description)],
            CATEGORY: [MessageHandler(filters.TEXT & ~filters.COMMAND, post_task_category)],
            REWARD: [MessageHandler(filters.TEXT & ~filters.COMMAND, post_task_reward)],
            DEADLINE: [MessageHandler(filters.TEXT & ~filters.COMMAND, post_task_deadline)],
            CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, post_task_confirm)],
        },
        fallbacks=[
            MessageHandler(filters.Regex("^❌ Cancel$"), cancel_post),
            CommandHandler("cancel", cancel_post),
        ],
    )
