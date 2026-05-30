from django.urls import path
from apps.provider import views
app_name = "provider_onboarding"
urlpatterns = [
    path("business", views.OnboardingBusinessView.as_view(), name="business"),
    path("location", views.OnboardingLocationView.as_view(), name="location"),
    path("submit-verification", views.OnboardingSubmitVerificationView.as_view(), name="submit-verification"),
]
