"""Persistence building blocks shared by every context's private models.

`TimestampedModel` serves the Django models until each context is ported (ADR 0015). New models
derive from `Base` and mix in `TimestampedMixin`.
"""

from datetime import UTC, datetime

from django.db import models
from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class TimestampedModel(models.Model):
    """Standard audit columns: `created_at` set once on insert, `updated_at` on every save.

    `QuerySet.update()` does not touch `auto_now` fields: guarded updates must set
    `updated_at` explicitly, as the inventory commands do.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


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
