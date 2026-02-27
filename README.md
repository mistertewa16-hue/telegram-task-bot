# 🤖 TaskBot — Telegram Task Exchange Bot

A peer-to-peer task marketplace on Telegram. Users post tasks (spending points), others complete them (earning points), creating a self-sustaining economy.

---

## ✨ Features

- 💰 **Points Economy** — Post tasks to spend, complete tasks to earn
- 📋 **Task Categories** — Tech, Design, Writing, Marketing, Research, Other
- 🏆 **Leaderboard** — Top earners ranked by tasks completed
- ⚠️ **Dispute System** — Admin-mediated conflict resolution
- 🎁 **Daily Bonus** — +5 pts every 24 hours
- 🔔 **Notifications** — Real-time alerts for claims, submissions, approvals
- 🛡️ **Anti-Abuse** — Rate limits, concurrent job caps, new-user restrictions

---

## 🚀 Quick Start

### 1. Create Your Bot

1. Message [@BotFather](https://t.me/BotFather) on Telegram
2. Send `/newbot` and follow the prompts
3. Copy your **bot token**

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and fill in your BOT_TOKEN, ADMIN_IDS, DATABASE_URL
```

### 3. Run Locally with Docker

```bash
docker-compose up --build
```

That's it! Bot is running with a local PostgreSQL instance.

### 4. Run Without Docker

```bash
pip install -r requirements.txt
# Make sure PostgreSQL is running and DATABASE_URL is set
python -m bot.main
```

---

## ☁️ Deployment

### Render.com

1. Push code to GitHub
2. Create a new **Web Service** → connect repo
3. Set **Build Command**: `pip install -r requirements.txt`
4. Set **Start Command**: `python -m bot.main`
5. Add a **PostgreSQL** database from Render dashboard
6. Set environment variables: `BOT_TOKEN`, `ADMIN_IDS`, `DATABASE_URL` (Render auto-provides this)

### Railway.app

1. Push code to GitHub
2. Create new project → Deploy from GitHub
3. Add a **PostgreSQL** plugin
4. Set environment variables in Railway dashboard
5. Railway auto-detects `Dockerfile` and deploys

### Coolify (Self-hosted)

1. Create a new app in Coolify
2. Connect your git repo
3. Set build pack to **Dockerfile**
4. Add a PostgreSQL service and link it
5. Set environment variables
6. Deploy!

---

## 🎮 Bot Commands

| Command | Description |
|---|---|
| `/start` | Register and get starter points |
| `/help` | Show help message |
| `/balance` | Check your points |
| `/daily` | Claim daily bonus |
| `/leaderboard` | Top earners |

**Menu Buttons:**
| Button | Action |
|---|---|
| 📋 Browse Tasks | Find tasks to complete |
| ➕ Post Task | Create a new task |
| 🎒 My Jobs | Tasks you've claimed |
| 📤 My Posts | Tasks you've posted |
| 💰 Balance | Your stats |
| 🏆 Leaderboard | Rankings |
| 🎁 Daily Bonus | Free daily points |

**Admin Commands:**
| Command | Description |
|---|---|
| `/stats` | Bot-wide statistics |
| `/disputes` | List open disputes |
| `/ban <id>` | Ban a user |
| `/unban <id>` | Unban a user |
| `/addpoints <id> <amount>` | Manually adjust points |

---

## 💰 Points Economy

| Event | Points |
|---|---|
| New user bonus | +50 |
| Daily login | +5 |
| Post a task | −(reward amount) |
| Complete a task | +(reward amount) |
| Dispute lost (doer) | −10 |
| Min task reward | 10 |
| Max task reward | 500 |

---

## 📋 Task Lifecycle

```
OPEN → CLAIMED → SUBMITTED → APPROVED
                           ↘ DISPUTED → [admin] → resolved
```

- **OPEN**: Visible, claimable by anyone except the poster
- **CLAIMED**: Locked to one doer for deadline hours
- **SUBMITTED**: Doer sent proof, awaiting poster review
- **APPROVED**: Points transferred to doer ✅
- **DISPUTED**: Admin reviews and decides

---

## 🗂️ Project Structure

```
telegram-task-bot/
├── bot/
│   ├── main.py          # Entry point, handler registration
│   ├── config.py        # All configuration constants
│   ├── models.py        # SQLAlchemy ORM models
│   ├── database.py      # DB engine, sessions, helpers
│   ├── handlers/
│   │   ├── start.py     # /start, /help, balance, daily bonus
│   │   ├── tasks.py     # Post task, browse tasks
│   │   ├── jobs.py      # Claim, submit, approve
│   │   ├── leaderboard.py
│   │   ├── dispute.py   # Raise & resolve disputes
│   │   └── admin.py     # Admin-only commands
│   └── utils/
│       ├── keyboards.py  # All keyboard/button builders
│       ├── formatters.py # Message text formatters
│       └── decorators.py # @require_user, @require_admin
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

## 🔧 Configuration (config.py)

Easily adjust the economy by editing `bot/config.py`:

```python
STARTER_POINTS = 50      # Points new users receive
DAILY_BONUS_POINTS = 5   # Daily reward
MIN_TASK_REWARD = 10     # Floor for task reward
MAX_TASK_REWARD = 500    # Ceiling for task reward
MAX_CONCURRENT_CLAIMS = 3  # Max jobs a user can hold
MAX_DAILY_POSTS = 5      # Max tasks posted per day
AUTO_APPROVE_HOURS = 48  # Auto-approve if poster doesn't respond
```
