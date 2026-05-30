from django.urls import path
from apps.provider import views
app_name = "provider_auth"
urlpatterns = [
    path("register", views.ProviderRegisterView.as_view(), name="register"),
    path("login", views.ProviderLoginView.as_view(), name="login"),
    path("tech/login", views.TechnicianLoginView.as_view(), name="tech-login"),
]
