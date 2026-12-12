"""Imports every SQLAlchemy model module so `Base.metadata` is complete (Alembic, schema tests).

Add a context's `models` module here when it gains tables.
"""

from bemfarma.modules.accounts import models as accounts_models
from bemfarma.modules.catalog import models as catalog_models
from bemfarma.modules.inventory import models as inventory_models
from bemfarma.modules.pricing import models as pricing_models
from bemfarma.platform.messaging import models as messaging_models
from bemfarma.platform.persistence import Base

metadata = Base.metadata
registry = Base.registry

__all__ = [
    'accounts_models',
    'catalog_models',
    'inventory_models',
    'messaging_models',
    'metadata',
    'pricing_models',
    'registry',
]
