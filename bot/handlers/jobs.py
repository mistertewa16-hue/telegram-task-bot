from telegram import Update
from telegram.ext import (
    ContextTypes, ConversationHandler, MessageHandler,
    CallbackQueryHandler, filters
)
from sqlalchemy import select, func
from datetime import datetime
from bot.database import AsyncSessionLocal, add_points
from bot.models import User, Task, TaskStatus
from bot.utils.keyboards import (
    main_menu_keyboard, my_jobs_keyboard, my_posts_keyboard,
    submit_job_keyboard, submission_review_keyboard, cancel_keyboard
)
from bot.utils.formatters import format_task
from bot.utils.decorators import require_user
from bot.config import MAX_CONCURRENT_CLAIMS
import logging

logger = logging.getLogger(__name__)

PROOF_TEXT, PROOF_FILE = range(2)


# ─── Claim a Task ──────────────────────────────────────────────────────────────

async def claim_task_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    task_id = int(query.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        user_result = await session.execute(
            select(User).where(User.telegram_id == query.from_user.id)
        )
        user = user_result.scalar_one_or_none()
        if not user:
            await query.edit_message_text("Please /start first.")
            return

        task_result = await session.execute(select(Task).where(Task.id == task_id))
        task = task_result.scalar_one_or_none()

        if not task or task.status != TaskStatus.OPEN:
            await query.edit_message_text("❌ This task is no longer available.")
            return

        if task.poster_id == user.id:
            await query.answer("❌ You can't claim your own task!", show_alert=True)
            return

        # Check concurrent claim limit
        active_result = await session.execute(
            select(func.count(Task.id)).where(
                Task.claimed_by == user.id,
                Task.status.in_([TaskStatus.CLAIMED, TaskStatus.SUBMITTED])
            )
        )
        active_count = active_result.scalar()
        if active_count >= MAX_CONCURRENT_CLAIMS:
            await query.answer(
                f"❌ You can only hold {MAX_CONCURRENT_CLAIMS} active jobs at once!",
                show_alert=True
            )
            return

        task.status = TaskStatus.CLAIMED
        task.claimed_by = user.id
        task.claimed_at = datetime.utcnow()
        await session.commit()

        # Notify the poster
        poster_result = await session.execute(select(User).where(User.id == task.poster_id))
        poster = poster_result.scalar_one()

    # Notify poster
    try:
        await context.bot.send_message(
            chat_id=poster.telegram_id,
            text=(
                f"🔔 <b>Your task was claimed!</b>\n\n"
                f"Task #{task.id}: <b>{task.title}</b>\n"
                f"Claimed by: {query.from_user.full_name}\n"
                f"⏳ Doer has {task.deadline_hours}h to complete it."
            ),
            parse_mode="HTML",
        )
    except Exception:
        pass

    await query.edit_message_text(
        f"✅ <b>Task #{task_id} claimed!</b>\n\n"
        f"📌 {task.title}\n"
        f"💰 Reward: {task.reward_points} pts\n"
        f"⏳ Complete within {task.deadline_hours}h\n\n"
        f"Go to <b>🎒 My Jobs</b> to submit your proof when done!",
        parse_mode="HTML",
    )


# ─── My Jobs ──────────────────────────────────────────────────────────────────

@require_user
async def my_jobs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with AsyncSessionLocal() as session:
        user_result = await session.execute(
            select(User).where(User.telegram_id == update.effective_user.id)
        )
        user = user_result.scalar_one()

        result = await session.execute(
            select(Task).where(
                Task.claimed_by == user.id,
                Task.status.in_([TaskStatus.CLAIMED, TaskStatus.SUBMITTED, TaskStatus.DISPUTED])
            ).order_by(Task.claimed_at.desc()).limit(10)
        )
        tasks = result.scalars().all()

    if not tasks:
        await update.message.reply_text(
            "🎒 You have no active jobs.\n\nBrowse tasks to start earning!",
            reply_markup=main_menu_keyboard(),
        )
        return

    await update.message.reply_text(
        "🎒 <b>My Active Jobs</b>\n\nTap a job to manage it:",
        parse_mode="HTML",
        reply_markup=my_jobs_keyboard(tasks),
    )


async def my_job_detail(update: Update, context: ContextTypes.DEFAULT_TYPE):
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

    text = format_task(task, poster_name=poster.full_name)

    if task.status == TaskStatus.CLAIMED:
        keyboard = submit_job_keyboard(task_id)
        text += "\n\n📤 Ready to submit? Click the button below!"
    elif task.status == TaskStatus.SUBMITTED:
        keyboard = None
        text += "\n\n⏳ Waiting for poster to review your submission..."
    else:
        keyboard = None

    await query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)


# ─── Submit Proof ─────────────────────────────────────────────────────────────

async def submit_job_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    task_id = int(query.data.split(":")[1])
    context.user_data["submitting_task_id"] = task_id

    await query.message.reply_text(
        "📤 <b>Submit Proof</b>\n\n"
        "Describe what you did and/or send a screenshot.\n"
        "First, type your <b>proof text</b>:",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )
    return PROOF_TEXT


async def submit_proof_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel":
        context.user_data.pop("submitting_task_id", None)
        await update.message.reply_text("Cancelled.", reply_markup=main_menu_keyboard())
        return ConversationHandler.END

    context.user_data["proof_text"] = update.message.text.strip()
    await update.message.reply_text(
        "📎 Now send a <b>screenshot or file</b> as proof, or type <b>skip</b> if not needed:",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )
    return PROOF_FILE


async def submit_proof_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel":
        context.user_data.pop("submitting_task_id", None)
        context.user_data.pop("proof_text", None)
        await update.message.reply_text("Cancelled.", reply_markup=main_menu_keyboard())
        return ConversationHandler.END

    file_id = None
    if update.message.document:
        file_id = update.message.document.file_id
    elif update.message.photo:
        file_id = update.message.photo[-1].file_id
    elif update.message.text and update.message.text.lower() != "skip":
        await update.message.reply_text("Send a file/photo or type 'skip'.")
        return PROOF_FILE

    task_id = context.user_data.get("submitting_task_id")
    proof_text = context.user_data.get("proof_text", "")

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()

        if not task or task.status != TaskStatus.CLAIMED:
            await update.message.reply_text(
                "❌ Task is no longer available for submission.",
                reply_markup=main_menu_keyboard()
            )
            return ConversationHandler.END

        task.status = TaskStatus.SUBMITTED
        task.submitted_at = datetime.utcnow()
        task.proof_text = proof_text
        task.proof_file_id = file_id
        await session.commit()

        poster_result = await session.execute(select(User).where(User.id == task.poster_id))
        poster = poster_result.scalar_one()

    # Notify poster
    try:
        text = (
            f"🔔 <b>Proof submitted for your task!</b>\n\n"
            f"Task #{task.id}: <b>{task.title}</b>\n\n"
            f"📝 Proof: {proof_text}\n\n"
            f"Please review and approve or dispute."
        )
        if file_id:
            await context.bot.send_photo(
                chat_id=poster.telegram_id,
                photo=file_id,
                caption=text,
                parse_mode="HTML",
                reply_markup=submission_review_keyboard(task_id),
            )
        else:
            await context.bot.send_message(
                chat_id=poster.telegram_id,
                text=text,
                parse_mode="HTML",
                reply_markup=submission_review_keyboard(task_id),
            )
    except Exception as e:
        logger.error(f"Failed to notify poster: {e}")

    context.user_data.pop("submitting_task_id", None)
    context.user_data.pop("proof_text", None)

    await update.message.reply_text(
        f"✅ <b>Proof submitted!</b>\n\nThe poster has been notified and will review your work.\n"
        f"You'll receive your <b>{task.reward_points} pts</b> once approved!",
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(),
    )
    return ConversationHandler.END


# ─── My Posts ─────────────────────────────────────────────────────────────────

@require_user
async def my_posts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with AsyncSessionLocal() as session:
        user_result = await session.execute(
            select(User).where(User.telegram_id == update.effective_user.id)
        )
        user = user_result.scalar_one()

        result = await session.execute(
            select(Task).where(
                Task.poster_id == user.id
            ).order_by(Task.created_at.desc()).limit(15)
        )
        tasks = result.scalars().all()

    if not tasks:
        await update.message.reply_text(
            "📤 You haven't posted any tasks yet.\n\nTap ➕ Post Task to create one!",
            reply_markup=main_menu_keyboard(),
        )
        return

    await update.message.reply_text(
        "📤 <b>My Posted Tasks</b>:",
        parse_mode="HTML",
        reply_markup=my_posts_keyboard(tasks),
    )


async def my_post_detail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    task_id = int(query.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if not task:
            await query.edit_message_text("❌ Task not found.")
            return
        claimer = None
        if task.claimed_by:
            claimer_result = await session.execute(select(User).where(User.id == task.claimed_by))
            claimer = claimer_result.scalar_one_or_none()

    text = format_task(task, claimer_name=claimer.full_name if claimer else None)

    keyboard = None
    if task.status == TaskStatus.SUBMITTED:
        keyboard = submission_review_keyboard(task_id)
        text += "\n\n📋 Proof submitted! Please review."

    await query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)


# ─── Approve Task ─────────────────────────────────────────────────────────────

async def approve_task_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    task_id = int(query.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        poster_result = await session.execute(
            select(User).where(User.telegram_id == query.from_user.id)
        )
        poster = poster_result.scalar_one_or_none()

        result = await session.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()

        if not task or task.poster_id != poster.id:
            await query.answer("❌ Not your task!", show_alert=True)
            return

        if task.status != TaskStatus.SUBMITTED:
            await query.answer("❌ Task is not in submitted state.", show_alert=True)
            return

        doer_result = await session.execute(select(User).where(User.id == task.claimed_by))
        doer = doer_result.scalar_one()

        task.status = TaskStatus.APPROVED
        task.approved_at = datetime.utcnow()
        doer.tasks_completed += 1
        await add_points(session, doer, task.reward_points, f"✅ Task #{task.id} approved: {task.title[:40]}", task.id)

    try:
        await context.bot.send_message(
            chat_id=doer.telegram_id,
            text=(
                f"🎉 <b>Task approved!</b>\n\n"
                f"Task #{task.id}: <b>{task.title}</b>\n"
                f"💰 <b>+{task.reward_points} pts</b> added to your balance!"
            ),
            parse_mode="HTML",
        )
    except Exception:
        pass

    await query.edit_message_text(
        f"✅ <b>Task #{task_id} approved!</b>\n\n"
        f"{task.reward_points} pts transferred to {doer.full_name}.",
        parse_mode="HTML",
    )


# ─── ConversationHandler for submission ──────────────────────────────────────

def get_submit_job_handler():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(submit_job_start, pattern=r"^submit_job:\d+$")],
        states={
            PROOF_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, submit_proof_text)],
            PROOF_FILE: [
                MessageHandler(filters.PHOTO | filters.Document.ALL, submit_proof_file),
                MessageHandler(filters.TEXT & ~filters.COMMAND, submit_proof_file),
            ],
        },
        fallbacks=[
            MessageHandler(filters.Regex("^❌ Cancel$"), lambda u, c: ConversationHandler.END),
        ],
    )
