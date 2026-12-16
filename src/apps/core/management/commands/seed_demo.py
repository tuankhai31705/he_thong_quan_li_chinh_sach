"""Seed a simulated organisation for demos and UAT (TASKS T13.01).

Runs only when DEMO_DATA_ENABLED=true. Every state is reached through the real services and
the Workflow Engine (never by writing `status`), so the audit chain, hashes and HMAC
signatures are genuine. All demo accounts share one random password printed at the end.
"""

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts import roles
from apps.accounts.models import Department, User
from apps.audit.models import Category
from apps.audit.services import record_event
from apps.distribution import services as distribution
from apps.distribution.models import PolicyRecipient
from apps.policies import services as policies
from apps.policies.models import Policy, PolicyCategory
from apps.reviews import services as reviews
from apps.workflow import engine

DEPARTMENTS = [
    ("IT", "Phòng Công nghệ thông tin"),
    ("HR", "Phòng Nhân sự"),
    ("FIN", "Phòng Tài chính - Kế toán"),
    ("OPS", "Phòng Vận hành"),
    ("SEC", "Ban An toàn thông tin"),
]
CATEGORIES = [
    ("ACCESS", "Kiểm soát truy cập"),
    ("OPERATIONS", "An toàn vận hành"),
    ("PEOPLE", "An toàn nhân sự"),
]
CONTENT = (
    "## 1. Mục đích\n\n{purpose}\n\n## 2. Quy định\n\n"
    "1. Mọi nhân sự có trách nhiệm tuân thủ chính sách này.\n"
    "2. Vi phạm phải được báo cáo cho Ban An toàn thông tin.\n"
    "3. Ngoại lệ phải được phê duyệt bằng văn bản.\n\n## 3. Rà soát\n\nChính sách được rà soát định kỳ.\n"
)

# code, title, category, owner dept, scope depts (None = all), classification
POLICIES = [
    ("POL-101", "Chính sách quản lý mật khẩu", "ACCESS", "SEC", None, "INTERNAL"),
    ("POL-102", "Chính sách kiểm soát truy cập", "ACCESS", "IT", None, "INTERNAL"),
    ("POL-103", "Chính sách sao lưu dữ liệu", "OPERATIONS", "IT", ["IT"], "CONFIDENTIAL"),
    ("POL-104", "Chính sách sử dụng thiết bị di động", "OPERATIONS", "SEC", None, "INTERNAL"),
    ("POL-105", "Chính sách phân loại thông tin", "PEOPLE", "SEC", None, "INTERNAL"),
    ("POL-106", "Quy trình ứng phó sự cố", "OPERATIONS", "SEC", ["IT", "OPS"], "INTERNAL"),
    ("POL-107", "Chính sách làm việc từ xa", "PEOPLE", "HR", None, "INTERNAL"),
    ("POL-108", "Chính sách quản lý nhà cung cấp", "OPERATIONS", "FIN", ["FIN", "OPS"], "INTERNAL"),
    ("POL-109", "Chính sách sử dụng email (cũ)", "PEOPLE", "IT", None, "PUBLIC"),
    ("POL-110", "Quy định lưu trữ hồ sơ giấy (cũ)", "PEOPLE", "OPS", None, "INTERNAL"),
    ("POL-111", "Chính sách an toàn mạng không dây", "OPERATIONS", "IT", None, "INTERNAL"),
]


class Command(BaseCommand):
    help = "Sinh tổ chức giả lập (5 phòng ban, ~30 tài khoản, 11 chính sách) – cần DEMO_DATA_ENABLED=true."

    def handle(self, *args, **opts):
        if not settings.DEMO_DATA_ENABLED:
            raise CommandError("seed_demo chỉ chạy khi DEMO_DATA_ENABLED=true (không dùng cho production).")
        if User.objects.filter(username="demo_admin").exists():
            raise CommandError("Dữ liệu demo đã tồn tại; dùng cơ sở dữ liệu mới.")
        password = "Dm-" + secrets.token_urlsafe(14)
        self.depts = {
            c: Department.objects.get_or_create(code=c, defaults={"name": n})[0] for c, n in DEPARTMENTS
        }
        self.cats = {
            c: PolicyCategory.objects.get_or_create(code=c, defaults={"name": n})[0] for c, n in CATEGORIES
        }
        self.users = self._users(password)
        with transaction.atomic():
            for spec in POLICIES:
                self._policy_to_state(spec)
        record_event(
            category=Category.SYSTEM,
            action="DEMO_DATA_SEEDED",
            changes={"users": len(self.users), "policies": len(POLICIES)},
        )
        self.stdout.write(f"{len(self.users)} tài khoản, {len(POLICIES)} chính sách.")
        self.stdout.write(f"Mật khẩu chung của tài khoản demo_*: {password}")
        self.stdout.write(
            "Tài khoản chính: demo_admin, demo_author_sec, demo_reviewer_it, "
            "demo_approver1, demo_auditor1, demo_emp_hr1"
        )

    # ---------------------------------------------------------------- users
    def _users(self, password):
        plan = [
            ("demo_admin", [roles.ADMINISTRATOR], "IT"),
            ("demo_auditor1", [roles.AUDITOR], "SEC"),
            ("demo_auditor2", [roles.AUDITOR], "FIN"),
            ("demo_author_sec", [roles.POLICY_AUTHOR], "SEC"),
            ("demo_author_it", [roles.POLICY_AUTHOR], "IT"),
            ("demo_author_hr", [roles.POLICY_AUTHOR], "HR"),
            ("demo_reviewer_it", [roles.POLICY_REVIEWER], "IT"),
            ("demo_reviewer_sec", [roles.POLICY_REVIEWER], "SEC"),
            ("demo_reviewer_fin", [roles.POLICY_REVIEWER], "FIN"),
            ("demo_approver1", [roles.POLICY_APPROVER], "SEC"),
            ("demo_approver2", [roles.POLICY_APPROVER], "OPS"),
        ]
        spread = ["IT", "HR", "FIN", "OPS", "SEC"]
        for i in range(19):
            plan.append((f"demo_emp_{spread[i % 5].lower()}{i // 5 + 1}", [], spread[i % 5]))
        groups = {g.name: g for g in Group.objects.all()}
        result = {}
        for username, role_names, dept in plan:
            user = User.objects.create_user(
                username,
                email=f"{username}@demo.example.org",
                full_name=username.replace("demo_", "").replace("_", " ").title(),
                password=password,
                department=self.depts[dept],
                must_change_password=False,
            )
            user.groups.set([groups[n] for n in {roles.EMPLOYEE, *role_names}])
            result[username] = user
        return result

    # ------------------------------------------------------------- policies
    def _policy_to_state(self, spec):
        code, title, cat, dept, scope, classification = spec
        u = self.users
        author = u[
            {"SEC": "demo_author_sec", "IT": "demo_author_it", "HR": "demo_author_hr"}.get(
                dept, "demo_author_it"
            )
        ]
        reviewer = u["demo_reviewer_sec"] if author.username != "demo_author_sec" else u["demo_reviewer_it"]
        approver = u["demo_approver1"]
        data = {
            "code": code,
            "category": self.cats[cat],
            "owner_department": self.depts[dept],
            "applies_to_all": scope is None,
            "scope_departments": [self.depts[c] for c in (scope or [])],
            "review_cycle_months": 12,
            "title": title,
            "purpose": f"Thiết lập yêu cầu của tổ chức về: {title.lower()}.",
            "scope_text": "Toàn bộ nhân sự" if scope is None else "Các phòng ban thuộc phạm vi",
            "content": CONTENT.format(purpose=title),
            "classification": classification,
        }
        version = policies.create_policy(author, data)

        def go(action, actor, **payload):
            engine.perform_transition(version_id=version.pk, action=action, actor=actor, **payload)

        def to_reviewed():
            go("submit_review", author, reviewers=[reviewer])
            go("complete_review", reviewer)

        def to_approved():
            to_reviewed()
            go("submit_approval", author, approver=approver)
            go("approve", approver, comment="Đồng ý ban hành.")

        def publish(days=0):
            go(
                "publish",
                approver,
                effective_date=timezone.localdate() + timedelta(days=days),
                ack_due_date=timezone.localdate() + timedelta(days=days + 14),
                note="Ban hành theo kế hoạch",
            )

        n = code[-3:]
        if n == "108":  # DRAFT
            return
        if n == "106":  # PENDING_REVIEW
            go("submit_review", author, reviewers=[reviewer])
        elif n == "107":  # REVISION_REQUIRED
            go("submit_review", author, reviewers=[reviewer])
            go(
                "request_revision",
                reviewer,
                comment="Bổ sung phạm vi áp dụng cho nhân sự hợp đồng.",
                section_ref="Mục 2",
            )
        elif n == "105":  # REVIEWED
            to_reviewed()
        elif n == "104":  # PENDING_APPROVAL
            to_reviewed()
            go("submit_approval", author, approver=approver)
        elif n == "111":  # APPROVED, not yet published
            to_approved()
        elif n in ("101", "102", "103"):
            to_approved()
            publish()
            self._acknowledge(version, {"101": 0.6, "102": 0.9, "103": 1.0}[n])
            if n == "102":
                self._second_version(version, author, reviewer, approver)
            if n == "101":  # a draft revision in progress next to the effective version
                policies.create_new_version(
                    author,
                    Policy.objects.get(pk=version.policy_id),
                    "MINOR",
                    "Tăng độ dài mật khẩu tối thiểu.",
                )
            if n == "103":
                reviews.assign_review_task(
                    approver,
                    Policy.objects.get(pk=version.policy_id),
                    reviewer,
                    timezone.localdate() + timedelta(days=10),
                    "Rà soát định kỳ hằng năm",
                )
        elif n in ("109", "110"):
            to_approved()
            publish()
            self._acknowledge(version, 0.5)
            go(
                "withdraw",
                u["demo_approver2"],
                comment="Không còn phù hợp với mô hình hiện tại.",
                decision_number=f"{int(n) - 100:02d}/QĐ-ATTT",
                decision_date=timezone.localdate(),
                confirm_code=code,
            )
            if n == "110":
                go("archive", u["demo_approver2"])

    def _second_version(self, version, author, reviewer, approver):
        """v1.0 EFFECTIVE -> v1.1 reviewed, approved and published; v1.0 becomes SUPERSEDED."""
        new = policies.create_new_version(
            author,
            Policy.objects.get(pk=version.policy_id),
            "MINOR",
            "Bổ sung quy định về tài khoản dịch vụ.",
        )
        for action, actor, extra in (
            ("submit_review", author, {"reviewers": [reviewer]}),
            ("complete_review", reviewer, {}),
            ("submit_approval", author, {"approver": approver}),
            ("approve", approver, {"comment": "Đồng ý."}),
            ("publish", approver, {"effective_date": timezone.localdate(), "note": "Bản cập nhật"}),
        ):
            engine.perform_transition(version_id=new.pk, action=action, actor=actor, **extra)

    def _acknowledge(self, version, fraction):
        rows = list(PolicyRecipient.objects.filter(version=version).select_related("user").order_by("pk"))
        for row in rows[: int(len(rows) * fraction)]:
            distribution.acknowledge(row.user, row.pk, confirmed=True)
