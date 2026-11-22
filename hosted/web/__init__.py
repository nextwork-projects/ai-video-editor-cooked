"""Server-rendered page shell for the hosted client.

Four pages share one layout, one stylesheet and one script. Content is static template text plus
`aria-current`; creator data arrives from the documented API, so no user value is interpolated into
HTML. The wordmark is the supplied `brand/lockup-dark.svg`; body copy writes `kembar`, and the page
title uses the supplied punctuation.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent
LAYOUT = ROOT / "layout.html"
STATIC = ROOT / "static"
PAGES = ROOT / "pages"

PAGE_TITLES = {
    "access": "Sign in · kembar.",
    "work": "Saved work · kembar.",
    "project": "Project · kembar.",
    "references": "References · kembar.",
}

NAV_ITEMS = (("work", "/work", "Saved work"), ("references", "/references", "References"))


def nav(active):
    links = []
    for page, href, label in NAV_ITEMS:
        current = ' aria-current="page"' if page == active else ""
        links.append(f'<a href="{href}"{current}>{label}</a>')
    links.append('<button class="secondary" type="button" id="sign-out">Sign out</button>')
    return '<nav class="site-nav" aria-label="Main">' + "".join(links) + "</nav>"


def render(page, *, signed_in):
    """One page: the shared layout with that page's content fragment."""
    if page not in PAGE_TITLES:
        raise KeyError(f"unknown page {page!r}")
    content = (PAGES / f"{page}.html").read_text(encoding="utf-8")
    layout = LAYOUT.read_text(encoding="utf-8")
    return (layout
            .replace("{{title}}", PAGE_TITLES[page])
            .replace("{{page}}", page)
            .replace("{{home}}", "/work" if signed_in else "/access")
            .replace("{{nav}}", nav(page) if signed_in else "")
            .replace("{{content}}", content))


def asset(name):
    """A static asset by exact name; the caller restricts which names may be asked for."""
    return (STATIC / name).read_bytes()
