"""Browser QA BUG-03..06: labels, responsive tables, long titles, page headings."""

import pytest
from django.test import Client

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def test_user_filter_lists_roles_in_vietnamese(admin1):
    html = _client(admin1).get("/admin-panel/users/").content.decode()
    select = html.split('name="role"')[1].split("</select>")[0]
    assert (
        'value="Auditor">Kiểm toán viên<' in select and 'value="Policy Author">Tác giả chính sách<' in select
    )
    assert ">Auditor<" not in select and ">Policy Author<" not in select


def test_category_table_scrolls_inside_its_own_box(author1, category):
    html = _client(author1).get("/policies/categories/").content.decode()
    assert '<div class="table-responsive"><table' in html


def test_long_unbroken_title_wraps(make_policy, author1):
    version = make_policy(title="Chính sách " + "Đ" * 200)
    for url in (f"/policies/{version.policy_id}/", f"/versions/{version.pk}/"):
        html = _client(author1).get(url).content.decode()
        assert '<h1 class="h4 mb-0 text-break">' in html


@pytest.mark.parametrize(
    ("key", "title"),
    [
        ("versions", "Lịch sử phiên bản"),
        ("reviews", "Tình trạng rà soát"),
        ("evidence", "Bằng chứng kiểm toán"),
    ],
)
def test_report_pages_have_a_heading(auditor1, key, title):
    html = _client(auditor1).get(f"/reports/{key}/").content.decode()
    assert f'<h1 class="h4 mb-3 text-break">{title}' in html
    assert f">{key}</li>" not in html  # breadcrumb no longer shows the raw key
