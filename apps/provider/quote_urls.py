from django.urls import path
from apps.provider import views
app_name = "provider_quotes"
urlpatterns = [
    path("<int:quote_id>", views.QuoteDetailView.as_view(), name="quote-detail"),
    path("<int:quote_id>/items", views.QuoteItemAddView.as_view(), name="quote-item-add"),
    path("<int:quote_id>/items/<int:item_id>", views.QuoteItemRemoveView.as_view(), name="quote-item-remove"),
    path("<int:quote_id>/submit", views.QuoteSubmitView.as_view(), name="quote-submit"),
    path("<int:quote_id>/approve", views.QuoteApproveView.as_view(), name="quote-approve"),
    path("<int:quote_id>/reject", views.QuoteRejectView.as_view(), name="quote-reject"),
]
