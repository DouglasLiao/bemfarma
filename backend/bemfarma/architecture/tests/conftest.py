"""Fixtures that build a synthetic repository around the real backend sources."""

from pathlib import Path

import pytest

from bemfarma.architecture.tests.constants import (
    CATALOG_API,
    COMPOSE_YAML,
    DIAGRAM_PAGE,
    HOME_PAGE,
    PACKAGE_JSON,
)


@pytest.fixture
def repo_root(tmp_path: Path) -> Path:
    """compose.yaml and frontend files are synthetic; Python sources come from the backend itself."""
    root = tmp_path / 'repo'
    (root / 'backend').mkdir(parents=True)
    (root / 'compose.yaml').write_text(COMPOSE_YAML, encoding='utf-8')
    app_dir = root / 'frontend' / 'src' / 'app'
    (app_dir / 'docs-diagram').mkdir(parents=True)
    (app_dir / 'page.tsx').write_text(HOME_PAGE, encoding='utf-8')
    (app_dir / 'docs-diagram' / 'page.tsx').write_text(DIAGRAM_PAGE, encoding='utf-8')
    features = root / 'frontend' / 'src' / 'features'
    (features / 'architecture').mkdir(parents=True)
    (features / 'architecture' / 'index.ts').write_text('export {}\n', encoding='utf-8')
    (features / 'catalog' / 'api').mkdir(parents=True)
    (features / 'catalog' / 'api' / 'products.ts').write_text(CATALOG_API, encoding='utf-8')
    (features / 'cart').mkdir()
    (features / 'cart' / '.gitkeep').write_text('', encoding='utf-8')
    (root / 'frontend' / 'package.json').write_text(PACKAGE_JSON, encoding='utf-8')
    return root
