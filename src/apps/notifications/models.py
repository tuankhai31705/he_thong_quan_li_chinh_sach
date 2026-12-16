"""In-app notifications (FR-03.10, FR-04.05; DATABASE_DESIGN §3.11)."""

from django.db import models
from django.db.models import Q


class Notification(models.Model):
    recipient = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=40)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    link_path = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    emailed_at = models.DateTimeField(null=True, blank=True)
    email_error = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        default_permissions = ()
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"], name="ix_notif_recipient_unread")
        ]
        constraints = [
            # Only internal paths: starts with "/" and is not protocol-relative ("//").
            models.CheckConstraint(
                condition=Q(link_path="") | (Q(link_path__startswith="/") & ~Q(link_path__startswith="//")),
                name="notification_link_internal",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind} -> {self.recipient_id}"
