"""Engine options that keep personal data out of logs; building an engine does not connect."""

from sqlalchemy import URL

from bemfarma.platform.database import create_database_engine

SYNTHETIC_URL = URL.create('postgresql+psycopg', host='localhost', database='synthetic')


def test_engine_hides_bound_parameters() -> None:
    engine = create_database_engine(SYNTHETIC_URL)
    try:
        assert engine.hide_parameters is True
    finally:
        engine.dispose()
