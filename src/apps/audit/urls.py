from django.urls import path

from . import views

app_name = "audit"

urlpatterns = [
    path("audit/", views.LogListView.as_view(), name="log_list"),
    path("audit/export/", views.ExportView.as_view(), name="export"),
    path("audit/verify/", views.VerifyView.as_view(), name="verify"),
    path("audit/<int:pk>/", views.LogDetailView.as_view(), name="log_detail"),
]
