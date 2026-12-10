"""Operational commands: `python -m config.cli <command>` (replaces Django management commands).

- `ensure-kafka-topics`: create the topics of every declared event contract (idempotent).
- `create-staff-user --email ... --full-name ...`: create a staff account for the staff tools;
  the password is read from `STAFF_PASSWORD` or prompted for.
- `build-architecture-graph [--check]`: regenerate (or verify) the /docs-diagram graph.
"""

import argparse
import getpass
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from bemfarma.architecture.constants import REGENERATE_HINT
from bemfarma.architecture.generator import generate_graph, render_graph
from bemfarma.architecture.sources import RepositoryLayoutError
from bemfarma.architecture.validation import GraphValidationError
from bemfarma.modules.accounts.services import AccountsError, WeakPasswordError, create_staff_user
from bemfarma.platform.database import create_database_engine, create_session_factory
from bemfarma.platform.logging import configure_logging
from bemfarma.platform.messaging.constants import DEAD_LETTER_SUFFIX
from bemfarma.platform.messaging.contracts import topic_for
from bemfarma.platform.messaging.kafka import ensure_topics
from config.constants import FRAMEWORK_LOGGERS, MESSAGING_EVENT_CONTRACTS
from config.environment import BACKEND_DIR, get_settings

logger = logging.getLogger('bemfarma.cli')

STAFF_PASSWORD_VARIABLE = 'STAFF_PASSWORD'  # noqa: S105 - the name of a variable, not a secret


class CommandError(Exception):
    """A command failed for a reason the operator can fix; printed without a traceback."""


def ensure_kafka_topics(arguments: argparse.Namespace) -> str:
    settings = get_settings()
    topics = sorted(
        {
            name
            for event_type, version in MESSAGING_EVENT_CONTRACTS
            for name in (
                topic_for(event_type, version),
                f'{topic_for(event_type, version)}{DEAD_LETTER_SUFFIX}',
            )
        }
    )
    created = ensure_topics(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        topics=topics,
        partitions=settings.kafka_topic_partitions,
        replication_factor=settings.kafka_replication_factor,
    )
    return f'{len(created)} created, {len(topics) - len(created)} already present.'


def create_staff(arguments: argparse.Namespace) -> str:
    password = os.environ.get(STAFF_PASSWORD_VARIABLE) or getpass.getpass('Password: ')
    engine = create_database_engine(get_settings().database_url)
    try:
        with create_session_factory(engine)() as session:
            staff = create_staff_user(
                session, email=str(arguments.email), password=password, full_name=str(arguments.full_name)
            )
    except WeakPasswordError as error:
        raise CommandError(' '.join(error.reasons)) from error
    except AccountsError as error:
        raise CommandError(str(error)) from error
    finally:
        engine.dispose()
    return f'Created staff user {staff.id}.'


def build_architecture_graph(arguments: argparse.Namespace) -> str:
    repo_root = Path(arguments.repo_root)
    output = Path(arguments.output)
    try:
        graph = generate_graph(repo_root=repo_root, backend_dir=BACKEND_DIR)
    except (RepositoryLayoutError, GraphValidationError) as error:
        raise CommandError(str(error)) from error
    rendered = render_graph(graph)
    if arguments.check:
        current = output.read_text(encoding='utf-8') if output.is_file() else ''
        if current != rendered:
            raise CommandError(f'{output.name} is out of date with the code. {REGENERATE_HINT}')
        return f'{output.name} is up to date.'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(rendered, encoding='utf-8')
    return f'Wrote {output.name}.'


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='python -m config.cli', description='BemFarma operational commands.'
    )
    commands = parser.add_subparsers(dest='command', required=True)

    kafka = commands.add_parser('ensure-kafka-topics', help='Create the Kafka topics of the event contracts.')
    kafka.set_defaults(handler=ensure_kafka_topics)

    staff = commands.add_parser(
        'create-staff-user', help='Create a staff account (password from STAFF_PASSWORD).'
    )
    staff.add_argument('--email', required=True)
    staff.add_argument('--full-name', required=True)
    staff.set_defaults(handler=create_staff)

    graph = commands.add_parser('build-architecture-graph', help='Regenerate the /docs-diagram graph.')
    graph.add_argument(
        '--repo-root',
        type=Path,
        default=BACKEND_DIR.parent,
        help='Repository root (make docs-diagram mounts it read-only at /repo).',
    )
    graph.add_argument('--output', type=Path, default=get_settings().docs_diagram_data_path)
    graph.add_argument('--check', action='store_true', help='Compare instead of writing.')
    graph.set_defaults(handler=build_architecture_graph)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    configure_logging(get_settings().log_level, FRAMEWORK_LOGGERS)
    arguments = build_parser().parse_args(argv)
    try:
        message = arguments.handler(arguments)
    except CommandError as error:
        sys.stderr.write(f'{error}\n')
        return 1
    sys.stdout.write(f'{message}\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
