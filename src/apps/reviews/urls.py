from django.urls import path

from . import views

app_name = "reviews"

urlpatterns = [
    path("reviews/schedule/", views.ScheduleView.as_view(), name="schedule"),
    path("reviews/tasks/<int:pk>/", views.TaskDetailView.as_view(), name="task_detail"),
    path("reviews/tasks/<int:pk>/result/", views.TaskResultView.as_view(), name="task_result"),
    path("reviews/tasks/<int:pk>/cancel/", views.TaskCancelView.as_view(), name="task_cancel"),
    path("reviews/tasks/<int:pk>/new-version/", views.TaskNewVersionView.as_view(), name="task_new_version"),
    path("policies/<int:pk>/assign-review/", views.AssignTaskView.as_view(), name="assign"),
    path("versions/<int:pk>/withdraw/", views.WithdrawView.as_view(), name="withdraw"),
    path("reviews/withdrawals/", views.WithdrawalListView.as_view(), name="withdrawals"),
]
