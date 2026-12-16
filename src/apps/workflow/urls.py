from django.urls import path

from . import views

app_name = "workflow"

urlpatterns = [
    path("workflow/reviews/", views.ReviewListView.as_view(), name="review_queue"),
    path("workflow/reviews/<int:pk>/", views.ReviewDetailView.as_view(), name="review_detail"),
    path("workflow/reviews/<int:pk>/<slug:action>/", views.ReviewActionView.as_view(), name="review_action"),
    path("workflow/approvals/", views.ApprovalListView.as_view(), name="approval_queue"),
    path("workflow/approvals/<int:pk>/", views.ApprovalDetailView.as_view(), name="approval_detail"),
    path(
        "workflow/approvals/<int:pk>/<slug:action>/",
        views.ApprovalActionView.as_view(),
        name="approval_action",
    ),
    path("versions/<int:pk>/workflow/<slug:slug>/", views.VersionTransitionView.as_view(), name="transition"),
]
