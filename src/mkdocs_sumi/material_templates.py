"""Template overrides written for Material for MkDocs, read without failing the build.

A site's `custom_dir` often holds Material templates: a `main.html` that
includes Material partials, a giscus `partials/comments.html` that calls
`lang.t()`, a `partials/footer.html` full of `md-` markup. Sumi keeps them
working where it can and otherwise falls back, with one line in the log:

- a Material partial Sumi doesn't have, such as `partials/copyright.html`,
  renders as nothing, and `.icons/<set>/<name>.svg` as the matching Sumi icon;
- `partials/language.html` gives `lang.t()` for Sumi's interface strings;
- an override of a Sumi layout partial (header, footer, table of contents,
  palette, logo, feedback) that is written for Material is set aside for
  Sumi's own, since its markup has no styles in Sumi;
- a template that fills Material blocks Sumi doesn't have, such as `tabs` or
  `hero` in a custom home page, is named in the log, as that part won't show.
"""

from __future__ import annotations

import logging
import os
import re
from typing import TYPE_CHECKING, Any

from jinja2 import BaseLoader, TemplateNotFound

from mkdocs_sumi.icons import icon, material_icon

if TYPE_CHECKING:
    from collections.abc import Callable

    from jinja2 import Environment

log = logging.getLogger('mkdocs.plugins.sumi')

# Sumi's layout partials that Material also has. An override of one of these
# that was written for Material would replace Sumi's markup with Material's.
_LAYOUT_PARTIALS = {f'partials/{n}.html' for n in ('header', 'footer', 'toc', 'palette', 'logo', 'feedback')}
_MATERIAL_MARKERS = ('lang.t(', 'partials/language.html', 'class="md-', "class='md-", '__md_')

# Material's `lang.t()` keys and Sumi's strings for them.
_LANG_KEYS = {
    'meta.comments': 'comments', 'search.placeholder': 'search', 'source': 'repository',
    'toc': 'on_this_page', 'header': 'back_to_top', 'footer.previous': 'previous', 'footer.next': 'next',
    'action.edit': 'edit_page', 'action.view': 'view_source',
}
_BLOCK_RE = re.compile(r'{%-?\s*block\s+(\w+)')
# Notes already logged in this build.
noted: set[str] = set()
_LANGUAGE_STUB = '{%- macro t(key) -%}{{ sumi_material_t(key) }}{%- endmacro -%}'


def material_t(translate: Callable[[str], str]) -> Callable[[str], str]:
    """`lang.t(key)` for Material keys: Sumi's string where there is one, else the key in words."""

    def t(key: Any) -> str:
        key = str(key)
        if key in _LANG_KEYS:
            return translate(_LANG_KEYS[key])
        return key.rsplit('.', 1)[-1].replace('_', ' ').replace('-', ' ').capitalize()

    return t


def material_lang(t: Callable[[str], str]) -> type:
    """Material's `lang` template global, whose `lang.t(key)` is `t`.

    A class rather than an object, so that `mkdocs serve` sees the same global in
    every rebuild and keeps reusing the HTML of unchanged pages."""
    return type('MaterialLang', (), {'t': staticmethod(t), '__module__': __name__})


class MaterialFallbackLoader(BaseLoader):
    def __init__(self, loader: BaseLoader, theme_dir: str, custom_dirs: list[str]):
        self.loader = loader
        self.theme_dir = os.path.abspath(theme_dir)
        self.custom_dirs = [os.path.abspath(d) for d in custom_dirs]
        self._blocks: set[str] | None = None

    def _note(self, template: str, message: str) -> None:
        if template not in noted:
            noted.add(template)
            log.info(message)

    def _sumi_blocks(self) -> set[str]:
        if self._blocks is None:
            self._blocks = set()
            for root, _, names in os.walk(self.theme_dir):
                for name in names:
                    if name.endswith('.html'):
                        with open(os.path.join(root, name), encoding='utf-8') as fh:
                            self._blocks.update(_BLOCK_RE.findall(fh.read()))
        return self._blocks

    def get_source(self, environment: Environment, template: str):
        try:
            source, filename, uptodate = self.loader.get_source(environment, template)
        except TemplateNotFound:
            stub = self._stub(template)
            if stub is None:
                raise
            return stub, None, lambda: True
        custom = bool(filename) and any(os.path.abspath(filename).startswith(d + os.sep) for d in self.custom_dirs)
        if custom and not template.startswith('partials/'):
            missing = sorted(set(_BLOCK_RE.findall(source)) - self._sumi_blocks())
            if missing:
                self._note(template, f"'{template}' in custom_dir fills Material blocks Sumi doesn't have "
                                     f"({', '.join(missing)}), so that part isn't shown. "
                                     'See https://sumi.mkdocs-ng.org/docs/customize/overrides/')
        if (custom and template in _LAYOUT_PARTIALS
                and any(marker in source for marker in _MATERIAL_MARKERS)):
            own = os.path.join(self.theme_dir, *template.split('/'))
            self._note(template, f"'{template}' in custom_dir is written for Material, so Sumi uses its own. "
                                 'See https://sumi.mkdocs-ng.org/docs/customize/overrides/')
            with open(own, encoding='utf-8') as fh:
                return fh.read(), own, lambda: True
        return source, filename, uptodate

    def _stub(self, template: str) -> str | None:
        if template == 'partials/language.html':
            return _LANGUAGE_STUB
        if template.startswith('.icons/') and template.endswith('.svg'):
            name = material_icon(template[len('.icons/'):-len('.svg')].replace('/', '-'))
            return str(icon(name)) if name else ''
        if template.startswith('partials/'):
            self._note(template, f"Material's '{template}' has no Sumi equivalent and is left out.")
            return ''
        return None

    def list_templates(self) -> list[str]:
        return self.loader.list_templates()
