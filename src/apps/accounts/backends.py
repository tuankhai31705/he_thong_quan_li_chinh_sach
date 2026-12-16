"""Authentication backend enforcing BR-01.07: locked, inactive and system accounts
cannot log in, and any existing session of such an account stops working at once
(``get_user`` is called on every request by AuthenticationMiddleware)."""

from django.contrib.auth.backends import ModelBackend


class AccountStatusBackend(ModelBackend):
    def user_can_authenticate(self, user) -> bool:
        return (
            super().user_can_authenticate(user)
            and not getattr(user, "is_locked", False)
            and not getattr(user, "is_system", False)
        )
