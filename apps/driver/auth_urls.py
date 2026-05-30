"""
Authentication URL routes for the Driver App.
"""

from django.urls import path
from apps.driver import views

app_name = "driver_auth"

urlpatterns = [
    path("register", views.DriverRegisterView.as_view(), name="register"),
    path("verify-otp", views.DriverVerifyOTPView.as_view(), name="verify-otp"),
    path("login", views.DriverLoginView.as_view(), name="login"),
    path("logout", views.DriverLogoutView.as_view(), name="logout"),
    path("token/refresh/", views.DriverTokenRefreshView.as_view(), name="token-refresh"),
    path("forgot-password", views.DriverForgotPasswordView.as_view(), name="forgot-password"),
    path("reset-password", views.DriverResetPasswordView.as_view(), name="reset-password"),
]
