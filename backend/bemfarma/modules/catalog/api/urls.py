from django.urls import URLPattern, URLResolver, path

from bemfarma.modules.catalog.api.views import ProductDetailView, ProductListView

app_name = 'catalog'

urlpatterns: list[URLPattern | URLResolver] = [
    path('products/', ProductListView.as_view(), name='product-list'),
    path('products/<uuid:product_id>/', ProductDetailView.as_view(), name='product-detail'),
]
