from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("accounts/login/", views.LoginView.as_view(), name="login"),
    path("accounts/logout/", views.LogoutView.as_view(), name="logout"),
    path("accounts/password/", views.PasswordChangeView.as_view(), name="password_change"),
    path("accounts/profile/", views.ProfileView.as_view(), name="profile"),
    path("admin-panel/users/", views.UserListView.as_view(), name="user_list"),
    path("admin-panel/users/new/", views.UserCreateView.as_view(), name="user_create"),
    path("admin-panel/users/<int:pk>/", views.UserDetailView.as_view(), name="user_detail"),
    path("admin-panel/users/<int:pk>/edit/", views.UserUpdateView.as_view(), name="user_update"),
    path("admin-panel/users/<int:pk>/roles/", views.UserRolesView.as_view(), name="user_roles"),
    path(
        "admin-panel/users/<int:pk>/reset-password/",
        views.UserResetPasswordView.as_view(),
        name="user_reset_password",
    ),
    path("admin-panel/users/<int:pk>/<slug:action>/", views.UserActionView.as_view(), name="user_action"),
    path("admin-panel/departments/", views.DepartmentListView.as_view(), name="department_list"),
    path("admin-panel/departments/new/", views.DepartmentFormView.as_view(), name="department_create"),
    path(
        "admin-panel/departments/<int:pk>/edit/", views.DepartmentFormView.as_view(), name="department_update"
    ),
    path(
        "admin-panel/departments/<int:pk>/status/",
        views.DepartmentStatusView.as_view(),
        name="department_status",
    ),
    path("admin-panel/roles/", views.RoleListView.as_view(), name="role_list"),
    path("admin-panel/roles/<int:pk>/", views.RoleDetailView.as_view(), name="role_detail"),
]
