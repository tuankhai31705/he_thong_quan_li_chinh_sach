"""Markdown -> sanitized HTML (FR-02.02, TH-19).

Python-Markdown output is always passed through nh3 with an allow-list: no scripts,
no event handlers, no images (CSP and privacy), only http/https/mailto links.
Only the sanitized result may be marked safe in templates.
"""

import html
import re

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
# Python-Markdown 3.11 is quadratic in the number of inline links/references/escapes inside ONE block
# (14 KB of "[a](b) " took 9.6 s; 56 KB took 162 s; escaping the brackets does not help - review
# finding R-02). A legitimate paragraph never holds this many brackets, so such a document is shown
# as escaped preformatted text instead of being parsed, and the edit form refuses to save it.
MAX_BRACKETS_PER_BLOCK = 60
MAX_BRACKETS_TOTAL = 2000  # worst case then stays below ~1 s (measured)
BLANK_LINE = re.compile(r"\r?\n[ \t]*\r?\n")


def has_pathological_block(text: str) -> bool:
    text = text or ""
    if text.count("[") > MAX_BRACKETS_TOTAL:
        return True
    return any(block.count("[") > MAX_BRACKETS_PER_BLOCK for block in BLANK_LINE.split(text))


def render_markdown(text: str) -> str:
    text = (text or "")[:MAX_RENDER_CHARS]
    if has_pathological_block(text):
        return "<pre>" + html.escape(text) + "</pre>"
    rendered = markdown.markdown(text, extensions=["extra", "sane_lists"], output_format="html")
    return nh3.clean(
        rendered,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=ALLOWED_SCHEMES,
        link_rel="noopener noreferrer nofollow",
    )
