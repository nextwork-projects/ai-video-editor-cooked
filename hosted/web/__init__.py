"""Server-rendered page shell for the hosted client.

Pages share one layout, one stylesheet and one script. Content is static template text plus
`aria-current`; creator data arrives from the documented API, so no user value is interpolated into
HTML. The wordmark is the supplied `brand/lockup-light.svg`; body copy writes `kembar`, and the page
title uses the supplied punctuation.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
LAYOUT = ROOT / "layout.html"
STATIC = ROOT / "static"
PAGES = ROOT / "pages"
PARTIALS = ROOT / "partials"

PAGE_TITLES = {
    "access": "Sign in · kembar.",
    "work": "Saved work · kembar.",
    "project": "Project · kembar.",
    "editor": "Editor · kembar.",
    "references": "References · kembar.",
}

NAV_ITEMS = (("work", "/work", "Saved work"), ("references", "/references", "References"))

def _icon(path):
    return ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>')


_ICONS = {
    "work": _icon('<path d="M3 7a2 2 0 0 1 2-2h4l2.2 2.2a1 1 0 0 0 .7.3H19a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>'),
    "references": _icon('<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 13.5 9 5 9-5"/>'),
    "sign-out": _icon('<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>'
                      '<path d="m15.5 16.5 5-4.5-5-4.5"/><path d="M20.5 12H9"/>'),
    "plus": _icon('<path d="M12 5v14M5 12h14"/>'),
}

_COUNTS = {"work": "nav-count-work", "references": "nav-count-references"}


def nav(active):
    links = []
    for page, href, label in NAV_ITEMS:
        current = ' aria-current="page"' if page == active else ""
        links.append(f'<a class="sb-row" href="{href}"{current}>{_ICONS[page]}'
                     f'<span class="lb" data-i18n="nav.{page}">{label}</span>'
                     f'<span class="n" id="{_COUNTS[page]}"></span></a>')
    new_project = ('<button class="sb-new" type="button" id="new-project" aria-label="New project" data-i18n-label="nav.newproject">'
                   f'<span class="sb-new-ic">{_ICONS["plus"]}</span>'
                   '<span class="lb" data-i18n="nav.newproject">New project</span></button>')
    return new_project + '<nav class="site-nav sb-nav" aria-label="Main" data-i18n-label="nav.main">' + "".join(links) + "</nav>"


def sign_out_row():
    return ('<button class="sb-row" type="button" id="sign-out">'
            f'{_ICONS["sign-out"]}<span class="lb" data-i18n="nav.signout">Sign out</span></button>')


def render(page, *, signed_in):
    """One page: the shared layout with that page's content fragment."""
    if page not in PAGE_TITLES:
        raise KeyError(f"unknown page {page!r}")
    workspace = page in ("project", "editor")
    content = (PAGES / ("project.html" if workspace else f"{page}.html")).read_text(encoding="utf-8")
    partials = ("edit-stills", "studio", "studio-approval", "studio-inspector", "reference-analysis") if workspace else ()
    if page == "references":
        partials = ("reference-analysis",)
    for name in partials:
        content = content.replace("{{" + name + "}}", (PARTIALS / f"{name}.html").read_text(encoding="utf-8"))
    layout = LAYOUT.read_text(encoding="utf-8")
    for name in ("shell-sidebar", "shell-footer"):
        layout = layout.replace("{{" + name + "}}", "" if workspace else
                                (PARTIALS / f"{name}.html").read_text(encoding="utf-8").rstrip())
    return (layout
            .replace("{{title}}", PAGE_TITLES[page])
            .replace("{{page}}", page)
            .replace("{{home}}", "/work" if signed_in else "/access")
            .replace("{{nav}}", nav(page) if signed_in else "")
            .replace("{{signout}}", sign_out_row() if signed_in else "")
            .replace("{{content}}", content))


def asset(name):
    """A static asset by exact name; the caller restricts which names may be asked for."""
    return (STATIC / name).read_bytes()
