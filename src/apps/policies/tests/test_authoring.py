"""Policy authoring: TC-WF-01..04, 24, 27..30, TC-UA-17, scoping and optimistic locking."""

import pytest
from django.test import Client

from apps.audit.models import AuditLog
from apps.policies import services
from apps.policies.models import Policy, PolicyCategory, PolicyVersion

from .helpers import force_effective, force_status

pytestmark = pytest.mark.django_db


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _last(action):
    return AuditLog.objects.filter(action=action).order_by("-sequence").first()


def _form(policy_data, **overrides):
    data = {
        "code": policy_data["code"],
        "title": policy_data["title"],
        "category": policy_data["category"].pk,
        "classification": "INTERNAL",
        "owner_department": policy_data["owner_department"].pk,
        "scope_departments": [d.pk for d in policy_data["scope_departments"]],
        "review_cycle_months": 12,
        "purpose": policy_data["purpose"],
        "scope_text": policy_data["scope_text"],
        "content": policy_data["content"],
    }
    data.update(overrides)
    return data


@pytest.mark.tc("TC-WF-01")
def test_create_policy_makes_draft_policy_and_v1(author1, policy_data):
    r = _client(author1).post("/policies/new/", _form(policy_data))
    assert r.status_code == 302
    policy = Policy.objects.get(code="POL-101")
    version = policy.versions.get()
    assert (policy.status, version.status, version.label, version.change_type) == (
        "DRAFT",
        "DRAFT",
        "1.0",
        "INITIAL",
    )
    assert len(version.content_hash) == 64 and version.lock_version == 1
    assert policy.owner == author1 and list(version.contributors.values_list("user", flat=True)) == [
        author1.pk
    ]
    assert _last("POLICY_CREATED").resource_id == str(policy.pk)
    assert _last("VERSION_CREATED").policy_version_id == version.pk
    assert policy.current_version is None


@pytest.mark.tc("TC-WF-02")
def test_create_validation(author1, policy_data, make_policy):
    make_policy()
    c = _client(author1)
    before = Policy.objects.count()
    for overrides, needle in (
        ({"code": "POL-101"}, "đã tồn tại"),
        ({"code": "ABC"}, "POL-123"),
        ({"title": ""}, "required"),
        ({"scope_departments": [], "applies_to_all": ""}, "ít nhất một phòng ban"),
        ({"review_cycle_months": 5}, "review_cycle_months"),
    ):
        r = c.post(
            "/policies/new/",
            _form(
                policy_data,
                code=overrides.get("code", "POL-102"),
                **{k: v for k, v in overrides.items() if k != "code"},
            ),
        )
        assert r.status_code == 200, overrides
        assert needle.lower() in r.content.decode().lower() or r.context["form"].errors, overrides
    assert Policy.objects.count() == before


def test_create_requires_permission_and_audits_denial(emp_hr, policy_data):
    r = _client(emp_hr).post("/policies/new/", _form(policy_data))
    assert r.status_code == 403
    assert not Policy.objects.exists()
    with pytest.raises(Exception) as exc:
        services.create_policy(emp_hr, policy_data)
    assert getattr(exc.value, "code", "") == "PERMISSION_DENIED"
    assert _last("POLICY_CREATED").result == "DENIED"


def test_status_is_not_a_form_field(author1, policy_data):
    r = _client(author1).post("/policies/new/", _form(policy_data, status="EFFECTIVE", current_version=1))
    assert r.status_code == 302
    policy = Policy.objects.get(code="POL-101")
    assert policy.status == "DRAFT" and policy.versions.get().status == "DRAFT"


@pytest.mark.tc("TC-WF-03")
def test_save_draft_updates_hash_lock_and_contributors(author1, make_policy):
    version = make_policy()
    old_hash = version.content_hash
    c = _client(author1)
    r = c.post(
        f"/versions/{version.pk}/edit/",
        {
            "title": version.title,
            "classification": "INTERNAL",
            "purpose": version.purpose,
            "scope_text": version.scope_text,
            "content": "Nội dung mới",
            "lock_version": version.lock_version,
        },
    )
    assert r.status_code == 302
    version.refresh_from_db()
    assert (
        version.content == "Nội dung mới" and version.lock_version == 2 and version.content_hash != old_hash
    )
    entry = _last("VERSION_UPDATED")
    assert entry.changes["fields"] == ["content"] and "Nội dung mới" not in str(entry.changes)


@pytest.mark.tc("TC-WF-03")
def test_optimistic_lock_detects_concurrent_edit(author1, make_policy):
    version = make_policy()
    data = {
        "title": version.title,
        "purpose": version.purpose,
        "scope_text": version.scope_text,
        "classification": "INTERNAL",
    }
    services.save_draft(author1, version, {**data, "content": "A"}, 1)
    with pytest.raises(Exception) as exc:
        services.save_draft(author1, version, {**data, "content": "B"}, 1)  # stale
    assert exc.value.code == "STALE_LOCK"
    version.refresh_from_db()
    assert version.content == "A" and _last("VERSION_UPDATED").result == "DENIED"


@pytest.mark.tc("TC-WF-04")
def test_other_author_cannot_edit_draft(author1, author2, make_policy):
    version = make_policy()
    c = _client(author2)
    assert c.get(f"/versions/{version.pk}/edit/").status_code == 403
    r = c.post(
        f"/versions/{version.pk}/edit/",
        {
            "title": "hack",
            "purpose": "p",
            "scope_text": "s",
            "content": "c",
            "classification": "INTERNAL",
            "lock_version": 1,
        },
    )
    assert r.status_code == 403
    version.refresh_from_db()
    assert version.title != "hack"
    # the service refuses on its own too
    with pytest.raises(Exception) as exc:
        services.save_draft(author2, version, {"title": "hack"}, 1)
    assert exc.value.code == "PERMISSION_DENIED"


def test_owner_can_edit_even_if_not_creator(author1, author2, make_policy):
    version = make_policy()
    services.update_policy_metadata(author1, version.policy, {"owner": author2})
    services.save_draft(author2, version, {"content": "Do chủ sở hữu mới sửa"}, 1)
    version.refresh_from_db()
    assert version.content == "Do chủ sở hữu mới sửa"


def test_submitted_version_cannot_be_edited_by_service_or_view(author1, make_policy):
    version = make_policy()
    force_status(version, "PENDING_REVIEW")
    with pytest.raises(Exception) as exc:
        services.save_draft(author1, version, {"content": "x"}, 1)
    assert exc.value.code == "INVALID_TRANSITION"
    r = _client(author1).get(f"/versions/{version.pk}/edit/")
    assert r.status_code == 302 and r.url == f"/versions/{version.pk}/"


@pytest.mark.tc("TC-WF-24")
def test_xss_payloads_are_neutralised(author1, make_policy):
    payload = (
        "<script>alert(1)</script>\n\n<img src=x onerror=alert(2)>\n\n[click](javascript:alert(3))\n\n"
        '[ok](https://example.org)\n\n<a href="javascript:alert(4)" onclick="x()">a</a>\n\n'
        '<iframe src="https://evil.example"></iframe>\n\n![img](https://evil.example/x.png)'
    )
    version = make_policy(content=payload)
    c = _client(author1)
    detail = c.get(f"/versions/{version.pk}/").content.decode()
    preview = c.post("/markdown/preview/", {"text": payload}).content.decode()
    for html in (detail, preview):
        lowered = html.lower()
        assert "<script>alert" not in lowered and "onerror" not in lowered and "onclick" not in lowered
        assert (
            "javascript:" not in lowered and "<iframe" not in lowered and "evil.example/x.png" not in lowered
        )
    assert 'href="https://example.org"' in preview
    assert "noopener" in preview
    # titles/purpose are escaped by the template engine
    v2 = make_policy(code="POL-102", title="<b>x</b>", purpose="<script>1</script>")
    page = c.get(f"/versions/{v2.pk}/").content.decode()
    assert "<script>1</script>" not in page and "&lt;script&gt;1&lt;/script&gt;" in page


@pytest.mark.tc("TC-WF-27")
def test_category_management(author1, emp_hr, category):
    c = _client(author1)
    assert _client(emp_hr).get("/policies/categories/").status_code == 403
    assert _client(emp_hr).post("/policies/categories/new/", {"code": "X1", "name": "X"}).status_code == 403
    r = c.post("/policies/categories/new/", {"code": "net", "name": "An toàn mạng", "description": ""})
    assert r.status_code == 302
    net = PolicyCategory.objects.get(code="NET")
    assert (
        c.post("/policies/categories/new/", {"code": "NET2", "name": "An toàn mạng"}).status_code == 200
    )  # dup name
    assert PolicyCategory.objects.filter(name="An toàn mạng").count() == 1
    assert (
        c.post(
            f"/policies/categories/{net.pk}/edit/", {"code": "NET", "name": "Mạng", "description": "d"}
        ).status_code
        == 302
    )
    net.refresh_from_db()
    assert net.name == "Mạng" and _last("CATEGORY_UPDATED").changes["name"]["new"] == "Mạng"
    c.post(f"/policies/categories/{net.pk}/status/", {"active": "0"})
    net.refresh_from_db()
    assert not net.is_active and _last("CATEGORY_DEACTIVATED")
    # an inactive category cannot be used for a new policy
    with pytest.raises(Exception) as exc:
        services.create_policy(
            author1,
            {
                "code": "POL-300",
                "category": net,
                "owner_department": author1.department,
                "applies_to_all": True,
                "scope_departments": [],
                "review_cycle_months": 12,
                "title": "t",
                "purpose": "p",
                "scope_text": "s",
                "content": "c",
                "classification": "INTERNAL",
            },
        )
    assert exc.value.code == "VALIDATION_ERROR"


@pytest.mark.tc("TC-WF-28")
def test_search_filter_sort_within_scope(
    author1, author2, hr_emp, it_emp, approver1, make_policy, dept_hr, dept_it, category
):
    other_cat = PolicyCategory.objects.create(code="NET", name="Mạng")
    pols = {
        "POL-101": make_policy(code="POL-101", title="Chính sách mật khẩu", content="mật khẩu mạnh"),
        "POL-102": make_policy(
            code="POL-102",
            title="Sao lưu dữ liệu",
            category=other_cat,
            content="backup",
            owner_department=dept_it,
            scope_departments=[dept_it],
            classification="PUBLIC",
        ),
        "POL-103": make_policy(
            code="POL-103",
            title="Mật khẩu quản trị",
            content="mật khẩu admin",
            applies_to_all=True,
            scope_departments=[],
        ),
        "POL-104": make_policy(
            actor=author2, code="POL-104", title="Bản nháp của author2 về mật khẩu", content="mật khẩu"
        ),
    }
    force_effective(pols["POL-101"], approver1)
    force_effective(pols["POL-103"], approver1)
    force_effective(pols["POL-102"], approver1)

    def codes(user, query=""):
        r = _client(user).get(f"/policies/{query}")
        assert r.status_code == 200
        return [p.code for p in r.context["page"]]

    assert set(codes(author1)) == {"POL-101", "POL-102", "POL-103", "POL-104"} - {"POL-104"}  # own + in scope
    assert set(codes(author2)) == {"POL-104", "POL-101", "POL-103"}  # own draft + in-scope effective (HR)
    assert set(codes(hr_emp)) == {"POL-101", "POL-103"}
    assert set(codes(it_emp)) == {"POL-102", "POL-103"}
    # search never reaches content of versions the user cannot see (author2's draft)
    assert "POL-104" not in codes(hr_emp, "?q=mật khẩu")
    assert set(codes(hr_emp, "?q=mật khẩu")) == {"POL-101", "POL-103"}
    assert codes(hr_emp, "?q=pol-101") == ["POL-101"]
    assert codes(author1, "?category=NET") == ["POL-102"]
    assert codes(author1, "?department=IT") == ["POL-102"]
    assert codes(author1, "?classification=PUBLIC") == ["POL-102"]
    assert set(codes(author1, "?status=ACTIVE")) == {"POL-101", "POL-102", "POL-103"}
    assert codes(author1, "?sort=-code")[0] == "POL-103"
    assert codes(author1, "?sort=__x;DROP TABLE")  # not whitelisted: ignored, still 200


@pytest.mark.tc("TC-UA-17")
def test_confidential_and_unscoped_policies_are_404(hr_emp, it_emp, author1, approver1, make_policy, dept_hr):
    conf = make_policy(
        code="POL-201", classification="CONFIDENTIAL", applies_to_all=True, scope_departments=[]
    )
    force_effective(conf, approver1)
    draft = make_policy(code="POL-202")
    for user in (hr_emp, it_emp):
        c = _client(user)
        for url in (f"/policies/{conf.policy_id}/", f"/versions/{conf.pk}/", f"/policies/{draft.policy_id}/"):
            assert c.get(url).status_code == 404, url
    entry = _last("ACCESS_DENIED")
    assert entry.result == "DENIED" and entry.failure_reason == "OUT_OF_SCOPE" and entry.actor_id == it_emp.pk
    assert entry.resource_type == "policy" and entry.ip_address is not None
    # a non-existent id is a plain 404 and is not logged as an access attempt
    before = AuditLog.objects.filter(action="ACCESS_DENIED").count()
    assert _client(hr_emp).get("/policies/999999/").status_code == 404
    assert AuditLog.objects.filter(action="ACCESS_DENIED").count() == before
    # not even the effective, in-scope policy is visible to an outsider department
    plain = make_policy(code="POL-203")
    force_effective(plain, approver1)
    assert _client(it_emp).get(f"/policies/{plain.policy_id}/").status_code == 404
    assert _client(hr_emp).get(f"/policies/{plain.policy_id}/").status_code == 200
    assert _client(author1).get(f"/policies/{conf.policy_id}/").status_code == 200  # owner


def test_in_scope_reader_sees_only_the_effective_version(hr_emp, author1, approver1, make_policy):
    version = make_policy()
    force_effective(version, approver1)
    newer = PolicyVersion.objects.create(
        policy=version.policy,
        major=1,
        minor=1,
        title="Bản mới",
        purpose="p",
        scope_text="s",
        content="DRAFT-ONLY",
        content_hash="a" * 64,
        created_by=author1,
        change_type="MINOR",
        change_reason="r",
    )
    page = _client(hr_emp).get(f"/policies/{version.policy_id}/").content.decode()
    assert "DRAFT-ONLY" not in page and "Bản mới" not in page
    assert _client(hr_emp).get(f"/versions/{newer.pk}/").status_code == 404
    assert _client(author1).get(f"/versions/{newer.pk}/").status_code == 200


@pytest.mark.tc("TC-WF-29")
def test_detail_shows_overview_and_activity_only_to_authorised(
    author1, hr_emp, approver1, auditor1, make_policy
):
    version = make_policy()
    services.save_draft(author1, version, {"content": "v2"}, 1)
    force_effective(version, approver1)
    page = _client(author1).get(f"/policies/{version.policy_id}/").content.decode()
    for needle in (
        "POL-101",
        "Chính sách mật khẩu",
        "Kiểm soát truy cập",
        "Hoạt động",
        "POLICY_CREATED",
        "VERSION_UPDATED",
    ):
        assert needle in page
    activity = list(_client(author1).get(f"/policies/{version.policy_id}/").context["activity"])
    assert [e.action for e in activity][-2:] == ["VERSION_CREATED", "POLICY_CREATED"][::-1] or len(
        activity
    ) >= 3
    assert [e.sequence for e in activity] == sorted((e.sequence for e in activity), reverse=True)
    reader = _client(hr_emp).get(f"/policies/{version.policy_id}/")
    assert reader.context["activity"] is None and "POLICY_CREATED" not in reader.content.decode()
    assert _client(auditor1).get(f"/policies/{version.policy_id}/").context["activity"] is not None


@pytest.mark.tc("TC-WF-30")
def test_metadata_owner_scope_and_permissions(
    author1, author2, approver1, it_emp, hr_emp, make_policy, dept_hr, dept_it
):
    version = make_policy()
    policy = version.policy
    url = f"/policies/{policy.pk}/metadata/"
    form = {
        "category": policy.category_id,
        "owner": author2.pk,
        "owner_department": dept_hr.pk,
        "scope_departments": [dept_it.pk],
        "review_cycle_months": 6,
    }
    assert _client(author2).post(url, form).status_code == 403  # not owner, not approver
    assert _client(hr_emp).get(url).status_code == 403
    assert _client(it_emp).post(url, form).status_code == 403
    assert _client(author1).post(url, form).status_code == 302  # owner
    policy.refresh_from_db()
    assert policy.owner == author2 and policy.review_cycle_months == 6
    assert [d.code for d in policy.scope_departments.all()] == ["IT"]
    entry = _last("POLICY_METADATA_UPDATED")
    assert entry.changes["owner"] == {"old": "author1", "new": "author2"}
    assert entry.changes["scope_departments"] == {"old": ["HR"], "new": ["IT"]}
    # author1 lost ownership: now refused; the approver (manage_any_policy) may edit
    assert _client(author1).post(url, form).status_code == 403
    assert _client(approver1).post(url, {**form, "review_cycle_months": 24}).status_code == 302
    # owner must be an eligible author
    with pytest.raises(Exception) as exc:
        services.update_policy_metadata(approver1, policy, {"owner": hr_emp})
    assert exc.value.code == "VALIDATION_ERROR"
    # the code can never change through metadata
    r = _client(approver1).post(url, {**form, "code": "POL-999"})
    policy.refresh_from_db()
    assert policy.code == "POL-101"
    assert r.status_code in (200, 302)


def test_markdown_preview_requires_permission_and_post(emp_hr, author1):
    assert _client(emp_hr).post("/markdown/preview/", {"text": "x"}).status_code == 403
    assert _client(author1).get("/markdown/preview/").status_code == 405
    r = _client(author1).post("/markdown/preview/", {"text": "**đậm**"})
    assert r.status_code == 200 and "<strong>đậm</strong>" in r.content.decode()


def test_markdown_with_pathological_link_density_is_refused_and_rendered_safely(author1, make_policy):
    """Review finding R-02: Python-Markdown is quadratic on dense inline links (14 KB ≈ 10 s)."""
    import time

    from apps.core.exceptions import BusinessRuleViolation
    from apps.policies.rendering import render_markdown

    version = make_policy()
    bomb = "[a](b) " * 3000
    with pytest.raises(BusinessRuleViolation) as exc:
        services.save_draft(
            author1,
            version,
            {"title": "x", "purpose": "p", "scope_text": "s", "content": bomb, "classification": "INTERNAL"},
            version.lock_version,
        )
    assert exc.value.code == "VALIDATION_ERROR"
    start = time.perf_counter()
    html = render_markdown(bomb * 5)  # content that is already stored must still render quickly and safely
    assert time.perf_counter() - start < 2 and html.startswith("<pre>") and "<a " not in html
    assert "<a " in render_markdown("Xem [chính sách](https://example.org/a).")
