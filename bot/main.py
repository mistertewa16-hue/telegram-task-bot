import asyncio
import logging
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, filters
)

from bot.config import BOT_TOKEN
from bot.database import init_db

from bot.handlers.start import (
    start_command, help_command, balance_command, daily_bonus_command
)
from bot.handlers.tasks import (
    get_post_task_handler, browse_tasks,
    browse_tasks_filtered, view_task_callback
)
from bot.handlers.jobs import (
    claim_task_callback, my_jobs, my_job_detail,
    my_posts, my_post_detail, approve_task_callback,
    get_submit_job_handler
)
from bot.handlers.leaderboard import leaderboard_command
from bot.handlers.dispute import (
    get_dispute_handler, resolve_dispute_callback, list_disputes_command
)
from bot.handlers.admin import (
    admin_stats, ban_user, unban_user, add_points_admin
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def post_init(application: Application):
    await init_db()
    logger.info("✅ Bot initialized.")


def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN is not set in environment variables!")

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    # ─── Conversation Handlers (must be registered first) ─────────────────────
    app.add_handler(get_post_task_handler())
    app.add_handler(get_submit_job_handler())
    app.add_handler(get_dispute_handler())

    # ─── Command Handlers ─────────────────────────────────────────────────────
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("balance", balance_command))
    app.add_handler(CommandHandler("daily", daily_bonus_command))
    app.add_handler(CommandHandler("leaderboard", leaderboard_command))
    app.add_handler(CommandHandler("disputes", list_disputes_command))

    # Admin commands
    app.add_handler(CommandHandler("stats", admin_stats))
    app.add_handler(CommandHandler("ban", ban_user))
    app.add_handler(CommandHandler("unban", unban_user))
    app.add_handler(CommandHandler("addpoints", add_points_admin))

    # ─── Menu Button Handlers ─────────────────────────────────────────────────
    app.add_handler(MessageHandler(filters.Regex("^📋 Browse Tasks$"), browse_tasks))
    app.add_handler(MessageHandler(filters.Regex("^🎒 My Jobs$"), my_jobs))
    app.add_handler(MessageHandler(filters.Regex("^📤 My Posts$"), my_posts))
    app.add_handler(MessageHandler(filters.Regex("^💰 Balance$"), balance_command))
    app.add_handler(MessageHandler(filters.Regex("^🏆 Leaderboard$"), leaderboard_command))
    app.add_handler(MessageHandler(filters.Regex("^🎁 Daily Bonus$"), daily_bonus_command))
    app.add_handler(MessageHandler(filters.Regex("^❓ Help$"), help_command))

    # ─── Inline Callback Handlers ─────────────────────────────────────────────
    app.add_handler(CallbackQueryHandler(browse_tasks_filtered, pattern=r"^filter:"))
    app.add_handler(CallbackQueryHandler(view_task_callback, pattern=r"^view_task:\d+$"))
    app.add_handler(CallbackQueryHandler(claim_task_callback, pattern=r"^claim_task:\d+$"))
    app.add_handler(CallbackQueryHandler(my_job_detail, pattern=r"^my_job:\d+$"))
    app.add_handler(CallbackQueryHandler(my_post_detail, pattern=r"^my_post:\d+$"))
    app.add_handler(CallbackQueryHandler(approve_task_callback, pattern=r"^approve_task:\d+$"))
    app.add_handler(CallbackQueryHandler(resolve_dispute_callback, pattern=r"^resolve_dispute:"))

    logger.info("🤖 Bot is starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
