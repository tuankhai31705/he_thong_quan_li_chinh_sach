from django.urls import path

from . import views

app_name = "policies"

urlpatterns = [
    path("policies/", views.PolicyListView.as_view(), name="list"),
    path("policies/new/", views.PolicyCreateView.as_view(), name="create"),
    path("policies/categories/", views.CategoryListView.as_view(), name="category_list"),
    path("policies/categories/new/", views.CategoryFormView.as_view(), name="category_create"),
    path("policies/categories/<int:pk>/edit/", views.CategoryFormView.as_view(), name="category_update"),
    path("policies/categories/<int:pk>/status/", views.CategoryStatusView.as_view(), name="category_status"),
    path("policies/<int:pk>/", views.PolicyDetailView.as_view(), name="detail"),
    path("policies/<int:pk>/new-version/", views.NewVersionView.as_view(), name="new_version"),
    path("policies/<int:pk>/compare/", views.CompareView.as_view(), name="compare"),
    path("policies/<int:pk>/metadata/", views.PolicyMetadataView.as_view(), name="metadata"),
    path("versions/<int:pk>/", views.VersionDetailView.as_view(), name="version_detail"),
    path("versions/<int:pk>/edit/", views.VersionEditView.as_view(), name="version_edit"),
    path("versions/<int:pk>/attachments/", views.AttachmentUploadView.as_view(), name="attachment_upload"),
    path(
        "attachments/<int:pk>/download/", views.AttachmentDownloadView.as_view(), name="attachment_download"
    ),
    path("attachments/<int:pk>/remove/", views.AttachmentRemoveView.as_view(), name="attachment_remove"),
    path("markdown/preview/", views.MarkdownPreviewView.as_view(), name="markdown_preview"),
]
