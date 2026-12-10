from pathlib import Path

ALEMBIC_CONFIG_PATH = str(Path(__file__).resolve().parents[2] / 'alembic.ini')
ALEMBIC_DATABASE_SUFFIX = '_alembic'
ADOPTION_DATABASE = 'test_adoption_bemfarma'
