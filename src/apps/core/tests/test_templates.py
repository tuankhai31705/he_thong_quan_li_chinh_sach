import re

import pytest
from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.test import RequestFactory

from apps.core.menu import visible_menu

pytestmark = pytest.mark.django_db


def _render(settings, demo):
    settings.DEMO_DATA_ENABLED = demo
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    return render_to_string("errors/404.html", request=request)


def test_base_layout_has_no_inline_script_or_style(settings):
    html = _render(settings, demo=False)
    assert "bootstrap-5.3.9/bootstrap.min.css" in html
    assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), "inline <script> would violate CSP"
    assert " style=" not in html and "<style" not in html
    assert 'lang="vi"' in html


def test_demo_banner_only_when_enabled(settings):
    assert "DỮ LIỆU GIẢ LẬP" not in _render(settings, demo=False)
    assert "DỮ LIỆU GIẢ LẬP" in _render(settings, demo=True)


def test_menu_empty_for_anonymous_and_skips_unimplemented_urls(django_user_model):
    assert visible_menu(AnonymousUser()) == []
    user = django_user_model.objects.create_user("m", email="m@example.org", full_name="M")
    # No module URLs exist yet in Phase 2, so nothing may be linked (no dead links).
    assert visible_menu(user) == []
