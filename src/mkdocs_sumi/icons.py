"""Inline SVG icons: Lucide (ISC) for interface icons, Simple Icons (CC0) for brands."""

from __future__ import annotations

import functools
import json
from importlib import resources

from markupsafe import Markup, escape


@functools.cache
def _lucide() -> dict[str, str]:
    return json.loads(resources.files(__package__).joinpath('vendor/icons/lucide.json').read_text('utf-8'))


@functools.cache
def _brands() -> dict[str, str]:
    return json.loads(resources.files(__package__).joinpath('vendor/icons/brands.json').read_text('utf-8'))


def has_icon(name: str) -> bool:
    name = name.removeprefix('lucide-')
    if name.startswith('brand-'):
        return name[6:] in _brands()
    return name in _lucide()


def icon(name: str, cls: str = '', label: str | None = None) -> Markup:
    """Return the icon as inline SVG, or an empty string for an unknown name.

    `name` is a Lucide icon name (`rocket`, `book-open`) or `brand-<slug>` for
    a Simple Icons brand (`brand-github`).
    """
    name = (name or '').removeprefix('lucide-')
    aria = f' role="img" aria-label="{escape(label)}"' if label else ' aria-hidden="true"'
    classes = f'sumi-icon {cls}'.strip()
    if name.startswith('brand-'):
        path = _brands().get(name[6:])
        if path is None:
            return Markup('')
        return Markup(
            f'<svg class="{classes}" viewBox="0 0 24 24" fill="currentColor"{aria}>'
            f'<path d="{path}"/></svg>'
        )
    body = _lucide().get(name)
    if body is None:
        return Markup('')
    return Markup(
        f'<svg class="{classes}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"{aria}>{body}</svg>'
    )


# Material for MkDocs icon shortcodes (`:material-github:`, `:octicons-heart-16:`,
# `:fontawesome-brands-python:`, `:simple-python:`) and the Sumi icon drawn for
# them: the same name in Lucide or the brand set, else one of these.
_MATERIAL_ALIASES = {
    'account': 'user', 'account-group': 'users', 'alert': 'triangle-alert', 'alert-circle': 'circle-alert',
    'api': 'webhook', 'book-open-variant': 'book-open', 'check-circle': 'circle-check', 'clock-fast': 'clock',
    'close': 'x', 'code-braces': 'braces', 'console': 'terminal', 'content-copy': 'copy', 'delete': 'trash-2',
    'email': 'mail', 'envelope': 'mail', 'file-document': 'file-text', 'format-font': 'type',
    'format-list-bulleted': 'list', 'gear': 'settings', 'help-circle': 'circle-help', 'home': 'house',
    'information': 'info', 'language-markdown': 'brand-markdown', 'language-python': 'brand-python',
    'language-rust': 'brand-rust', 'language-go': 'brand-go', 'light-bulb': 'lightbulb',
    'lightning-bolt': 'zap', 'magnify': 'search', 'magnifying-glass': 'search', 'mark-github': 'brand-github',
    'rocket-launch': 'rocket', 'scale-balance': 'scale', 'sync': 'refresh-cw', 'tag-multiple': 'tags',
    'translate': 'languages', 'web': 'globe', 'xmark': 'x',
}
_MATERIAL_PREFIXES = ('material-', 'octicons-', 'fontawesome-brands-', 'fontawesome-solid-',
                      'fontawesome-regular-', 'simple-')
# Material shortcodes with no Sumi icon, collected during a build for one log line.
unknown_material_icons: set[str] = set()


def material_icon(shortcode: str) -> str | None:
    """The Sumi icon name for a Material icon shortcode, or None."""
    prefix = next((p for p in _MATERIAL_PREFIXES if shortcode.startswith(p)), None)
    if prefix is None:
        return None
    name = shortcode[len(prefix):]
    if prefix == 'octicons-':
        name = name.rsplit('-', 1)[0] if name.rsplit('-', 1)[-1] in ('12', '16', '24') else name
    candidates = [f'brand-{name}'] if prefix in ('fontawesome-brands-', 'simple-') else [
        _MATERIAL_ALIASES.get(name, name), name.removesuffix('-outline'), f'brand-{name}']
    return next((c for c in candidates if has_icon(c)), None)
