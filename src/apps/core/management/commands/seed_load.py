"""Generate a synthetic data set for performance measurement (TEST_PLAN §4, TC-NFR-01/02).

Not for production: refuses to run unless DEBUG or DEMO_DATA_ENABLED is true. Users share one
random password (printed once) so the load script can log in. Audit events go through the real
append-only HMAC chain, so the chain stays verifiable.
"""

import secrets

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Department, User
from apps.audit.models import Category
from apps.audit.services import record_event
from apps.policies import services as policy_services
from apps.policies.integrity import compute_content_hash
from apps.policies.models import ChangeType, Policy, PolicyCategory, PolicyVersion


def make_effective(version, approver) -> None:
    """Publish a seeded version without the workflow (load data only; same columns the engine sets)."""
    now = timezone.now()
    PolicyVersion.objects.filter(pk=version.pk).update(status="PENDING_APPROVAL")  # approval columns need it
    PolicyVersion.objects.filter(pk=version.pk).update(
        status="APPROVED", approved_hash=version.content_hash, approved_by=approver, approved_at=now
    )
    PolicyVersion.objects.filter(pk=version.pk).update(
        status="EFFECTIVE", effective_date=now.date(), effective_at=now, published_at=now
    )
    Policy.objects.filter(pk=version.policy_id).update(status="ACTIVE", current_version=version)


class Command(BaseCommand):
    help = "Sinh dữ liệu giả lập quy mô lớn để đo hiệu năng (không dùng cho production)."

    def add_arguments(self, parser):
        parser.add_argument("--users", type=int, default=1000)
        parser.add_argument("--policies", type=int, default=200)
        parser.add_argument("--versions", type=int, default=1000)
        parser.add_argument("--audit", type=int, default=100_000)

    def handle(self, *args, **opts):
        if not (settings.DEBUG or settings.DEMO_DATA_ENABLED):
            raise CommandError("seed_load chỉ chạy khi DEBUG hoặc DEMO_DATA_ENABLED = true.")
        if User.objects.filter(username__startswith="load").exists():
            raise CommandError("Dữ liệu seed_load đã tồn tại; dùng CSDL mới.")
        password = "Ld-" + secrets.token_urlsafe(18)
        hashed = make_password(password)
        depts = [
            Department.objects.get_or_create(code=f"D{i:02d}", defaults={"name": f"Phòng {i:02d}"})[0]
            for i in range(10)
        ]
        category, _ = PolicyCategory.objects.get_or_create(code="LOAD", defaults={"name": "Tải thử"})
        groups = {g.name: g for g in Group.objects.all()}
        with transaction.atomic():
            users = User.objects.bulk_create(
                User(
                    username=f"load{i:04d}",
                    email=f"load{i:04d}@example.org",
                    full_name=f"Người dùng {i:04d}",
                    password=hashed,
                    department=depts[i % len(depts)],
                    must_change_password=False,
                )
                for i in range(opts["users"])
            )
            users = list(User.objects.filter(username__startswith="load").order_by("pk"))
            for user in users:
                user.groups.add(groups["Employee"])
            for user in users[:20]:
                user.groups.add(groups["Policy Author"])
            for user in users[20:25]:
                user.groups.add(groups["Auditor"])
        authors = users[:20]
        self.stdout.write(f"{len(users)} người dùng")
        versions = []
        for i in range(opts["policies"]):
            author = authors[i % len(authors)]
            versions.append(
                policy_services.create_policy(
                    author,
                    {
                        "code": f"POL-{i + 100:03d}",
                        "category": category,
                        "owner_department": author.department,
                        "applies_to_all": True,
                        "scope_departments": [],
                        "review_cycle_months": 12,
                        "title": f"Chính sách tải thử {i:04d}",
                        "purpose": "Mục đích " * 10,
                        "scope_text": "Phạm vi áp dụng",
                        "content": ("Nội dung chính sách. " * 60 + f"({i})\n\n") * 5,
                        "classification": "INTERNAL",
                    },
                )
            )
        extra = max(0, opts["versions"] - len(versions))
        pool = versions[len(versions) // 2 :]  # first half stays DRAFT; second half gets history
        PolicyVersion.objects.filter(pk__in=[v.pk for v in pool]).update(status="ARCHIVED")
        with transaction.atomic():
            for n in range(extra):
                base = pool[n % len(pool)]
                v = PolicyVersion(
                    policy=base.policy,
                    major=1,
                    minor=n // len(pool) + 1,
                    title=base.title,
                    purpose=base.purpose,
                    scope_text=base.scope_text,
                    content=base.content,
                    classification=base.classification,
                    change_type=ChangeType.MINOR,
                    change_reason="Tải thử",
                    created_by=base.created_by,
                    content_hash="0" * 64,
                )
                v.save()
                v.content_hash = compute_content_hash(v)
                v.save(update_fields=["content_hash"])
                PolicyVersion.objects.filter(pk=v.pk).update(status="ARCHIVED")
        for v in pool:
            make_effective(v, authors[0])
        self.stdout.write(f"{Policy.objects.count()} chính sách, {PolicyVersion.objects.count()} phiên bản")
        actors = users[:200]
        for start in range(0, opts["audit"], 2000):
            with transaction.atomic():
                for n in range(start, min(start + 2000, opts["audit"])):
                    record_event(
                        category=Category.POLICY,
                        action="LOAD_EVENT",
                        actor=actors[n % len(actors)],
                        resource_type="policy",
                        resource_id=n % 200,
                        changes={"n": n},
                    )
        self.stdout.write(f"{opts['audit']} sự kiện audit")
        self.stdout.write(f"Mật khẩu chung của load0000..: {password}")
