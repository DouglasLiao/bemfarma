"""Private persistence models of the catalog context.

Tables live in the `catalog` PostgreSQL schema. Other contexts reference products only
through UUID soft links (ADR 0013); inventory's `sku_id` is a product id.
"""

import uuid
from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from bemfarma.modules.catalog.constants import SCHEMA
from bemfarma.platform.persistence import Base, TimestampedMixin


class Product(TimestampedMixin, Base):
    __tablename__ = 'product'
    __table_args__ = (
        Index('catalog_product_listing_idx', 'is_active', 'name', 'id'),
        Index(
            'product_sku_code_e9150eb0_like', 'sku_code', postgresql_ops={'sku_code': 'varchar_pattern_ops'}
        ),
        Index('product_ean_28da65a0_like', 'ean', postgresql_ops={'ean': 'varchar_pattern_ops'}),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sku_code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    active_ingredient: Mapped[str] = mapped_column(String(200))
    concentration: Mapped[str] = mapped_column(String(100))
    presentation: Mapped[str] = mapped_column(String(200))
    manufacturer: Mapped[str] = mapped_column(String(200))
    anvisa_registration: Mapped[str] = mapped_column(String(32))
    ean: Mapped[str] = mapped_column(String(13), unique=True)
    label_classification: Mapped[str] = mapped_column(String(8), doc='A LabelClassification value.')
    product_type: Mapped[str] = mapped_column(String(16), doc='A ProductType value.')
    continuous_use: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)


class PmcEntry(TimestampedMixin, Base):
    """Maximum consumer price (PMC) for one product in one state over an effective period.

    Periods are half-open: `effective_from <= date < effective_to`; an empty `effective_to`
    means open-ended. Study data must name its source.
    """

    __tablename__ = 'pmc_entry'
    __table_args__ = (
        CheckConstraint('max_price_cents >= 0'),
        CheckConstraint('max_price_cents > 0', name='catalog_pmc_price_positive'),
        CheckConstraint(
            'effective_to IS NULL OR effective_to > effective_from', name='catalog_pmc_period_valid'
        ),
        Index('catalog_pmc_lookup_idx', 'product_id', 'state', 'effective_from'),
        Index('pmc_entry_product_id_3954dfac', 'product_id'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            f'{SCHEMA}.product.id',
            name='pmc_entry_product_id_3954dfac_fk_product_id',
            deferrable=True,
            initially='DEFERRED',
        )
    )
    state: Mapped[str] = mapped_column(String(2), doc='A BrazilianState (UF) value.')
    max_price_cents: Mapped[int]
    source: Mapped[str] = mapped_column(String(200))
    effective_from: Mapped[date]
    effective_to: Mapped[date | None]
