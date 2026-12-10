"""Regenerate (or check) the architecture graph served at /docs-diagram."""

from argparse import ArgumentParser
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from bemfarma.architecture.constants import REGENERATE_HINT
from bemfarma.architecture.generator import generate_graph, render_graph
from bemfarma.architecture.sources import RepositoryLayoutError
from bemfarma.architecture.validation import GraphValidationError


class Command(BaseCommand):
    help = 'Build the architecture graph from static analysis; with --check, fail if the file is stale.'

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            '--repo-root',
            type=Path,
            default=Path(settings.BASE_DIR).parent,
            help='Repository root (make docs-diagram mounts it read-only at /repo).',
        )
        parser.add_argument('--output', type=Path, default=Path(settings.DOCS_DIAGRAM_DATA_PATH))
        parser.add_argument('--check', action='store_true', help='Compare instead of writing.')

    def handle(self, *args: str, **options: Path | bool) -> None:
        repo_root = options['repo_root']
        output = options['output']
        if not isinstance(repo_root, Path) or not isinstance(output, Path):
            raise CommandError('--repo-root and --output must be paths.')
        try:
            graph = generate_graph(repo_root=repo_root, backend_dir=Path(settings.BASE_DIR))
        except (RepositoryLayoutError, GraphValidationError) as error:
            raise CommandError(str(error)) from error
        rendered = render_graph(graph)
        if options['check']:
            current = output.read_text(encoding='utf-8') if output.is_file() else ''
            if current != rendered:
                raise CommandError(f'{output.name} is out of date with the code. {REGENERATE_HINT}')
            self.stdout.write(f'{output.name} is up to date.')
            return
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding='utf-8')
        self.stdout.write(f'Wrote {output.name}.')
