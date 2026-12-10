from django.urls import URLPattern, URLResolver, path

from bemfarma.modules.accounts.api.views import (
    AddressListView,
    LoginView,
    LogoutView,
    ProfileView,
    RefreshView,
    RegisterView,
)

app_name = 'accounts'

urlpatterns: list[URLPattern | URLResolver] = [
    path('register/', RegisterView.as_view(), name='register'),
    path('auth/login/', LoginView.as_view(), name='login'),
    path('auth/refresh/', RefreshView.as_view(), name='refresh'),
    path('auth/logout/', LogoutView.as_view(), name='logout'),
    path('me/', ProfileView.as_view(), name='profile'),
    path('me/addresses/', AddressListView.as_view(), name='address-list'),
]
