"""Persistence building blocks shared by every context's private SQLAlchemy models (ADR 0015).

Models derive from `Base`, set their context's schema, and mix in `TimestampedMixin`. The Django
models of contexts not yet ported use `bemfarma.platform.django_models.TimestampedModel`.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Declarative base of every SQLAlchemy model. Each model sets its context's schema."""

    type_annotation_map = {datetime: DateTime(timezone=True)}


class TimestampedMixin:
    """Standard audit columns: `created_at` set once on insert, `updated_at` on every update.

    `onupdate` also applies to `update()` statements that do not set `updated_at` themselves.
    """

    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)
