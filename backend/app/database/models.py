
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    String,
    Integer,
    Numeric,
    ForeignKey,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector

from backend.app.database.base import Base


class Team(Base):
    __tablename__ = "teams"

    team_id: Mapped[str] = mapped_column(
        String(100),
        primary_key=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    api_key_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        index=True,
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    token_budget: Mapped[int] = mapped_column(
        Integer,
        default=1_000_000,
        nullable=False,
    )

    tokens_used: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    tokens_reserved: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    monthly_budget_inr: Mapped[Decimal] = mapped_column(
        Numeric(14, 6),
        default=Decimal("5000.000000"),
        nullable=False,
    )

    monthly_spend_inr: Mapped[Decimal] = mapped_column(
        Numeric(14, 6),
        default=Decimal("0.000000"),
        nullable=False,
    )

    spend_reserved_inr: Mapped[Decimal] = mapped_column(
        Numeric(14, 6),
        default=Decimal("0.000000"),
        nullable=False,
    )

    requests_per_minute: Mapped[int] = mapped_column(
        Integer,
        default=60,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class UsageRecord(Base):
    __tablename__ = "usage_records"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    team_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("teams.team_id"),
        nullable=False,
        index=True,
    )

    model: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    provider: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    prompt_tokens: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    completion_tokens: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    total_tokens: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    cost_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 6),
        default=Decimal("0.000000"),
        nullable=False,
    )

    latency_ms: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class SemanticCacheEntry(Base):
    __tablename__ = "semantic_cache_entries"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    team_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("teams.team_id"),
        nullable=False,
        index=True,
    )

    prompt_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        index=True,
    )

    embedding = mapped_column(
        Vector(1536),
        nullable=True,
    )

    response_json: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
