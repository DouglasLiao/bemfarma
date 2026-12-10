"""Imports every SQLAlchemy model module so `Base.metadata` is complete (Alembic, schema tests).

Add a context's `models` module here when the context is ported (ADR 0015).
"""

from bemfarma.modules.inventory import models as inventory_models
from bemfarma.platform.messaging import models as messaging_models
from bemfarma.platform.persistence import Base

metadata = Base.metadata
registry = Base.registry

__all__ = ['inventory_models', 'messaging_models', 'metadata', 'registry']
