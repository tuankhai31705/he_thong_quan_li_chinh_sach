"""QA-02/QA-03: Vietnamese UI strings (roles, password rule) and the favicon."""

import pytest
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.templatetags.static import static
from django.test import Client

from apps.accounts import roles
from apps.core.templatetags.ui import role_label

pytestmark = pytest.mark.django_db


def test_every_role_has_a_vietnamese_label():
    assert set(roles.ROLE_LABELS) == set(roles.ALL_ROLES)
    assert all(label.isascii() is False or label for label in roles.ROLE_LABELS.values())
    assert role_label(roles.POLICY_AUTHOR) == "Tác giả chính sách"
    assert role_label("Vai trò lạ") == "Vai trò lạ"  # unknown names pass through unchanged


def test_home_page_shows_vietnamese_role_names(make_user):
    user = make_user("labels_author", roles.POLICY_AUTHOR)
    client = Client()
    client.force_login(user)
    html = client.get("/").content.decode()
    assert "Tác giả chính sách" in html and "Nhân viên" in html
    assert "Policy Author" not in html and ">Employee<" not in html


def test_minimum_length_error_is_vietnamese_and_still_enforced():
    with pytest.raises(ValidationError) as exc:
        validate_password("Ab1!xyz")
    text = " ".join(exc.value.messages)
    assert "tối thiểu 12 ký tự" in text and "This password" not in text
    validate_password("Mot-Mat-Khau-Du-Dai-2026!")  # a long, uncommon password is accepted


def test_favicon_is_linked_and_exists(settings):
    html = Client().get("/accounts/login/").content.decode()
    assert 'rel="icon"' in html and static("img/favicon.svg") in html
    from django.contrib.staticfiles import finders

    assert finders.find("img/favicon.svg")
