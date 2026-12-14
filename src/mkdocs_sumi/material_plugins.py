"""Stand-ins for Material for MkDocs' own plugins, so a site that switches keeps building.

With `theme: sumi`, MkDocs looks up `tags` as `sumi/tags` first, so these
plugins answer for Material's built-in ones. Each takes Material's options as
they are, does what Sumi can do with them and logs one line about the rest. A
`material/<name>` entry reaches them too when Material isn't installed
(MkDocs NG 1.11.4+).
"""

from __future__ import annotations

import logging
import posixpath
import re
from typing import TYPE_CHECKING, Any

from mkdocs.config import config_options as c
from mkdocs.config.base import Config
from mkdocs.plugins import BasePlugin
from mkdocs.utils import meta

if TYPE_CHECKING:
    from mkdocs.config.defaults import MkDocsConfig
    from mkdocs.structure.files import Files
    from mkdocs.structure.pages import Page

log = logging.getLogger('mkdocs.plugins.sumi')


class _Options(Config):
    """Accepts whatever Material's plugin accepted: the options are read, not validated."""

    # Declared, so MkDocs leaves `enabled: !ENV CI` (None when unset) to the plugin, as with Material.
    enabled = c.Optional(c.Type(bool))


_noted: set[str] = set()


class MaterialPlugin(BasePlugin[_Options]):
    # Material's `tags` may be listed more than once; the others are harmless twice.
    supports_multiple_instances = True
    name = ''
    note = 'has no Sumi equivalent and is skipped.'

    def load_config(self, options: dict[str, Any], config_file_path: str | None = None):
        self.options = dict(options or {})
        self.config = _Options(config_file_path=config_file_path)
        return [], []

    @property
    def enabled(self) -> bool:
        return self.options.get('enabled', True) is not False

    def on_config(self, config: MkDocsConfig) -> None:
        if self.enabled and self.note and self.name not in _noted:
            _noted.add(self.name)
            log.info(f"Material's '{self.name}' plugin {self.note}")


class BlogPlugin(MaterialPlugin):
    name = 'blog'
    note = ("is read by Sumi's blog: posts, authors, categories, `<!-- more -->`, pagination and the "
            "archive keep working at the same addresses.")

    def on_config(self, config: MkDocsConfig) -> None:
        sumi = config.plugins.get('sumi')
        blog = getattr(getattr(sumi, 'config', None), 'blog', None)
        if blog is not None:
            if not self.enabled:
                blog.enabled = False
            else:
                o = self.options
                if isinstance(o.get('blog_dir'), str) and blog.dir == 'blog':
                    blog.dir = o['blog_dir'].strip('/') or 'blog'
                # Material's pages beside the index keep their addresses: blog/page/2/,
                # blog/category/<name>/ and blog/archive/<year>/.
                if blog.pagination == 12:
                    per = o.get('pagination_per_page', 10)
                    blog.pagination = 0 if o.get('pagination') is False else per if isinstance(per, int) else 10
                if o.get('categories') is False:
                    blog.tag_pages = False
                elif blog.tags_path == 'tags':
                    blog.tags_path = 'category'
                if o.get('archive') is False:
                    blog.archive = False
        super().on_config(config)


class TagsPlugin(MaterialPlugin):
    name = 'tags'
    note = 'is read by Sumi: `<!-- material/tags -->` and `[TAGS]` list the tagged pages.'
    _MARKER = re.compile(r'^[ \t]*(?:<!--\s*material/tags\b.*?-->|\[TAGS\])[ \t]*$', re.M | re.S)

    def on_files(self, files: Files, *, config: MkDocsConfig) -> None:
        self.tags: dict[str, list[tuple[str, str]]] = {}
        if not self.enabled:
            return
        for file in files.documentation_pages():
            try:
                source = file.content_string
            except (OSError, UnicodeDecodeError):
                continue
            body, data = meta.get_data(source)
            tags = data.get('tags')
            if isinstance(tags, str):
                tags = [tags]
            if not isinstance(tags, list):
                continue
            title = data.get('title') or _first_heading(body) or posixpath.splitext(file.name)[0]
            for tag in tags:
                if tag is not None and str(tag).strip():
                    self.tags.setdefault(str(tag).strip(), []).append((str(title), file.src_uri))

    def on_page_markdown(self, markdown: str, *, page: Page, config: MkDocsConfig, files: Files) -> str:
        if not self.enabled or not self._MARKER.search(markdown):
            return markdown
        here = posixpath.dirname(page.file.src_uri)
        lines = []
        for tag in sorted(self.tags, key=str.lower):
            lines.append(f'\n## {tag}\n')
            for title, src in sorted(self.tags[tag], key=lambda t: t[0].lower()):
                href = posixpath.relpath(src, here or '.')
                lines.append(f'- [{title}](<{href}>)')
        listing = '\n'.join(lines).strip() + '\n'
        return self._MARKER.sub(lambda m: listing, markdown, count=1).replace('[TAGS]', '')


def _first_heading(markdown: str) -> str | None:
    m = re.search(r'^#[ \t]+(.+?)[ \t#]*$', markdown, re.M)
    return m.group(1) if m else None


class SocialPlugin(MaterialPlugin):
    name = 'social'
    note = "is skipped: Sumi doesn't draw social cards. Set `theme.social_image` for the image on shared links."


class PrivacyPlugin(MaterialPlugin):
    name = 'privacy'
    note = "is skipped: Sumi's own pages load nothing from other servers."


class OfflinePlugin(MaterialPlugin):
    name = 'offline'
    note = 'is skipped: it has no Sumi equivalent.'


class OptimizePlugin(MaterialPlugin):
    name = 'optimize'
    note = 'is skipped: compress images before adding them, or in your deploy step.'


class GroupPlugin(MaterialPlugin):
    name = 'group'

    @property
    def note(self) -> str:  # type: ignore[override]
        names = [p if isinstance(p, str) else next(iter(p), '') for p in self.options.get('plugins') or []]
        inside = f" with {', '.join(repr(n) for n in names if n)}" if names else ''
        return f'is skipped{inside}: list the plugins you need under `plugins` instead.'


def _simple(plugin_name: str) -> type[MaterialPlugin]:
    return type(f'{plugin_name.title()}Plugin', (MaterialPlugin,), {'name': plugin_name})


InfoPlugin = _simple('info')
MetaPlugin = _simple('meta')
ProjectsPlugin = _simple('projects')
TypesetPlugin = _simple('typeset')
