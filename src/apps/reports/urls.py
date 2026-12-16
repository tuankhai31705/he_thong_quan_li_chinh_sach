from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("api/v1/dashboard/summary", views.SummaryApi.as_view(), name="api_summary"),
    path("api/v1/dashboard/charts/<str:chart>", views.ChartApi.as_view(), name="api_chart"),
    path("reports/", views.ReportIndexView.as_view(), name="index"),
    path("reports/<str:report>/", views.ReportView.as_view(), name="report"),
    path("reports/<str:report>/export.<str:fmt>", views.ReportExportView.as_view(), name="export"),
]
