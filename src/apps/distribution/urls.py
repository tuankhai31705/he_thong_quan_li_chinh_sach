from django.urls import path

from . import views

app_name = "distribution"

urlpatterns = [
    path("distribution/publish/", views.PublishQueueView.as_view(), name="publish_queue"),
    path("versions/<int:pk>/publish/", views.PublishView.as_view(), name="publish"),
    path("distribution/<int:pk>/", views.PublicationDetailView.as_view(), name="publication_detail"),
    path(
        "distribution/<int:pk>/<slug:action>/",
        views.PublicationActionView.as_view(),
        name="publication_action",
    ),
    path("me/policies/", views.MyPoliciesView.as_view(), name="my_policies"),
    path("me/policies/<int:pk>/", views.MyPolicyDetailView.as_view(), name="my_policy_detail"),
    path("me/policies/<int:pk>/acknowledge/", views.AcknowledgeView.as_view(), name="acknowledge"),
    path("me/acknowledgements/", views.MyAcknowledgementsView.as_view(), name="my_acknowledgements"),
]
