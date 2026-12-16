"""Markdown -> sanitized HTML (FR-02.02, TH-19).

Python-Markdown output is always passed through nh3 with an allow-list: no scripts,
no event handlers, no images (CSP and privacy), only http/https/mailto links.
Only the sanitized result may be marked safe in templates.
"""

import markdown
import nh3

ALLOWED_TAGS = {
    "p",
    "br",
    "hr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "strong",
    "em",
    "code",
    "pre",
    "blockquote",
    "ul",
    "ol",
    "li",
    "a",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "del",
}
ALLOWED_ATTRIBUTES = {"a": {"href", "title"}}
ALLOWED_SCHEMES = {"http", "https", "mailto"}
MAX_RENDER_CHARS = 500_000


def render_markdown(text: str) -> str:
    text = (text or "")[:MAX_RENDER_CHARS]
    html = markdown.markdown(text, extensions=["extra", "sane_lists"], output_format="html")
    return nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=ALLOWED_SCHEMES,
        link_rel="noopener noreferrer nofollow",
    )
