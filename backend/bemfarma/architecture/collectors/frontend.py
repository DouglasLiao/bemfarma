"""Next.js App Router pages, feature folders, and backend paths referenced by feature API code."""

from pathlib import Path

from bemfarma.architecture.constants import (
    FRONTEND_APP_DIR,
    FRONTEND_FEATURE_IMPORT_PATTERN,
    FRONTEND_FEATURES_DIR,
    FRONTEND_GROUP,
    FRONTEND_PAGE_FILE,
    FRONTEND_PATH_LITERAL_PATTERN,
    FRONTEND_PLACEHOLDER_FILES,
    FRONTEND_SOURCE_SUFFIXES,
    Confidence,
    EdgeType,
    GroupKind,
    ImplementationStatus,
    Layer,
    NodeType,
)
from bemfarma.architecture.discovery import Discovery, frontend_feature_id, page_id
from bemfarma.architecture.schema import Edge, Group, JsonValue, Node

FEATURE_API_DIR = 'api'
ROUTE_GROUP_PREFIX = '('
PRIVATE_FOLDER_PREFIX = '_'


def _route_for(page: Path, app_dir: Path) -> str:
    segments = [
        part for part in page.parent.relative_to(app_dir).parts if not part.startswith(ROUTE_GROUP_PREFIX)
    ]
    return '/' + '/'.join(segments)


def _route_key(path: str) -> str:
    """Match frontend paths with or without the trailing slash that Next.js removes."""
    return path.rstrip('/') or '/'


def _source_files(directory: Path) -> list[Path]:
    return sorted(
        path for path in directory.rglob('*') if path.is_file() and path.suffix in FRONTEND_SOURCE_SUFFIXES
    )


class FrontendCollector:
    def __init__(self, discovery: Discovery) -> None:
        self.discovery = discovery

    def collect(self) -> None:
        repo_root = self.discovery.locator.repo_root
        self.discovery.builder.add_group(
            Group(
                id=FRONTEND_GROUP,
                label='frontend',
                kind=GroupKind.FRONTEND,
                status=ImplementationStatus.IMPLEMENTED,
            )
        )
        features_dir = repo_root / FRONTEND_FEATURES_DIR
        features = (
            sorted(path for path in features_dir.iterdir() if path.is_dir()) if features_dir.is_dir() else []
        )
        for feature in features:
            self._add_feature(feature)
        app_dir = repo_root / FRONTEND_APP_DIR
        for page in sorted(app_dir.rglob(FRONTEND_PAGE_FILE)):
            if has_private_segment(page.relative_to(app_dir).parts):
                continue
            self._add_page(page, _route_for(page, app_dir))

    def _add_feature(self, feature: Path) -> None:
        locator = self.discovery.locator
        files = [
            path
            for path in feature.rglob('*')
            if path.is_file() and path.name not in FRONTEND_PLACEHOLDER_FILES
        ]
        status = ImplementationStatus.IMPLEMENTED if files else ImplementationStatus.SCAFFOLD
        node_id = frontend_feature_id(feature.name)
        self.discovery.builder.add_node(
            Node(
                id=node_id,
                type=NodeType.MODULE,
                layer=Layer.FRONTEND,
                label=f'features/{feature.name}',
                group=FRONTEND_GROUP,
                description=None,
                confidence=Confidence.VERIFIED,
                source=None,
                metadata={
                    'directory': locator.repo_relative(feature),
                    'status': status.value,
                    'files': len(files),
                },
            )
        )
        api_dir = feature / FEATURE_API_DIR
        if not api_dir.is_dir():
            return
        endpoints_by_path: dict[str, list[str]] = {}
        for node in self.discovery.builder.nodes():
            if node.type == NodeType.ENDPOINT and node.path:
                endpoints_by_path.setdefault(_route_key(node.path), []).append(node.id)
        for path in _source_files(api_dir):
            text = path.read_text(encoding='utf-8')
            for match in FRONTEND_PATH_LITERAL_PATTERN.finditer(text):
                for endpoint in sorted(endpoints_by_path.get(_route_key(match.group(1)), [])):
                    line = text.count('\n', 0, match.start()) + 1
                    self.discovery.builder.add_edge(
                        Edge(
                            source=node_id,
                            target=endpoint,
                            type=EdgeType.CALLS,
                            label='fetch',
                            confidence=Confidence.VERIFIED,
                            evidence=locator.repo_ref(path, line),
                        )
                    )

    def _add_page(self, page: Path, route: str) -> None:
        locator = self.discovery.locator
        text = page.read_text(encoding='utf-8')
        features: list[JsonValue] = sorted(
            {match.group(1) for match in FRONTEND_FEATURE_IMPORT_PATTERN.finditer(text)}
        )
        node_id = page_id(route)
        self.discovery.builder.add_node(
            Node(
                id=node_id,
                type=NodeType.PAGE,
                layer=Layer.FRONTEND,
                label=route,
                group=FRONTEND_GROUP,
                description=None,
                path=route,
                confidence=Confidence.VERIFIED,
                source=locator.repo_ref(page),
                metadata={'router': 'next-app-router', 'features': features},
            )
        )
        for feature in features:
            self.discovery.builder.add_edge(
                Edge(
                    source=node_id,
                    target=frontend_feature_id(str(feature)),
                    type=EdgeType.IMPORTS,
                    confidence=Confidence.VERIFIED,
                    evidence=locator.repo_ref(page),
                )
            )


def has_private_segment(parts: tuple[str, ...]) -> bool:
    for part in parts:
        if part.startswith(PRIVATE_FOLDER_PREFIX):
            return True
    return False
