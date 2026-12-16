"""Template helpers. ``bs_field`` renders a bound field through Django's own widget
rendering (auto-escaped) with the Bootstrap class added; no mark_safe on user data."""

from django import template

register = template.Library()

SELECT_WIDGETS = {"select", "selectmultiple", "nullbooleanselect"}


@register.filter
def bs_field(bound_field):
    widget_type = bound_field.widget_type
    css = "form-select" if widget_type in SELECT_WIDGETS else "form-control"
    if widget_type == "checkbox":
        css = "form-check-input"
    if bound_field.errors:
        css += " is-invalid"
    return bound_field.as_widget(attrs={"class": css})


@register.filter
def role_label(name):
    """Vietnamese display name of a role (Group name); unknown names are returned unchanged."""
    from apps.accounts.roles import role_label as label

    return label(name)


@register.filter
def get_item(mapping, key):
    return mapping.get(key, "")


@register.filter
def markdown_safe(text):
    """Render Markdown through the nh3 allow-list sanitizer; only sanitized output is marked safe."""
    from django.utils.safestring import mark_safe

    from apps.policies.rendering import render_markdown

    return mark_safe(render_markdown(text))  # noqa: S308  # nosec B308 B703 - sanitized by nh3 allow-list
