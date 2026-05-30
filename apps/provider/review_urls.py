from django.urls import path
from apps.provider import views
app_name = "provider_reviews"
urlpatterns = [
    path("", views.ReviewListView.as_view(), name="review-list"),
    path("<int:pk>/reply", views.ReviewReplyView.as_view(), name="review-reply"),
    path("<int:pk>/resolve", views.ReviewResolveView.as_view(), name="review-resolve"),
]

