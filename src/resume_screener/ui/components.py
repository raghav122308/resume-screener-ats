"""HTML-escaped UI primitives and styling helpers for Streamlit."""

from __future__ import annotations

import html
from collections.abc import Iterable

import streamlit as st

_CUSTOM_CSS = """
<style>
.ats-hero {
    background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 65%, #2563EB 100%);
    color: #F8FAFC;
    padding: 1.4rem 1.8rem;
    border-radius: 14px;
    margin-bottom: 1.1rem;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
}
.ats-hero h1 {
    margin: 0 0 0.3rem 0;
    font-size: 1.75rem;
    font-weight: 700;
    color: #FFFFFF;
}
.ats-hero p {
    margin: 0;
    font-size: 0.96rem;
    color: #E2E8F0;
}
.ats-pill-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 0.42rem;
    margin-top: 0.35rem;
    margin-bottom: 0.85rem;
}
.ats-pill {
    display: inline-block;
    padding: 0.24rem 0.65rem;
    border-radius: 999px;
    font-size: 0.80rem;
    font-weight: 600;
    line-height: 1.3;
    border: 1px solid transparent;
}
.ats-pill-ok {
    background: #DCFCE7;
    color: #166534;
    border-color: #86EFAC;
}
.ats-pill-miss {
    background: #FEE2E2;
    color: #991B1B;
    border-color: #FCA5A5;
}
.ats-pill-pref {
    background: #DBEAFE;
    color: #1E40AF;
    border-color: #93C5FD;
}
.ats-pill-warn {
    background: #FEF3C7;
    color: #92400E;
    border-color: #FCD34D;
}
.ats-pill-bonus {
    background: #F1F5F9;
    color: #334155;
    border-color: #CBD5E1;
}
.ats-note {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-left: 4px solid #2563EB;
    border-radius: 8px;
    padding: 0.65rem 0.9rem;
    margin-bottom: 0.5rem;
    color: #1E293B;
    font-size: 0.9rem;
}
</style>
"""


def inject_theme_css() -> None:
    """Inject lightweight scoped CSS for badges and header styling."""
    st.markdown(_CUSTOM_CSS, unsafe_allow_html=True)


def render_hero(title: str, subtitle: str) -> None:
    """Render an HTML-escaped top hero banner."""
    safe_title = html.escape(title)
    safe_subtitle = html.escape(subtitle)
    st.markdown(
        f'<div class="ats-hero"><h1>{safe_title}</h1><p>{safe_subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def render_skill_pills(
    skills: Iterable[str],
    variant: str = "ok",
    empty_text: str = "None",
) -> None:
    """Render HTML-escaped skill pill badges for matched/missing/bonus skills."""
    allowed_variants = {"ok", "miss", "pref", "warn", "bonus"}
    css_variant = variant if variant in allowed_variants else "bonus"
    items = list(skills)
    if not items:
        st.caption(empty_text)
        return
    badges = "".join(
        f'<span class="ats-pill ats-pill-{css_variant}">{html.escape(skill)}</span>'
        for skill in items
    )
    st.markdown(f'<div class="ats-pill-wrap">{badges}</div>', unsafe_allow_html=True)


def render_note_card(text: str) -> None:
    """Render a clean HTML-escaped recommendation callout."""
    st.markdown(f'<div class="ats-note">{html.escape(text)}</div>', unsafe_allow_html=True)
