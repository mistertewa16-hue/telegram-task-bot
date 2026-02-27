import os
from dotenv import load_dotenv

load_dotenv()

# Bot
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = list(map(int, os.getenv("ADMIN_IDS", "").split(","))) if os.getenv("ADMIN_IDS") else []

# Database
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/taskbot")

# Points Economy
STARTER_POINTS = 50
DAILY_BONUS_POINTS = 5
MIN_TASK_REWARD = 10
MAX_TASK_REWARD = 500
MAX_CONCURRENT_CLAIMS = 3
MAX_DAILY_POSTS = 5
NEW_USER_POST_LIMIT = 30       # Max pts for task until 2 tasks completed
DISPUTE_PENALTY = 10
AUTO_APPROVE_HOURS = 48

# Task Categories
TASK_CATEGORIES = [
    "💻 Tech & Dev",
    "🎨 Design",
    "✍️ Writing",
    "📣 Marketing",
    "🎓 Research",
    "🛠️ Other",
]
