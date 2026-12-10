"""Synthetic values for architecture graph tests."""

STAFF_EMAIL = 'staff@example.test'
CUSTOMER_EMAIL = 'customer@example.test'
TEST_PASSWORD = 'synthetic-password-123'
FAKE_SECRET = 'synthetic-secret-value-42'

DATA_URL = '/docs-diagram/data.json'
METADATA_URL = '/docs-diagram/metadata'

CATALOG_LIST_PATH = '/api/v1/catalog/products/'
CATALOG_DETAIL_PATH = '/api/v1/catalog/products/<uuid:product_id>/'

COMPOSE_YAML = """\
x-backend: &backend
  build:
    context: ./backend
  depends_on:
    postgres:
      condition: service_healthy
    redis:
      condition: service_healthy
    kafka:
      condition: service_healthy

services:
  backend:
    <<: *backend
  worker:
    <<: *backend
    command: ["celery", "-A", "config", "worker", "--loglevel=INFO"]
  beat:
    <<: *backend
    command: ["celery", "-A", "config", "beat", "--loglevel=INFO"]
  frontend:
    build:
      context: ./frontend
    environment:
      SHOULD_NOT_LEAK: do-not-publish-this
  postgres:
    image: postgres:18-bookworm
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
  redis:
    image: redis:8-bookworm
  kafka:
    image: apache/kafka:4.1.1
"""

PACKAGE_JSON = """\
{"dependencies": {"next": "16.5.1", "react": "19.3.1", "@xyflow/react": "13.1.0"},
 "devDependencies": {"typescript": "6.0.3"}}
"""

HOME_PAGE = 'export default function HomePage() {\n  return null\n}\n'
DIAGRAM_PAGE = (
    "import { ArchitectureExplorer } from '@/features/architecture'\n\n"
    'export default function Page() {\n  return <ArchitectureExplorer />\n}\n'
)
CATALOG_API = "export const PRODUCTS_PATH = '/api/v1/catalog/products/'\n"
