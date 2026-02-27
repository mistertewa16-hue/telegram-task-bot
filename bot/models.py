from datetime import datetime
from sqlalchemy import (
    Column, Integer, BigInteger, String, Text, DateTime,
    ForeignKey, Enum, Boolean
)
from sqlalchemy.orm import declarative_base, relationship
import enum

Base = declarative_base()


class TaskStatus(str, enum.Enum):
    OPEN = "open"
    CLAIMED = "claimed"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    DISPUTED = "disputed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


class DisputeStatus(str, enum.Enum):
    OPEN = "open"
    RESOLVED_POSTER = "resolved_poster"
    RESOLVED_DOER = "resolved_doer"
    CLOSED = "closed"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(BigInteger, unique=True, nullable=False, index=True)
    username = Column(String(100), nullable=True)
    full_name = Column(String(200), nullable=False)
    points = Column(Integer, default=50, nullable=False)
    tasks_completed = Column(Integer, default=0)
    tasks_posted = Column(Integer, default=0)
    last_daily_bonus = Column(DateTime, nullable=True)
    is_banned = Column(Boolean, default=False)
    joined_at = Column(DateTime, default=datetime.utcnow)

    posted_tasks = relationship("Task", foreign_keys="Task.poster_id", back_populates="poster")
    claimed_tasks = relationship("Task", foreign_keys="Task.claimed_by", back_populates="claimer")
    transactions = relationship("Transaction", back_populates="user")
    disputes_raised = relationship("Dispute", foreign_keys="Dispute.raised_by", back_populates="raiser")


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True)
    poster_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(50), nullable=False)
    reward_points = Column(Integer, nullable=False)
    status = Column(Enum(TaskStatus), default=TaskStatus.OPEN, nullable=False)
    claimed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    deadline_hours = Column(Integer, default=24)
    claimed_at = Column(DateTime, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    proof_text = Column(Text, nullable=True)
    proof_file_id = Column(String(200), nullable=True)

    poster = relationship("User", foreign_keys=[poster_id], back_populates="posted_tasks")
    claimer = relationship("User", foreign_keys=[claimed_by], back_populates="claimed_tasks")
    dispute = relationship("Dispute", back_populates="task", uselist=False)


class Dispute(Base):
    __tablename__ = "disputes"

    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, unique=True)
    raised_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    reason = Column(Text, nullable=False)
    status = Column(Enum(DisputeStatus), default=DisputeStatus.OPEN)
    admin_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)

    task = relationship("Task", back_populates="dispute")
    raiser = relationship("User", foreign_keys=[raised_by], back_populates="disputes_raised")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    amount = Column(Integer, nullable=False)  # positive = credit, negative = debit
    reason = Column(String(200), nullable=False)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="transactions")
