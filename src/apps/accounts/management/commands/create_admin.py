"""Bootstrap an Administrator account (first install or emergency recovery).

The password is read interactively (getpass) or from an environment variable named by
--password-env; it is never accepted on the command line (shell history, process list).
The account gets Administrator + Employee roles, is NOT a Django superuser, and must
change its password at first login. The event is audited with actor = system.
"""

import getpass
import os

from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts import roles
from apps.audit.models import Category
from apps.audit.services import record_event


class Command(BaseCommand):
    help = "Tạo tài khoản Administrator (không phải superuser)."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--email", required=True)
        parser.add_argument("--full-name", required=True)
        parser.add_argument("--password-env", help="Tên biến môi trường chứa mật khẩu khởi tạo.")

    def handle(self, *args, username, email, full_name, password_env=None, **options):
        user_model = get_user_model()
        if user_model.objects.filter(username=username).exists():
            raise CommandError("Tên đăng nhập đã tồn tại.")
        if user_model.objects.filter(email__iexact=email).exists():
            raise CommandError("Email đã được sử dụng.")
        if password_env:
            password = os.environ.get(password_env, "")
            if not password:
                raise CommandError(f"Biến môi trường {password_env} trống hoặc không tồn tại.")
        else:
            password = getpass.getpass("Mật khẩu: ")
            if password != getpass.getpass("Nhập lại: "):
                raise CommandError("Hai mật khẩu không khớp.")
        user = user_model(username=username, email=email, full_name=full_name, must_change_password=True)
        try:
            password_validation.validate_password(password, user)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc
        with transaction.atomic():
            user.set_password(password)
            user.full_clean()
            user.save()
            user.groups.set(Group.objects.filter(name__in=[roles.ADMINISTRATOR, roles.EMPLOYEE]))
            record_event(
                category=Category.ADMIN,
                action="USER_CREATED",
                actor=None,
                resource_type="user",
                resource_id=user.pk,
                changes={
                    "username": username,
                    "roles": [roles.ADMINISTRATOR, roles.EMPLOYEE],
                    "via": "create_admin command",
                },
            )
        self.stdout.write(
            self.style.SUCCESS(f"Đã tạo Administrator '{username}' (phải đổi mật khẩu khi đăng nhập).")
        )
