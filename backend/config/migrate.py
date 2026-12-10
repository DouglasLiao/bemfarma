"""Apply the Alembic revisions of every context that Alembic owns (ADR 0015).

`python -m config.migrate` runs after `manage.py migrate` during the migration to FastAPI.
A database whose schema Django created before a context was ported is adopted once: the context's
baseline revision, verified identical to the Django schema, is stamped instead of applied.
"""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import URL, inspect

from bemfarma.platform.database import create_database_engine
from bemfarma.platform.logging import configure_logging
from config.constants import ALEMBIC_CONFIG_FILE, ALEMBIC_OWNED_BRANCHES, FRAMEWORK_LOGGERS
from config.environment import get_settings

logger = logging.getLogger('bemfarma.migrate')

BACKEND_DIR = Path(__file__).resolve().parent.parent


def alembic_config(database_url: URL) -> Config:
    config = Config(str(BACKEND_DIR / ALEMBIC_CONFIG_FILE))
    config.attributes['database_url'] = database_url
    return config


def baseline_revision(script: ScriptDirectory, branch: str) -> str:
    for revision in script.walk_revisions():
        if branch in revision.branch_labels and revision.down_revision is None:
            return revision.revision
    raise LookupError(f'No baseline revision labelled {branch!r}.')


def migrate(database_url: URL, branches: tuple[str, ...] = ALEMBIC_OWNED_BRANCHES) -> None:
    config = alembic_config(database_url)
    script = ScriptDirectory.from_config(config)
    engine = create_database_engine(database_url)
    try:
        with engine.connect() as connection:
            heads = MigrationContext.configure(connection).get_current_heads()
            applied = {
                revision.revision for head in heads for revision in script.iterate_revisions(head, 'base')
            }
            existing_schemas = set(inspect(connection).get_schema_names())
            populated = {
                branch
                for branch in branches
                if branch in existing_schemas and inspect(connection).get_table_names(schema=branch)
            }
    finally:
        engine.dispose()

    for branch in branches:
        baseline = baseline_revision(script, branch)
        if baseline not in applied and branch in populated:
            command.stamp(config, baseline)
            logger.info('migrate.baseline_adopted', extra={'branch': branch, 'revision': baseline})
        command.upgrade(config, f'{branch}@head')
        logger.info('migrate.branch_upgraded', extra={'branch': branch})


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, FRAMEWORK_LOGGERS)
    migrate(settings.database_url)


if __name__ == '__main__':
    main()
