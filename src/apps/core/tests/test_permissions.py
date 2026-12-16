import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.test import RequestFactory
from django.views import View

from apps.core.permissions import PermissionRequiredMixin, access_is_declared, permission_required_view


@permission_required_view("accounts.view_user")
def guarded(request):
    return "ok"


class Undeclared(PermissionRequiredMixin, View):
    def get(self, request):  # pragma: no cover - never reached
        return None


@pytest.mark.django_db
def test_function_view_decorator(rf: RequestFactory, emp_hr, admin1):
    request = rf.get("/x")
    request.user = AnonymousUser()
    assert guarded(request).status_code == 302
    request.user = emp_hr
    with pytest.raises(PermissionDenied):
        guarded(request)
    request.user = admin1
    assert guarded(request) == "ok"
    assert access_is_declared(guarded)


@pytest.mark.django_db
def test_view_without_declaration_fails_closed(rf: RequestFactory, emp_hr):
    request = rf.get("/x")
    request.user = emp_hr
    with pytest.raises(ImproperlyConfigured):
        Undeclared.as_view()(request)
    assert not access_is_declared(Undeclared.as_view())
    assert not access_is_declared(lambda r: None)
