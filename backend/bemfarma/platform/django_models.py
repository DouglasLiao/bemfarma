"""Django model base of the contexts not yet ported to SQLAlchemy; removed in the cleanup (ADR 0015)."""

from django.db import models


class TimestampedModel(models.Model):
    """Standard audit columns: `created_at` set once on insert, `updated_at` on every save.

    `QuerySet.update()` does not touch `auto_now` fields: guarded updates must set
    `updated_at` explicitly, as the inventory commands do.
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
