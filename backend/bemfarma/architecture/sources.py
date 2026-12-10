"""Maps files and Python modules to repository-relative paths, never absolute ones."""

from pathlib import Path

from bemfarma.architecture.constants import BACKEND_DIR, REQUIRED_REPOSITORY_ENTRIES
from bemfarma.architecture.schema import SourceRef


class RepositoryLayoutError(ValueError):
    """The repository root does not look like this repository, so discovery would be incomplete."""


class SourceLocator:
    """Resolves paths for the backend (where the generator runs) and the rest of the repository.

    Inside the backend container the backend lives at /app and the read-only repository at /repo,
    so Python files are located through the backend directory and reported as `backend/...`.
    """

    def __init__(self, *, repo_root: Path, backend_dir: Path) -> None:
        self.repo_root = repo_root.resolve()
        self.backend_dir = backend_dir.resolve()

    def require_layout(self) -> None:
        missing = [entry for entry in REQUIRED_REPOSITORY_ENTRIES if not (self.repo_root / entry).exists()]
        if missing:
            raise RepositoryLayoutError(
                f'Repository root {self.repo_root.name!r} is missing {", ".join(missing)}. '
                'Pass the repository root with --repo-root (make docs-diagram mounts it at /repo).'
            )

    def module_file(self, module_name: str) -> Path | None:
        base = self.backend_dir.joinpath(*module_name.split('.'))
        for candidate in (base.with_suffix('.py'), base / '__init__.py'):
            if candidate.is_file():
                return candidate
        return None

    def backend_relative(self, path: Path) -> str:
        relative = path.resolve().relative_to(self.backend_dir)
        return f'{BACKEND_DIR}/{relative.as_posix()}'

    def repo_relative(self, path: Path) -> str:
        return path.resolve().relative_to(self.repo_root).as_posix()

    def backend_ref(self, path: Path, line: int | None = None, symbol: str | None = None) -> SourceRef:
        return SourceRef(file=self.backend_relative(path), line=line, symbol=symbol)

    def repo_ref(self, path: Path, line: int | None = None, symbol: str | None = None) -> SourceRef:
        return SourceRef(file=self.repo_relative(path), line=line, symbol=symbol)

    def exists(self, relative_file: str) -> bool:
        if relative_file.startswith('/') or '..' in relative_file.split('/'):
            return False
        prefix = f'{BACKEND_DIR}/'
        if relative_file.startswith(prefix):
            return (self.backend_dir / relative_file.removeprefix(prefix)).is_file()
        return (self.repo_root / relative_file).is_file()
