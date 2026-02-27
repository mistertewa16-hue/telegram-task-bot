from datetime import datetime
from bot.models import Task, User


def format_task(task: Task, poster_name: str = None, claimer_name: str = None) -> str:
    status_emoji = {
        "open": "🟢",
        "claimed": "🟡",
        "submitted": "🔵",
        "approved": "✅",
        "disputed": "🔴",
        "expired": "⚫",
        "cancelled": "⚫",
    }
    emoji = status_emoji.get(task.status.value, "❓")

    text = (
        f"{emoji} <b>Task #{task.id}</b>\n"
        f"📌 <b>{task.title}</b>\n"
        f"📂 {task.category}\n"
        f"💰 Reward: <b>{task.reward_points} pts</b>\n"
        f"⏳ Deadline: {task.deadline_hours}h after claim\n\n"
        f"📝 {task.description}\n"
    )
    if poster_name:
        text += f"\n👤 Posted by: {poster_name}"
    if claimer_name:
        text += f"\n🛠️ Claimed by: {claimer_name}"
    text += f"\n🕐 {task.created_at.strftime('%Y-%m-%d %H:%M')} UTC"
    return text


def format_balance(user: User) -> str:
    return (
        f"💰 <b>Your Balance</b>\n\n"
        f"Points: <b>{user.points} pts</b>\n"
        f"Tasks Completed: {user.tasks_completed}\n"
        f"Tasks Posted: {user.tasks_posted}\n"
        f"Member since: {user.joined_at.strftime('%Y-%m-%d')}"
    )


def format_leaderboard(users: list, current_user_id: int = None) -> str:
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>Leaderboard — Top Earners</b>\n"]
    for i, user in enumerate(users):
        medal = medals[i] if i < 3 else f"{i+1}."
        marker = " ← you" if user.telegram_id == current_user_id else ""
        lines.append(
            f"{medal} <b>{user.full_name}</b>{marker}\n"
            f"   💰 {user.points} pts | ✅ {user.tasks_completed} tasks\n"
        )
    return "\n".join(lines)
