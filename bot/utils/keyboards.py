from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from bot.config import TASK_CATEGORIES


def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        [
            ["📋 Browse Tasks", "➕ Post Task"],
            ["🎒 My Jobs", "📤 My Posts"],
            ["💰 Balance", "🏆 Leaderboard"],
            ["🎁 Daily Bonus", "❓ Help"],
        ],
        resize_keyboard=True,
    )


def cancel_keyboard():
    return ReplyKeyboardMarkup([["❌ Cancel"]], resize_keyboard=True)


def category_keyboard():
    buttons = [[KeyboardButton(cat)] for cat in TASK_CATEGORIES]
    buttons.append([KeyboardButton("❌ Cancel")])
    return ReplyKeyboardMarkup(buttons, resize_keyboard=True)


def task_list_keyboard(tasks):
    """Inline keyboard for a list of tasks."""
    buttons = []
    for task in tasks:
        buttons.append([
            InlineKeyboardButton(
                f"#{task.id} | {task.title[:30]} | {task.reward_points}pts",
                callback_data=f"view_task:{task.id}"
            )
        ])
    return InlineKeyboardMarkup(buttons)


def task_detail_keyboard(task_id: int, show_claim=True):
    buttons = []
    if show_claim:
        buttons.append([InlineKeyboardButton("✅ Claim Task", callback_data=f"claim_task:{task_id}")])
    buttons.append([InlineKeyboardButton("🔙 Back to List", callback_data="browse_tasks")])
    return InlineKeyboardMarkup(buttons)


def submission_review_keyboard(task_id: int):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Approve", callback_data=f"approve_task:{task_id}"),
            InlineKeyboardButton("❌ Dispute", callback_data=f"dispute_task:{task_id}"),
        ]
    ])


def my_jobs_keyboard(tasks):
    buttons = []
    for task in tasks:
        label = f"#{task.id} | {task.title[:25]} | {task.status.value}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"my_job:{task.id}")])
    return InlineKeyboardMarkup(buttons)


def my_posts_keyboard(tasks):
    buttons = []
    for task in tasks:
        label = f"#{task.id} | {task.title[:25]} | {task.status.value}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"my_post:{task.id}")])
    return InlineKeyboardMarkup(buttons)


def submit_job_keyboard(task_id: int):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📤 Submit Proof", callback_data=f"submit_job:{task_id}")]
    ])


def category_filter_keyboard():
    buttons = [[InlineKeyboardButton("🌐 All Categories", callback_data="filter:all")]]
    for cat in TASK_CATEGORIES:
        buttons.append([InlineKeyboardButton(cat, callback_data=f"filter:{cat}")])
    return InlineKeyboardMarkup(buttons)


def dispute_resolve_keyboard(dispute_id: int):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👤 Refund Poster", callback_data=f"resolve_dispute:{dispute_id}:poster"),
            InlineKeyboardButton("🛠️ Pay Doer", callback_data=f"resolve_dispute:{dispute_id}:doer"),
        ]
    ])
