"""Persistence building blocks shared by every context's private models."""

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
