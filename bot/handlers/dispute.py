from telegram import Update
from telegram.ext import (
    ContextTypes, ConversationHandler, MessageHandler,
    CallbackQueryHandler, filters
)
from sqlalchemy import select
from datetime import datetime
from bot.database import AsyncSessionLocal, add_points
from bot.models import User, Task, TaskStatus, Dispute, DisputeStatus, Transaction
from bot.utils.keyboards import main_menu_keyboard, cancel_keyboard, dispute_resolve_keyboard
from bot.utils.decorators import require_user, require_admin
from bot.config import DISPUTE_PENALTY, ADMIN_IDS
import logging

logger = logging.getLogger(__name__)

DISPUTE_REASON = 0


async def dispute_task_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    task_id = int(query.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Task).where(Task.id == task_id))
        task = result.scalar_one_or_none()
        if not task or task.status != TaskStatus.SUBMITTED:
            await query.answer("❌ You can only dispute submitted tasks.", show_alert=True)
            return

        # Check poster is the one disputing
        user_result = await session.execute(
            select(User).where(User.telegram_id == query.from_user.id)
        )
        user = user_result.scalar_one_or_none()
        if not user or user.id != task.poster_id:
            await query.answer("❌ Only the poster can dispute.", show_alert=True)
            return

        # Check if dispute already exists
        existing = await session.execute(select(Dispute).where(Dispute.task_id == task_id))
        if existing.scalar_one_or_none():
            await query.answer("❌ Dispute already raised.", show_alert=True)
            return

    context.user_data["dispute_task_id"] = task_id

    await query.message.reply_text(
        f"⚠️ <b>Raise Dispute — Task #{task_id}</b>\n\n"
        f"Explain why you're disputing this submission. Be specific.",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )
    return DISPUTE_REASON


async def dispute_reason_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "❌ Cancel":
        context.user_data.pop("dispute_task_id", None)
        await update.message.reply_text("Cancelled.", reply_markup=main_menu_keyboard())
        return ConversationHandler.END

    reason = update.message.text.strip()
    task_id = context.user_data.pop("dispute_task_id", None)
    if not task_id:
        await update.message.reply_text("❌ Session expired.", reply_markup=main_menu_keyboard())
        return ConversationHandler.END

    async with AsyncSessionLocal() as session:
        user_result = await session.execute(
            select(User).where(User.telegram_id == update.effective_user.id)
        )
        user = user_result.scalar_one()

        task_result = await session.execute(select(Task).where(Task.id == task_id))
        task = task_result.scalar_one()

        dispute = Dispute(
            task_id=task_id,
            raised_by=user.id,
            reason=reason,
        )
        task.status = TaskStatus.DISPUTED
        session.add(dispute)
        await session.commit()
        await session.refresh(dispute)

        doer_result = await session.execute(select(User).where(User.id == task.claimed_by))
        doer = doer_result.scalar_one()

    # Notify doer
    try:
        await context.bot.send_message(
            chat_id=doer.telegram_id,
            text=(
                f"⚠️ <b>Dispute raised on your submission!</b>\n\n"
                f"Task #{task.id}: {task.title}\n"
                f"Reason: {reason}\n\n"
                f"An admin will review and decide. Stay tuned."
            ),
            parse_mode="HTML",
        )
    except Exception:
        pass

    # Notify admins
    for admin_id in ADMIN_IDS:
        try:
            await context.bot.send_message(
                chat_id=admin_id,
                text=(
                    f"🚨 <b>New Dispute #{dispute.id}</b>\n\n"
                    f"Task #{task.id}: {task.title}\n"
                    f"Reward: {task.reward_points} pts\n"
                    f"Poster: {user.full_name}\n"
                    f"Doer: {doer.full_name}\n\n"
                    f"Reason: {reason}"
                ),
                parse_mode="HTML",
                reply_markup=dispute_resolve_keyboard(dispute.id),
            )
        except Exception as e:
            logger.error(f"Failed to notify admin {admin_id}: {e}")

    await update.message.reply_text(
        f"⚠️ <b>Dispute raised!</b>\n\n"
        f"Task #{task_id} has been flagged. An admin will review and decide.\n"
        f"Both parties will be notified of the outcome.",
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(),
    )
    return ConversationHandler.END


# ─── Admin Resolve Dispute ────────────────────────────────────────────────────

async def resolve_dispute_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id not in ADMIN_IDS:
        await query.answer("❌ Admins only.", show_alert=True)
        return

    parts = query.data.split(":")
    dispute_id = int(parts[1])
    decision = parts[2]  # "poster" or "doer"

    async with AsyncSessionLocal() as session:
        dispute_result = await session.execute(select(Dispute).where(Dispute.id == dispute_id))
        dispute = dispute_result.scalar_one_or_none()
        if not dispute or dispute.status != DisputeStatus.OPEN:
            await query.edit_message_text("❌ Dispute not found or already resolved.")
            return

        task_result = await session.execute(select(Task).where(Task.id == dispute.task_id))
        task = task_result.scalar_one()

        poster_result = await session.execute(select(User).where(User.id == task.poster_id))
        poster = poster_result.scalar_one()

        doer_result = await session.execute(select(User).where(User.id == task.claimed_by))
        doer = doer_result.scalar_one()

        if decision == "poster":
            # Refund poster, penalize doer
            task.status = TaskStatus.OPEN
            task.claimed_by = None
            task.claimed_at = None
            task.submitted_at = None
            task.proof_text = None
            task.proof_file_id = None
            await add_points(session, poster, task.reward_points, f"🔄 Dispute #{dispute_id} refund", task.id)
            if doer.points >= DISPUTE_PENALTY:
                await add_points(session, doer, -DISPUTE_PENALTY, f"⚠️ Dispute #{dispute_id} penalty", task.id)
            dispute.status = DisputeStatus.RESOLVED_POSTER
            result_text = f"Poster refunded. Task reopened. Doer penalized {DISPUTE_PENALTY} pts."
            poster_msg = f"✅ Dispute resolved in your favor! {task.reward_points} pts refunded. Task reopened."
            doer_msg = f"❌ Dispute ruled against you. -{DISPUTE_PENALTY} pts penalty applied."
        else:
            # Pay doer
            task.status = TaskStatus.APPROVED
            task.approved_at = datetime.utcnow()
            doer.tasks_completed += 1
            await add_points(session, doer, task.reward_points, f"✅ Dispute #{dispute_id} resolved for doer", task.id)
            dispute.status = DisputeStatus.RESOLVED_DOER
            result_text = f"Doer paid {task.reward_points} pts. Task marked approved."
            poster_msg = f"❌ Dispute ruled against you. The doer was paid."
            doer_msg = f"✅ Dispute resolved in your favor! +{task.reward_points} pts added!"

        dispute.resolved_at = datetime.utcnow()
        await session.commit()

    # Notify parties
    for telegram_id, msg in [(poster.telegram_id, poster_msg), (doer.telegram_id, doer_msg)]:
        try:
            await context.bot.send_message(chat_id=telegram_id, text=msg, parse_mode="HTML")
        except Exception:
            pass

    await query.edit_message_text(
        f"✅ <b>Dispute #{dispute_id} Resolved</b>\n\n{result_text}",
        parse_mode="HTML",
    )


# ─── List open disputes (admin) ───────────────────────────────────────────────

@require_admin
async def list_disputes_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Dispute).where(Dispute.status == DisputeStatus.OPEN)
            .order_by(Dispute.created_at.asc())
        )
        disputes = result.scalars().all()

    if not disputes:
        await update.message.reply_text("✅ No open disputes!")
        return

    lines = [f"🚨 <b>Open Disputes ({len(disputes)})</b>\n"]
    for d in disputes:
        lines.append(f"• Dispute #{d.id} — Task #{d.task_id}\n  Reason: {d.reason[:80]}")

    await update.message.reply_text("\n".join(lines), parse_mode="HTML")


def get_dispute_handler():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(dispute_task_start, pattern=r"^dispute_task:\d+$")],
        states={
            DISPUTE_REASON: [MessageHandler(filters.TEXT & ~filters.COMMAND, dispute_reason_received)],
        },
        fallbacks=[
            MessageHandler(filters.Regex("^❌ Cancel$"), lambda u, c: ConversationHandler.END),
        ],
    )
