"""Root URL configuration. Each bounded context mounts its own HTTP adapter under /api/v1/."""

from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path

API_PREFIX = 'api/v1/'

urlpatterns: list[URLPattern | URLResolver] = [
    path('admin/', admin.site.urls),
    # Architecture explorer data (ADR 0014); the page itself is served by the Next.js frontend.
    path('docs-diagram/', include('bemfarma.architecture.api.urls')),
    path(f'{API_PREFIX}accounts/', include('bemfarma.modules.accounts.api.urls')),
    path(f'{API_PREFIX}catalog/', include('bemfarma.modules.catalog.api.urls')),
    path(f'{API_PREFIX}inventory/', include('bemfarma.modules.inventory.api.urls')),
    path(f'{API_PREFIX}pricing/', include('bemfarma.modules.pricing.api.urls')),
    path(f'{API_PREFIX}ordering/', include('bemfarma.modules.ordering.api.urls')),
    path(f'{API_PREFIX}prescriptions/', include('bemfarma.modules.prescriptions.api.urls')),
    path(f'{API_PREFIX}payments/', include('bemfarma.modules.payments.api.urls')),
    path(f'{API_PREFIX}fulfillment/', include('bemfarma.modules.fulfillment.api.urls')),
    path(f'{API_PREFIX}compliance/', include('bemfarma.modules.compliance.api.urls')),
    path(f'{API_PREFIX}notifications/', include('bemfarma.modules.notifications.api.urls')),
]
