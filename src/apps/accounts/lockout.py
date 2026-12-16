"""django-axes lockout response: same generic message as a wrong password (BR-01.03)
so the page does not reveal whether the account exists or is locked."""

from django.shortcuts import render

from .forms import GENERIC_LOGIN_ERROR, LoginForm


def lockout_response(request, original_response=None, credentials=None):
    form = LoginForm(request)
    return render(
        request, "accounts/login.html", {"form": form, "login_error": GENERIC_LOGIN_ERROR}, status=429
    )
