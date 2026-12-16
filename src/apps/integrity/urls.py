from django.urls import path

from . import views

app_name = "integrity"

urlpatterns = [
    path("integrity/", views.IntegrityOverviewView.as_view(), name="overview"),
    path("integrity/run/", views.RunAllView.as_view(), name="run_all"),
    path("versions/<int:pk>/verify/", views.VerifyVersionView.as_view(), name="verify_version"),
]
