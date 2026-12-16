from django.conf import settings

from .menu import visible_menu


def site(request):
    return {
        "DEMO_DATA_ENABLED": settings.DEMO_DATA_ENABLED,
        "main_menu": visible_menu(getattr(request, "user", None)),
    }
