"""Which database objects Alembic compares: only the context schemas (ADR 0013, ADR 0015)."""

from collections.abc import MutableMapping
from typing import Literal

from sqlalchemy.schema import SchemaItem

from config.constants import MIGRATED_SCHEMAS

NameKind = Literal[
    'schema', 'table', 'column', 'index', 'unique_constraint', 'foreign_key_constraint', 'check_constraint'
]
ParentNames = MutableMapping[Literal['schema_name', 'table_name', 'schema_qualified_table_name'], str | None]


def include_name(name: str | None, type_: NameKind, parent_names: ParentNames) -> bool:
    """Tables outside the context schemas (such as a legacy `public.django_*`) are ignored."""
    if type_ == 'schema':
        return name in MIGRATED_SCHEMAS
    return True


def include_object(
    item: SchemaItem, name: str | None, type_: str, reflected: bool, compare_to: SchemaItem | None
) -> bool:
    schema = getattr(item, 'schema', None)
    return type_ != 'table' or schema in MIGRATED_SCHEMAS
