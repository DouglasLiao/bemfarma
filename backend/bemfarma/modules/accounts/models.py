"""Private persistence models of the accounts context.

Tables live in the `accounts` PostgreSQL schema. Other contexts reference users and
addresses only through UUID soft links (ADR 0013).
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from bemfarma.modules.accounts.constants import SCHEMA
from bemfarma.platform.persistence import Base, TimestampedMixin


class User(TimestampedMixin, Base):
    """Authenticated person: customers and store staff. Login is by email.

    Until explicit roles exist, `is_staff` grants the staff tools (such as /docs-diagram).
    """

    __tablename__ = 'user'
    __table_args__ = (
        Index('accounts_user_cpf_uq', 'cpf', unique=True, postgresql_where=text("NOT (cpf = '')")),
        Index('user_email_54dc62b2_like', 'email', postgresql_ops={'email': 'varchar_pattern_ops'}),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password: Mapped[str] = mapped_column(String(128), doc='Argon2 hash (or a legacy Django PBKDF2 hash).')
    last_login: Mapped[datetime | None]
    full_name: Mapped[str] = mapped_column(String(150))
    cpf: Mapped[str] = mapped_column(String(11), doc='Digits only; empty for staff. Sensitive data.')
    is_active: Mapped[bool] = mapped_column(default=True)
    is_staff: Mapped[bool] = mapped_column(default=False)
    is_superuser: Mapped[bool] = mapped_column(default=False)


class Address(TimestampedMixin, Base):
    __tablename__ = 'address'
    __table_args__ = (
        Index('accounts_address_one_default_uq', 'user_id', unique=True, postgresql_where=text('is_default')),
        Index('address_user_id_c030de7d', 'user_id'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            f'{SCHEMA}.user.id',
            name='address_user_id_c030de7d_fk_user_id',
            deferrable=True,
            initially='DEFERRED',
        )
    )
    recipient_name: Mapped[str] = mapped_column(String(150))
    postal_code: Mapped[str] = mapped_column(String(8), doc='CEP, digits only.')
    street: Mapped[str] = mapped_column(String(200))
    number: Mapped[str] = mapped_column(String(20))
    complement: Mapped[str] = mapped_column(String(100), default='')
    district: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(2), doc='A BrazilianState (UF) value.')
    is_default: Mapped[bool] = mapped_column(default=False)


class RefreshToken(TimestampedMixin, Base):
    """Server-side state of one issued refresh token (its `jti`).

    Tokens rotate: each refresh revokes the presented token and issues a new one in the same
    family. Presenting a revoked token while the family still has an unrevoked successor is reuse
    (the token leaked), so the whole family is revoked. A token whose family logout already
    revoked is merely invalid.
    """

    __tablename__ = 'refresh_token'
    __table_args__ = (
        Index('accounts_refresh_family_idx', 'family_id'),
        Index('refresh_token_user_id_1d7a63ac', 'user_id'),
        {'schema': SCHEMA},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, doc="The token's `jti` claim.")
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            f'{SCHEMA}.user.id',
            name='refresh_token_user_id_1d7a63ac_fk_user_id',
            deferrable=True,
            initially='DEFERRED',
        )
    )
    family_id: Mapped[uuid.UUID]
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
