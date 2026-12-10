from django.urls import URLPattern, URLResolver, path

from bemfarma.architecture.api.views import ArchitectureGraphView, ArchitectureMetadataView

app_name = 'docs_diagram'

urlpatterns: list[URLPattern | URLResolver] = [
    path('data.json', ArchitectureGraphView.as_view(), name='data'),
    path('metadata', ArchitectureMetadataView.as_view(), name='metadata'),
]
