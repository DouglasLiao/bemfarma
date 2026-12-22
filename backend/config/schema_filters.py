"""Which database objects Alembic compares: only the context schemas (ADR 0013, ADR 0015)."""

from collections.abc import Callable, MutableMapping
from typing import Literal

from sqlalchemy.schema import SchemaItem

from config.constants import MIGRATED_SCHEMAS

NameKind = Literal[
    'schema', 'table', 'column', 'index', 'unique_constraint', 'foreign_key_constraint', 'check_constraint'
]
ParentNames = MutableMapping[Literal['schema_name', 'table_name', 'schema_qualified_table_name'], str | None]
IncludeName = Callable[[str | None, NameKind, ParentNames], bool]
IncludeObject = Callable[[SchemaItem, str | None, str, bool, SchemaItem | None], bool]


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


def branch_filters(branch: str) -> tuple[IncludeName, IncludeObject]:
    """Filters that limit autogenerate to one branch's schema, so a revision never carries other
    contexts' changes (ADR 0013). Each branch label names the schema it migrates."""
    if branch not in MIGRATED_SCHEMAS:
        known = ', '.join(sorted(MIGRATED_SCHEMAS))
        raise ValueError(f'Unknown Alembic branch {branch!r}; expected one of: {known}.')

    def include_branch_name(name: str | None, type_: NameKind, parent_names: ParentNames) -> bool:
        if type_ == 'schema':
            return name == branch
        return True

    def include_branch_object(
        item: SchemaItem, name: str | None, type_: str, reflected: bool, compare_to: SchemaItem | None
    ) -> bool:
        schema = getattr(item, 'schema', None)
        return type_ != 'table' or schema == branch

    return include_branch_name, include_branch_object
