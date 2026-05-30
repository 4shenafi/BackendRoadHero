"""
Services app URL routes.
"""

from django.urls import path
from apps.services import views

app_name = "services"

urlpatterns = [
    # Service categories
    path("categories/", views.ServiceCategoryListView.as_view(), name="categories"),
    # Service requests — Driver
    path("requests/", views.ServiceRequestListCreateView.as_view(), name="request-list-create"),
    path("requests/<int:pk>/", views.ServiceRequestDetailView.as_view(), name="request-detail"),
    path("requests/<int:pk>/cancel/", views.CancelRequestView.as_view(), name="request-cancel"),
    path("requests/<int:pk>/resubmit/", views.ResubmitRequestView.as_view(), name="request-resubmit"),
    path("requests/<int:pk>/review/", views.ReviewCreateView.as_view(), name="request-review"),
    # Service requests — Provider
    path("incoming/", views.IncomingRequestsView.as_view(), name="incoming-requests"),
    path("requests/<int:pk>/accept/", views.AcceptRequestView.as_view(), name="request-accept"),
    path("requests/<int:pk>/reject/", views.RejectRequestView.as_view(), name="request-reject"),
    path("requests/<int:pk>/status/", views.UpdateRequestStatusView.as_view(), name="request-status"),
    # Nearby providers
    path("nearby-providers/", views.NearbyProvidersView.as_view(), name="nearby-providers"),
    # Appointments
    path("appointments/", views.AppointmentListCreateView.as_view(), name="appointment-list-create"),
    path("appointments/<int:pk>/", views.AppointmentDetailView.as_view(), name="appointment-detail"),
    path("appointments/<int:pk>/confirm/", views.ConfirmAppointmentView.as_view(), name="appointment-confirm"),
    path("appointments/<int:pk>/reject/", views.RejectAppointmentView.as_view(), name="appointment-reject"),
    # Favorites
    path("favorites/", views.FavoriteListCreateView.as_view(), name="favorite-list-create"),
    path("favorites/<int:pk>/", views.FavoriteDeleteView.as_view(), name="favorite-delete"),
    # Common issue prices
    path("prices/", views.CommonIssuePriceListCreateView.as_view(), name="price-list-create"),
    path("prices/<int:pk>/", views.CommonIssuePriceUpdateDeleteView.as_view(), name="price-update-delete"),
]
