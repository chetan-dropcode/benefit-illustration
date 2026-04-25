"""
app/db/orm_models.py — ORM tables matching the reference Excel domain.

Schema:
  users            — auth + encrypted PII
  illustrations    — one calculation run (policy-level metadata + IRR)
  illustration_rows— 20 year-wise rows per illustration
  bulk_jobs        — async bulk job tracking
  bulk_errors      — failed records

Indexing strategy:
  users.email        → UNIQUE (login lookup)
  illustrations.user_id → index (user history)
  illustration_rows.illustration_id → index (fetch rows)
  bulk_jobs.job_id   → UNIQUE (idempotency)
"""
from __future__ import annotations
from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int]  = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    encrypted_name: Mapped[str]   = mapped_column(Text, nullable=False)
    encrypted_dob: Mapped[str]    = mapped_column(Text, nullable=False)
    encrypted_mobile: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    illustrations: Mapped[list["Illustration"]] = relationship("Illustration", back_populates="user")


class Illustration(Base):
    __tablename__ = "illustrations"

    id: Mapped[int]  = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    gender: Mapped[str] = mapped_column(String(5), nullable=False)
    sum_assured: Mapped[float] = mapped_column(Float, nullable=False)
    modal_premium: Mapped[float] = mapped_column(Float, nullable=False)
    premium_frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    pt: Mapped[int]  = mapped_column(Integer, nullable=False)
    ppt: Mapped[int] = mapped_column(Integer, nullable=False)
    age_at_entry: Mapped[int] = mapped_column(Integer, nullable=False)
    irr: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # Encrypted DOB (PII)
    encrypted_dob: Mapped[str] = mapped_column(Text, nullable=False, default="")
    bulk_job_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="illustrations")
    rows: Mapped[list["IllustrationRow"]] = relationship("IllustrationRow", back_populates="illustration")


class IllustrationRow(Base):
    __tablename__ = "illustration_rows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    illustration_id: Mapped[int] = mapped_column(Integer, ForeignKey("illustrations.id"), nullable=False, index=True)
    policy_year: Mapped[int]     = mapped_column(Integer, nullable=False)
    premium: Mapped[float]       = mapped_column(Float, nullable=False)
    sum_assured: Mapped[float]   = mapped_column(Float, nullable=False)
    bonus_rate: Mapped[float]    = mapped_column(Float, nullable=False)
    bonus_amount: Mapped[float]  = mapped_column(Float, nullable=False)
    total_benefit: Mapped[float] = mapped_column(Float, nullable=False)
    net_cashflow: Mapped[float]  = mapped_column(Float, nullable=False)

    illustration: Mapped["Illustration"] = relationship("Illustration", back_populates="rows")


class BulkJob(Base):
    __tablename__ = "bulk_jobs"
    __table_args__ = (UniqueConstraint("job_id", name="uq_bulk_job_id"),)

    id: Mapped[int]  = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    total_records: Mapped[int]     = mapped_column(Integer, default=0)
    processed_records: Mapped[int] = mapped_column(Integer, default=0)
    error_records: Mapped[int]     = mapped_column(Integer, default=0)
    created_at: Mapped[datetime]   = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime]   = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class BulkError(Base):
    __tablename__ = "bulk_errors"

    id: Mapped[int]   = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    record_data: Mapped[str]     = mapped_column(Text, nullable=False)
    error_messages: Mapped[str]  = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())