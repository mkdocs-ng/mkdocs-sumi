"""The Sumi plugin: Markdown components, blog, print edition and AI-friendly outputs.

The theme needs this plugin. Enable both:

    theme:
      name: sumi
    plugins:
      - search
      - sumi
"""

from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
import posixpath
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from html import unescape
from html.parser import HTMLParser
from importlib import resources
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, unquote, urlsplit

import yaml
from jinja2 import BaseLoader, pass_context
from markupsafe import Markup

from mkdocs import utils
from mkdocs.config import base
from mkdocs.config import config_options as c
from mkdocs.exceptions import PluginError
from mkdocs.plugins import BasePlugin, CombinedEvent, event_priority
from mkdocs.structure.files import File, Files
from mkdocs.structure.nav import Navigation, Section
from mkdocs.structure.pages import Page

from mkdocs_sumi import material as material_config
from mkdocs_sumi.i18n import STRINGS, format_date, is_rtl, og_locale, translator
from mkdocs_sumi.icons import has_icon, icon, unknown_material_icons
from mkdocs_sumi import material_templates
from mkdocs_sumi.material_templates import MaterialFallbackLoader, material_lang, material_t

if TYPE_CHECKING:
    from jinja2 import Environment

    from mkdocs.config.defaults import MkDocsConfig

log = logging.getLogger('mkdocs.plugins.sumi')
_GLOSSARY_RE = re.compile(r'^\*\[([^\]\n]+)\]:[ \t]*(.*?)[ \t]*$', re.M)
_THEME_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), 'theme'))

_CJK_RE = re.compile(r'[぀-ヿ㐀-䶿一-鿿가-힯]')
_WORD_RE = re.compile(r'[A-Za-z0-9_\'-]+')
_MORE_RE = re.compile(r'<!--\s*more\s*-->', re.I)
_EXCERPT_TITLE_RE = re.compile(r'^\s*<h1\b[^>]*>.*?</h1>', re.S)
_HEADERLINK_RE = re.compile(r'<a class="headerlink"[^>]*>.*?</a>', re.S)
_TAG_RE = re.compile(r'<[^>]+>')
_URL_ATTR_RE = re.compile(r'(?P<attr>\s(?:href|src))="(?P<url>[^"]*)"')

# Where `theme.share` sends a page: the link name, its address and its icon,
# with {url} (the page), {title} and {text} (title and address)
# percent-encoded. A name with no address is a button that sumi.js handles,
# or (qr, wechat) a QR code of the page drawn when the site is built.
SHARE_TARGETS: dict[str, tuple[str, str, str]] = {
    'x': ('X', 'https://x.com/intent/post?text={title}&url={url}', 'brand-x'),
    'bluesky': ('Bluesky', 'https://bsky.app/intent/compose?text={text}', 'brand-bluesky'),
    # Mastodon's own share page asks for the reader's server; after `#` the
    # text stays in the browser.
    'mastodon': ('Mastodon', 'https://share.joinmastodon.org/#text={text}', 'brand-mastodon'),
    'threads': ('Threads', 'https://www.threads.com/intent/post?text={title}&url={url}', 'brand-threads'),
    'linkedin': ('LinkedIn', 'https://www.linkedin.com/sharing/share-offsite/?url={url}', 'brand-linkedin'),
    'facebook': ('Facebook', 'https://www.facebook.com/sharer/sharer.php?u={url}', 'brand-facebook'),
    'reddit': ('Reddit', 'https://www.reddit.com/submit?url={url}&title={title}', 'brand-reddit'),
    'hackernews': ('Hacker News', 'https://news.ycombinator.com/submitlink?u={url}&t={title}', 'brand-ycombinator'),
    'telegram': ('Telegram', 'https://t.me/share/url?url={url}&text={title}', 'brand-telegram'),
    'whatsapp': ('WhatsApp', 'https://wa.me/?text={text}', 'brand-whatsapp'),
    'weibo': ('share_weibo', 'https://service.weibo.com/share/share.php?url={url}&title={title}', 'brand-sinaweibo'),
    'email': ('share_email', 'mailto:?subject={title}&body={url}', 'mail'),
    # WeChat has no share page: a reader scans the page's QR code with it.
    'wechat': ('share_wechat', '', 'brand-wechat'),
    'qr': ('share_qr', '', 'qr-code'),
    'copy': ('copy_link', '', 'link'),
    'native': ('share_more', '', 'share'),
}


class _BlogConfig(base.Config):
    enabled = c.Type(bool, default=True)
    dir = c.Type(str, default='blog')
    feed = c.Type(bool, default=True)
    feed_items = c.Type(int, default=20)
    authors = c.Type(dict, default={})
    layout = c.Choice(['list', 'cards'], default='list')
    # Posts per page of the index: blog/page/2/ and on. 0 (the default) keeps every post on one page.
    pagination = c.Type(int, default=0)
    # A page per tag (blog/tags/<tag>/) and one listing every tag.
    tag_pages = c.Type(bool, default=True)
    tags_path = c.Type(str, default='tags')
    # A page per author (blog/author/<id>/).
    author_pages = c.Type(bool, default=True)
    # Every post by year (blog/archive/) and a page per year (blog/archive/2026/).
    archive = c.Type(bool, default=True)


class _PrintConfig(base.Config):
    enabled = c.Type(bool, default=True)
    path = c.Type(str, default='print/')


class SumiConfig(base.Config):
    language = c.Optional(c.Type(str))
    math = c.Type(bool, default=True)
    mermaid = c.Type(bool, default=True)
    echarts = c.Type(bool, default=True)
    markmap = c.Type(bool, default=True)
    markdown_copy = c.Type(bool, default=True)
    copy_formatted = c.Type(bool, default=True)
    assistant_links = c.ListOfItems(c.Choice(['chatgpt', 'claude']), default=[])
    git_dates = c.Type(bool, default=False)
    robots_txt = c.Type(bool, default=True)
    glossary = c.Optional(c.Type(str))
    blog = c.SubConfig(_BlogConfig)
    print = c.SubConfig(_PrintConfig)


@dataclass
class Post:
    page: Page
    date: datetime.datetime
    updated: datetime.datetime | None = None
    authors: list[dict[str, str]] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    excerpt: str = ''
    reading_time: int = 1

    @property
    def title(self) -> str:
        return self.page.title or ''

    @property
    def url(self) -> str:
        return self.page.url


def _parse_date(value: Any) -> datetime.datetime | None:
    if isinstance(value, dict):
        value = value.get('created') or next(iter(value.values()), None)
    if isinstance(value, datetime.datetime):
        return value
    if isinstance(value, datetime.date):
        return datetime.datetime(value.year, value.month, value.day)
    if isinstance(value, str):
        try:
            return datetime.datetime.fromisoformat(value.strip())
        except ValueError:
            return None
    return None


def reading_minutes(text: str) -> int:
    """Estimate reading time: 230 Latin words or 400 CJK characters per minute."""
    cjk = len(_CJK_RE.findall(text))
    words = len(_WORD_RE.findall(_CJK_RE.sub(' ', text)))
    return max(1, round(words / 230 + cjk / 400))


class SumiPlugin(BasePlugin[SumiConfig]):
    supports_multiple_instances = False

    def __init__(self) -> None:
        super().__init__()
        self.features: dict[str, set[str]] = {}
        self.contents: dict[str, str] = {}
        self.posts: list[Post] = []
        self.git_dates: dict[str, datetime.datetime] = {}
        self.nav: Navigation | None = None
        self.files: Files | None = None
        self._glossary_path: str | None = None
        self._glossary_text = ''
        self.language = 'en'
        self.authors: dict[str, dict[str, str]] = {}
        self.blog_index: str | None = None
        self.blog_urls: dict[str, Any] = {}
        self.fields: dict[str, list[dict[str, str]]] = {}
        self.theme_dirs: list[str] = []

    # -- configuration -------------------------------------------------------

    @event_priority(100)
    def _on_config_early(self, config: MkDocsConfig) -> None:
        # Before other plugins: Material's own (with Material installed) render
        # its templates from `on_config`, which Sumi's template fallbacks catch.
        if config.theme.name == 'sumi':
            self.theme_dirs = list(config.theme.dirs)
            self._patch_get_env(config)

    def _on_config(self, config: MkDocsConfig) -> MkDocsConfig:
        if config.theme.name != 'sumi':
            log.warning("The 'sumi' plugin is meant to be used with 'theme: sumi'.")
        else:
            # A site that comes from Material keeps its palette, tabs and versions.
            material_config.adapt_theme(config.theme, config.extra)
            style = config.theme.get('style')
            if style not in (None, 'sumi', 'paper', 'github'):
                log.warning("Sumi: theme.style '%s' is not one of sumi, paper or github; the default style is used.", style)
            share = config.theme.get('share')
            if share and not isinstance(share, list):
                log.warning("Sumi: theme.share should be a list, such as [x, linkedin, copy].")
            for name in share if isinstance(share, list) else []:
                if name not in SHARE_TARGETS:
                    log.warning("Sumi: theme.share has '%s', which is not one of %s.", name, ', '.join(SHARE_TARGETS))
        # `theme.language` is what Material calls it: honour it so a site that
        # switches themes keeps its interface language. On a multi-language
        # site MkDocs NG sets `locale` for each language, so that one wins.
        material = None if config.get('languages') else config.theme.get('language')
        self.language = str(self.config.language or material or config.theme.get('locale') or 'en')
        exts = config.markdown_extensions
        names = set(exts)
        for name in ('abbr', 'attr_list', 'admonition', 'footnotes', 'def_list', 'md_in_html', 'tables', 'toc'):
            if name not in names and f'markdown.extensions.{name}' not in names:
                exts.append(name)
        self._glossary_path, self._glossary_text = None, ''
        if self.config.glossary:
            self._load_glossary(config)
        highlighters = {'pymdownx.highlight', 'pymdownx.superfences', 'codehilite', 'markdown.extensions.codehilite'}
        if not names & highlighters:
            exts.append('codehilite')
            config.mdx_configs.setdefault('codehilite', {}).update(
                {'css_class': 'highlight', 'guess_lang': False, 'pygments_lang_class': True})
        if 'fenced_code' not in names and 'pymdownx.superfences' not in names:
            exts.append('fenced_code')
        toc = config.mdx_configs.setdefault('toc', {})
        toc.setdefault('permalink', '#')
        if 'mkdocs_sumi.markdown.extension' not in exts:
            exts.append('mkdocs_sumi.markdown.extension')
        global _MD_LANGUAGE
        _MD_LANGUAGE = self.language
        config.mdx_configs['mkdocs_sumi.markdown.extension'] = {
            'language': self.language, 'math': self.config.math, 'mermaid': self.config.mermaid,
            'echarts': self.config.echarts, 'markmap': self.config.markmap}
        if self.config.git_dates:
            # On a multi-language site (MkDocs NG 1.11+), untranslated pages come
            # from the default language's docs_dir.
            languages = config.get('languages') or ()
            dirs = [config.docs_dir] + [lang.docs_dir for lang in languages if getattr(lang, 'docs_dir', None)]
            self.git_dates = _git_dates(list(dict.fromkeys(dirs)))
        self.authors = dict(self.config.blog.authors)
        return config

    on_config = CombinedEvent(_on_config_early, _on_config)

    def on_pre_build(self, *, config: MkDocsConfig) -> None:
        self.features.clear()
        self.contents.clear()
        self.posts.clear()
        self.blog_index = None
        self.blog_urls = {}
        self.fields.clear()
        unknown_material_icons.clear()
        material_templates.noted.clear()

    # -- blog ------------------------------------------------------------------

    def _blog_dir(self) -> str:
        return self.config.blog.dir.strip('/')

    def _is_post(self, file: File) -> bool:
        d = self._blog_dir()
        return (self.config.blog.enabled and file.is_documentation_page()
                and file.src_uri.startswith(d + '/') and file.src_uri != f'{d}/index.md'
                and not posixpath.basename(file.src_uri).startswith(('index.', 'README.')))

    def _load_glossary(self, config: MkDocsConfig) -> None:
        """`glossary:` names a Markdown file of abbreviations (`*[HTML]: Hyper Text Markup Language`)
        that every page knows, so a term gets its explanation wherever it is written."""
        base_dir = os.path.dirname(config.config_file_path or '') or os.getcwd()
        path = os.path.normpath(os.path.join(base_dir, self.config.glossary))
        try:
            with open(path, encoding='utf-8-sig') as f:
                text = f.read()
        except OSError:
            log.warning("Sumi: the glossary file '%s' could not be read.", self.config.glossary)
            return
        self._glossary_path = path
        terms = dict(_GLOSSARY_RE.findall(text))
        name = 'markdown.extensions.abbr' if 'markdown.extensions.abbr' in config.markdown_extensions else 'abbr'
        from markdown.extensions.abbr import AbbrExtension

        if 'glossary' in AbbrExtension().getConfigs():
            opts = config.mdx_configs.setdefault(name, {})
            opts['glossary'] = {**terms, **(opts.get('glossary') or {})}
        else:  # Markdown before 3.7 has no `glossary` option: add the lines to each page instead.
            self._glossary_text = '\n\n' + '\n'.join(f'*[{k}]: {v}' for k, v in terms.items()) + '\n'

    def on_serve(self, server, *, config: MkDocsConfig, builder):
        if self._glossary_path:
            server.watch(self._glossary_path)
        return server

    def on_files(self, files: Files, *, config: MkDocsConfig) -> Files:
        self.files = files
        if self._glossary_path:
            # A glossary kept in the docs folder is not a page of its own.
            for f in list(files):
                if os.path.normpath(f.abs_src_path or '') == self._glossary_path:
                    files.remove(f)
        self._page_urls = None
        if self.config.print.enabled:
            # A placeholder, so pages can link to the print edition; written in on_post_build.
            target = self.config.print.path.strip('/') + '/index.html'
            if files.get_file_from_path(target) is None:
                files.append(File.generated(config, target, content=''))
        if not self.config.blog.enabled or not any(self._is_post(f) for f in files):
            return files
        d = self._blog_dir()
        from mkdocs.structure.files import InclusionLevel

        for f in files:
            if self._is_post(f) and f.inclusion == InclusionLevel.INCLUDED:
                f.inclusion = InclusionLevel.NOT_IN_NAV
            if self._is_post(f):
                # posts/2026-11-01-hello.md -> blog/2026/11/01/hello/
                m = _POST_NAME_RE.match(posixpath.basename(f.src_uri))
                if m:
                    slug = posixpath.join(d, m['y'], m['m'], m['d'], m['slug'])
                    f.dest_uri = slug + ('/index.html' if config.use_directory_urls else '.html')
                    f.__dict__.pop('url', None)
                    f.__dict__.pop('abs_dest_path', None)
        authors_file = _source_path(files, config, posixpath.join(d, '.authors.yml'))
        if os.path.isfile(authors_file):
            with open(authors_file, encoding='utf-8') as fh:
                data = yaml.safe_load(fh) or {}
            self.authors.update(data.get('authors', data))
        self.blog_index = f'{d}/index.md'
        if files.get_file_from_path(self.blog_index) is None:
            title = translator(self.language)('blog')
            files.append(File.generated(config, self.blog_index,
                                        content=f'---\ntemplate: blog.html\n---\n\n# {title}\n'))
        self._blog_listings(files, config)
        return files

    def _blog_listings(self, files: Files, config: MkDocsConfig) -> None:
        """Add the pages that list posts: more index pages, tags, authors and the archive."""
        from mkdocs.structure.files import InclusionLevel
        from mkdocs.utils.meta import get_data

        blog = self.config.blog
        d = self._blog_dir()
        t = translator(self.language)
        posts = []
        for f in files:
            if not self._is_post(f) or f.inclusion.is_excluded():
                continue
            try:
                meta = get_data(f.content_string)[1]
            except Exception:  # noqa: BLE001 - an unreadable post is reported when it is built
                continue
            if meta.get('draft'):
                continue
            authors = meta.get('authors') or meta.get('author') or []
            posts.append(SimpleNamespace(
                date=_parse_date(meta.get('date')) or _file_date(f),
                tags=_tag_list(meta.get('tags') or meta.get('categories')),
                authors=[a for a in ([authors] if isinstance(authors, str) else authors) if isinstance(a, str)]))
        index = files.get_file_from_path(self.blog_index)
        title = t('blog')
        if index is not None:
            body, meta = get_data(index.content_string)
            heading = re.search(r'^#[ \t]+(.+?)[ \t#]*$', body, re.M)
            title = str(meta.get('title') or (heading.group(1) if heading else title))

        def add(path: str, kind: str, heading: str, value: Any = None, page_title: str | None = None) -> str | None:
            f = files.get_file_from_path(path)
            if f is None:
                listing = json.dumps({'kind': kind, 'value': value, 'heading': heading}, ensure_ascii=False)
                # The title is front matter, not a `#` heading, so a tag such as `C#` stays whole.
                f = File.generated(config, path, content=(
                    f'---\ntemplate: blog.html\ntitle: {json.dumps(page_title or heading, ensure_ascii=False)}\n'
                    f'blog_listing: {listing}\n---\n'))
                f.inclusion = InclusionLevel.NOT_IN_NAV
                files.append(f)
            return f.url

        urls: dict[str, Any] = {'pages': [index.url if index else None], 'tags': {}, 'authors': {}, 'years': {}}
        per = max(0, blog.pagination)
        if per and len(posts) > per:
            total = -(-len(posts) // per)
            for k in range(2, total + 1):
                # The page's own <title> says which page it is; its heading is the blog's.
                urls['pages'].append(add(f'{d}/page/{k}/index.md', 'page', title, k,
                                         f"{title} · {t('page_of', n=k, total=total)}"))
        if blog.tag_pages:
            tags = sorted({tag for p in posts for tag in p.tags}, key=str.lower)
            path = blog.tags_path.strip('/') or 'tags'
            if tags:
                urls['tags_index'] = add(f'{d}/{path}/index.md', 'tags', t('tags'))
            used: set[str] = set()
            for tag in tags:
                slug = _slug(tag, used)
                urls['tags'][tag] = add(f'{d}/{path}/{slug}/index.md', 'tag', tag, tag)
        if blog.author_pages:
            used = set()
            for author in sorted({a for p in posts for a in p.authors}):
                info = self.authors.get(author) or {}
                name = str(info.get('name') or author) if isinstance(info, dict) else author
                urls['authors'][author] = add(f'{d}/author/{_slug(author, used)}/index.md', 'author', name, author)
        if blog.archive and posts:
            urls['archive'] = add(f'{d}/archive/index.md', 'archive', t('archive'))
            for year in sorted({p.date.year for p in posts}, reverse=True):
                urls['years'][year] = add(f'{d}/archive/{year}/index.md', 'year', str(year), year)
        self.blog_urls = urls

    def on_nav(self, nav: Navigation, *, config: MkDocsConfig, files: Files) -> Navigation:
        self.nav = nav
        self._nav_json: str | None = None
        if self.blog_index and config.nav is None:
            # Keep posts out of the sidebar: the blog section shows its index only.
            def prune(items: list) -> list:
                out = []
                for item in items:
                    if isinstance(item, Section):
                        index = next((ch for ch in item.children if isinstance(ch, Page)
                                      and ch.file.src_uri == self.blog_index), None)
                        if index is not None:
                            index.parent = item.parent
                            out.append(index)
                            continue
                        item.children = prune(item.children)
                    out.append(item)
                return out

            nav.items = prune(nav.items)
            pages = _pages_in(nav.items)
            for i, page in enumerate(pages):
                page.previous_page = pages[i - 1] if i else None
                page.next_page = pages[i + 1] if i + 1 < len(pages) else None
        return nav

    def on_page_markdown(self, markdown: str, *, page: Page, config: MkDocsConfig, files: Files) -> str:
        self._files = files
        template = page.meta.get('template')
        if template in ('landing.html', 'blog.html'):
            page.meta.setdefault('layout', template[:-5])
        if self.blog_index and page.file.src_uri == self.blog_index:
            page.meta.setdefault('template', 'blog.html')
            page.meta.setdefault('layout', 'blog')
        elif self.blog_index and self._is_post(page.file):
            page.meta.setdefault('template', 'blog-post.html')
            date = _parse_date(page.meta.get('date')) or _file_date(page.file)
            meta_authors = page.meta.get('authors') or page.meta.get('author') or []
            if isinstance(meta_authors, str):
                meta_authors = [meta_authors]
            authors = []
            for a in meta_authors:
                info = self.authors.get(a, {'name': a}) if isinstance(a, str) else a
                authors.append({'id': a if isinstance(a, str) else info.get('name', ''), **info})
            tags = _tag_list(page.meta.get('tags') or page.meta.get('categories'))
            if not page.meta.get('draft'):
                self.posts.append(Post(page=page, date=date, updated=_parse_date(page.meta.get('updated')),
                                       authors=authors, tags=tags,
                                       reading_time=reading_minutes(markdown)))
        page.meta.setdefault('reading_time', reading_minutes(markdown))
        return markdown + self._glossary_text if self._glossary_text else markdown

    # -- content ---------------------------------------------------------------

    @event_priority(50)
    def _on_page_content_early(self, html: str, *, page: Page, config: MkDocsConfig, files: Files) -> None:
        # Before `llms_txt` writes the page's Markdown copy.
        if page.meta.get('template') == 'landing.html' and page.markdown is not None:
            from mkdocs_sumi.landing import landing_markdown

            for key, kind in (('hero', dict), ('sections', list)):
                if page.meta.get(key) is not None and not isinstance(page.meta[key], kind):
                    raise PluginError(
                        f"Landing page '{page.file.src_uri}': '{key}' must be a "
                        f"{'mapping' if kind is dict else 'list'}, got: {page.meta[key]!r}")

            body = re.sub(r'^\s*#\s+[^\n]*\n', '', page.markdown, count=1) if getattr(page, 'content_title', None) else page.markdown
            page.markdown = landing_markdown(page.meta, body, getattr(page, 'content_title', None))

    def _on_page_content(self, html: str, *, page: Page, config: MkDocsConfig, files: Files) -> str:
        subtitle = page.meta.get('subtitle')
        if subtitle and page.meta.get('template') != 'landing.html':
            # A line under the page title, like a standfirst: `subtitle:` in front matter.
            lead = f'<p class="sumi-subtitle">{_inline_markdown(subtitle)}</p>'
            m = re.search(r'</h1>', html)
            html = html[: m.end()] + lead + html[m.end():] if m else lead + html
        feats = set()
        if 'class="mermaid"' in html:
            feats.add('mermaid')
        if 'sumi-math' in html or 'class="arithmatex"' in html:
            feats.add('math')
        if 'class="sumi-chart"' in html:
            feats.add('echarts')
        if 'class="sumi-markmap"' in html:
            feats.add('markmap')
        if 'sumi-tabs' in html or 'tabbed-set' in html:
            feats.add('tabs')
        self.features[page.file.src_uri] = feats
        self.contents[page.file.src_uri] = html
        if 'class="sumi-field-link"' in html:
            self.fields[page.url] = _field_entries(html)
        else:
            self.fields.pop(page.url, None)
        for post in self.posts:
            if post.page is page:
                m = _MORE_RE.search(html)
                if m:
                    # The post's own title is shown above its excerpt: leave it out, and the
                    # headings' permalink signs with it.
                    excerpt = _EXCERPT_TITLE_RE.sub('', html[: m.start()], count=1)
                    post.excerpt = _HEADERLINK_RE.sub('', excerpt)
                else:
                    para = re.search(r'<p>.*?</p>', html, re.S)
                    post.excerpt = para.group(0) if para else ''
        if (self.config.markdown_copy and 'llms_txt' not in config.plugins
                and not page.file.inclusion.is_excluded() and page.markdown is not None):
            try:
                from mkdocs.contrib.llms_txt import markdown_path, page_markdown
            except ImportError:  # MkDocs NG before 1.9
                markdown_path, page_markdown = _markdown_path, _page_markdown

            utils.write_file(page_markdown(page).encode('utf-8'),
                             os.path.join(config.site_dir, markdown_path(page)))
        return html

    on_page_content = CombinedEvent(_on_page_content_early, _on_page_content)

    def _markdown_url(self, page: Page, config: MkDocsConfig) -> str | None:
        if 'llms_txt' not in config.plugins and not self.config.markdown_copy:
            return None
        if page.file.generated_by:
            return None
        return quote(posixpath.splitext(page.file.src_uri)[0] + '.md')

    def _landing_links(self, page: Page) -> None:
        """Point `link: guide.md` in landing front matter at the page built from it.

        Runs after the page's Markdown copy is written, so that copy keeps the
        `.md` links, which lead to the other Markdown copies.
        """
        files = getattr(self, '_files', None)
        if files is None or page.meta.get('template') != 'landing.html':
            return
        hero = page.meta.get('hero')
        groups = [hero.get('actions')] if isinstance(hero, dict) else []
        for s in page.meta.get('sections') or []:
            if isinstance(s, dict):
                groups += [s.get('actions'), s.get('items')]
                # Cards, and items of a section of your own (type: include), carry buttons too.
                groups += [i.get('actions') for i in s.get('items') or [] if isinstance(i, dict)]
        for group in groups:
            for item in group if isinstance(group, list) else []:
                if isinstance(item, dict) and isinstance(item.get('link'), str):
                    item['link'] = _doc_link(item['link'], page, files)
        # Markdown links inside text fields (`[Guide](guide.md)`) are rendered
        # without MkDocs' link resolution, so resolve them here as well.
        for key in ('hero', 'sections'):
            if key in page.meta:
                page.meta[key] = _text_links(page.meta[key], page, files)

    def on_page_context(self, context: dict, *, page: Page, config: MkDocsConfig, nav: Navigation) -> dict:
        self._landing_links(page)
        ctx: dict[str, Any] = {
            'features': sorted(self.features.get(page.file.src_uri, set())),
            'markdown_url': self._markdown_url(page, config),
            'llms_txt': 'llms_txt' in config.plugins,
            'assistant_links': self.config.assistant_links,
            'copy_formatted': self.config.copy_formatted,
            'last_updated': self.git_dates.get(os.path.normcase(os.path.realpath(page.file.abs_src_path)))
            if page.file.abs_src_path else None,
            'reading_time': page.meta.get('reading_time'),
            'print_url': self.config.print.path if self.config.print.enabled else None,
            'is_post': False,
        }
        if self.blog_index:
            posts = sorted(self.posts, key=lambda p: p.date, reverse=True)
            ctx['posts'] = posts
            index = self.files.get_file_from_path(self.blog_index) if self.files else None
            ctx['blog_index_url'] = index.url if index else None
            tags: dict[str, int] = {}
            for p in posts:
                for tag in p.tags:
                    tags[tag] = tags.get(tag, 0) + 1
            ctx['tags'] = sorted(tags.items(), key=lambda kv: (-kv[1], kv[0].lower()))
            for i, p in enumerate(posts):
                if p.page is page:
                    ctx['is_post'] = True
                    ctx['post'] = p
                    ctx['newer'] = posts[i - 1] if i > 0 else None
                    ctx['older'] = posts[i + 1] if i + 1 < len(posts) else None
            ctx['feed_url'] = f'{self._blog_dir()}/feed.xml' if self.config.blog.feed else None
            ctx['blog_urls'] = self.blog_urls
            if page.meta.get('template') == 'blog.html':
                ctx['listing'] = self._listing(page, posts)
            ctx['blog_layout'] = page.meta.get('blog_layout') or self.config.blog.layout
        if page.meta.get('template') == 'releases.html':
            ctx['releases'] = self._releases(page, config)
        ctx['header_links'] = self._header_links(page, config)
        ctx['header_button'] = self._header_button(page, config)
        ctx['repo_stars'] = _repo_stars(config)
        ctx['translations'] = self._translations(page, config, context.get('i18n'))
        ctx['suggest'] = self._language_suggestions(page, config, context.get('i18n'))
        ctx['feedback'] = self._feedback(page, config)
        ctx['comments'] = self._comments(page, config)
        ctx['share'] = self._share(page, config, ctx['is_post'])
        ctx.update(self._seo(page, config, ctx))
        ctx.update(self._nav_context())
        ctx['strings_json'] = Markup(self._strings())
        context['sumi'] = ctx
        return context

    def _listing(self, page: Page, posts: list[Post]) -> dict[str, Any]:
        """The posts a blog listing page shows, and the links to the pages beside it."""
        meta = page.meta.get('blog_listing')
        kind, value = (meta.get('kind'), meta.get('value')) if isinstance(meta, dict) else ('page', 1)
        urls = self.blog_urls
        out: dict[str, Any] = {'kind': kind, 'value': value, 'posts': posts,
                               'heading': meta.get('heading') if isinstance(meta, dict) else None}
        if kind == 'page':
            pages = urls.get('pages') or [None]
            k = value if isinstance(value, int) and value >= 1 else 1
            per = self.config.blog.pagination
            if per > 0 and len(pages) > 1:
                out['posts'] = posts[(k - 1) * per: k * per]
                out['page'], out['pages'] = k, len(pages)
                out['newer_url'] = pages[k - 2] if k > 1 else None
                out['older_url'] = pages[k] if k < len(pages) else None
        elif kind == 'tag':
            out['posts'] = [p for p in posts if value in p.tags]
        elif kind == 'author':
            out['posts'] = [p for p in posts if any(a.get('id') == value for a in p.authors)]
            info = self.authors.get(value)
            out['author'] = {'id': value, **info} if isinstance(info, dict) else {'id': value, 'name': value}
        elif kind == 'year':
            out['posts'] = [p for p in posts if p.date.year == value]
        if kind in ('archive', 'year'):
            years: dict[int, list[Post]] = {}
            for p in out['posts']:
                years.setdefault(p.date.year, []).append(p)
            out['years'] = list(years.items())
        if kind == 'tags':
            counts: dict[str, int] = {}
            for p in posts:
                for tag in p.tags:
                    counts[tag] = counts.get(tag, 0) + 1
            out['tags'] = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))
        return out

    def on_template_context(self, context: dict, *, template_name: str, config: MkDocsConfig) -> dict:
        """The 404 page has no page of its own: give it the interface strings and the page list."""
        if template_name == '404.html' and 'sumi' not in context:
            context['sumi'] = {**self._nav_context(), 'strings_json': Markup(self._strings())}
        return context

    def _header_link(self, item: Any, page: Page) -> dict[str, Any] | None:
        """One `theme.header_links` entry (or the `header_button`), resolved for `page`.

        `link` is a URL, a path from the site root such as `guide/`, or a Markdown
        file such as `guide.md#install`. `path` is the site-root path the link
        leads to, used to tell whether it is the current section; links to
        other sites, to an anchor and to other schemes have none.
        """
        if not isinstance(item, dict) or not item.get('text') or not item.get('link'):
            return None
        link = str(item['link'])
        parts = urlsplit(link)
        # Site-wide, so a Markdown file is a path from the docs root, not from the page.
        if (self.files is not None and not parts.scheme and not parts.netloc and not link.startswith('/')
                and utils.is_markdown_file(parts.path)):
            target = self.files.get_file_from_path(posixpath.normpath(unquote(parts.path)))
            if target is not None and target.is_documentation_page():
                link = target.url + (f'?{parts.query}' if parts.query else '') + (f'#{parts.fragment}' if parts.fragment else '')
            else:
                log.warning(f"sumi: the header link '{link}' leads to no documentation file.")
            parts = urlsplit(link)
        if parts.scheme or parts.netloc or link.startswith(('/', '#')):
            return {'text': item['text'], 'href': link, 'external': bool(parts.scheme in ('http', 'https')),
                    'path': None, 'match': []}
        target = '' if parts.path in ('', '.', './') else parts.path
        href = utils.get_relative_url(target, page.url)
        if (not target or target.endswith('/')) and not href.endswith('/'):
            href += '/'
        href += (f'?{parts.query}' if parts.query else '') + (f'#{parts.fragment}' if parts.fragment else '')
        match = item.get('match') or []
        if isinstance(match, str):
            match = [match]
        # A link to an anchor on another page leads into that page, not to a section.
        path = None if parts.fragment else target
        return {'text': item['text'], 'href': href, 'external': False, 'path': path,
                'match': [str(m).lstrip('/') for m in match]}

    def _header_links(self, page: Page, config: MkDocsConfig) -> list[dict[str, Any]]:
        """`theme.header_links` for `page`, the one for the current section marked `active`.

        A link is current when the page's URL starts with the link's path or with
        one of its `match` prefixes; the longest such prefix wins, and a link to
        the homepage is current only on the homepage.
        """
        items = config.theme.get('header_links') or []
        links = [link for link in (self._header_link(i, page) for i in items if isinstance(items, list)) if link]
        best, best_len = None, -1
        for link in links:
            for prefix in ([link['path']] if link['path'] is not None else []) + link['match']:
                hit = page.url == '' if prefix == '' else page.url.startswith(prefix)
                if hit and len(prefix) > best_len:
                    best, best_len = link, len(prefix)
        for link in links:
            link['active'] = link is best
        return links

    def _header_button(self, page: Page, config: MkDocsConfig) -> dict[str, Any] | None:
        return self._header_link(config.theme.get('header_button'), page)

    def _feedback(self, page: Page, config: MkDocsConfig) -> dict[str, Any] | None:
        """The "Was this page helpful?" widget: Material's `extra.analytics.feedback`, or `theme.feedback`."""
        analytics = (config.extra or {}).get('analytics') or {}
        conf = analytics.get('feedback') if isinstance(analytics, dict) else None
        if conf is None:
            conf = config.theme.get('feedback')
        if not conf or _hidden(page, config, 'feedback') or page.meta.get('template') in ('landing.html', 'blog.html'):
            return None
        conf = conf if isinstance(conf, dict) else {}
        t = translator(self.language)
        ratings = conf.get('ratings') or [
            {'icon': 'thumbs-up', 'name': t('feedback_yes'), 'data': 1, 'note': t('feedback_thanks')},
            {'icon': 'thumbs-down', 'name': t('feedback_no'), 'data': 0, 'note': t('feedback_thanks')},
        ]
        out = []
        for i, r in enumerate(ratings):
            if not isinstance(r, dict):
                continue
            out.append({'icon': _feedback_icon(str(r.get('icon') or ''), i), 'name': str(r.get('name') or ''),
                        'data': r.get('data', 1 - i), 'note': str(r.get('note') or t('feedback_thanks'))})
        return {'title': str(conf.get('title') or t('feedback_title')), 'ratings': out}

    def _comments(self, page: Page, config: MkDocsConfig) -> dict[str, Any] | None:
        """Giscus comments under the page, from `theme.comments`."""
        conf = config.theme.get('comments')
        if not isinstance(conf, dict) or not conf.get('repo'):
            return None
        wanted = page.meta.get('comments')
        if wanted is False or _hidden(page, config, 'comments') or page.meta.get('template') in ('landing.html', 'blog.html'):
            return None
        if conf.get('opt_in') and wanted is not True:
            return None
        return {
            'repo': conf['repo'], 'repo_id': conf.get('repo_id', ''), 'category': conf.get('category', ''),
            'category_id': conf.get('category_id', ''), 'mapping': conf.get('mapping', 'pathname'),
            'strict': '1' if conf.get('strict') else '0', 'reactions': '0' if conf.get('reactions') is False else '1',
            'input_position': conf.get('input_position', 'bottom'),
            'lang': conf.get('lang') or _giscus_lang(self.language),
            'theme_light': conf.get('theme_light', 'light'), 'theme_dark': conf.get('theme_dark', 'dark'),
        }

    def _share(self, page: Page, config: MkDocsConfig, is_post: bool) -> list[dict[str, str]]:
        """The share links under a post (or a page that asks for them), from `theme.share`.

        `share:` in front matter is a list of its own, `true` for the site's
        list on a page that is not a post, or `false` for none. The links need
        the page's address, so a site without `site_url` gets none.
        """
        wanted = page.meta.get('share')
        if wanted is False or _hidden(page, config, 'share') or page.meta.get('template') in ('landing.html', 'blog.html'):
            return []
        if isinstance(wanted, list):
            names = wanted
        elif is_post or wanted is True:
            names = config.theme.get('share')
        else:
            return []
        url = page.canonical_url
        if not isinstance(names, list) or not url:
            return []
        t = translator(self.language)
        title = unescape(_TAG_RE.sub('', page.title or config.site_name or '')).strip()
        enc = {'url': quote(url, safe=''), 'title': quote(title, safe=''), 'text': quote(f'{title} {url}'.strip(), safe='')}
        out = []
        for name in dict.fromkeys(str(n) for n in names):
            if name not in SHARE_TARGETS:
                continue
            label, href, glyph = SHARE_TARGETS[name]
            entry = {'id': name, 'name': t(label) if label in STRINGS['en'] else label,
                     'href': href.format(**enc) if href else url, 'title': title, 'icon': glyph}
            if name in ('qr', 'wechat'):
                code = qr_svg(url)
                if not code:
                    continue
                entry['qr'] = code
                entry['hint'] = t('share_wechat_hint' if name == 'wechat' else 'share_qr_hint')
            out.append(entry)
        return out

    def _seo(self, page: Page, config: MkDocsConfig, ctx: dict[str, Any]) -> dict[str, Any]:
        """What search engines and AI crawlers read besides the page: robots, canonical and JSON-LD.

        `noindex: true` in front matter, or `theme.noindex` for the whole site,
        asks them to leave the page out (its links are still followed). A page
        of an old version under `theme.versions` names the same page of the
        latest version as its canonical address, when it has one.
        """
        out: dict[str, Any] = {'noindex': _noindex(page, config), 'canonical': page.canonical_url, 'jsonld': None}
        latest = self._latest_version_url(page, config)
        if latest:
            out['canonical'] = latest
        if not page.canonical_url or not config.site_url:
            return out
        site = config.site_url.rstrip('/') + '/'
        lang = (self.language or 'en').replace('_', '-')
        website = {'@type': 'WebSite', '@id': site + '#website', 'url': site, 'name': config.site_name}
        if config.site_description:
            website['description'] = config.site_description
        graph: list[dict[str, Any]] = [website]
        title = unescape(_TAG_RE.sub('', page.title or '')).strip()
        description = page.meta.get('description') or None
        image = page.meta.get('image') or config.theme.get('social_image')
        if image and not str(image).startswith(('http://', 'https://')):
            image = site + str(image).lstrip('/')
        template = page.meta.get('template')
        if not page.is_homepage and template not in ('landing.html', 'blog.html') and page.meta.get('layout') != 'landing':
            post = ctx.get('post') if ctx.get('is_post') else None
            article: dict[str, Any] = {
                '@type': 'BlogPosting' if post else 'TechArticle', '@id': page.canonical_url + '#article',
                'headline': title, 'url': page.canonical_url, 'inLanguage': lang,
                'isPartOf': {'@id': site + '#website'}, 'mainEntityOfPage': page.canonical_url,
            }
            if description:
                article['description'] = str(description)
            if image:
                article['image'] = str(image)
            if post:
                article['datePublished'] = post.date.date().isoformat()
                if post.updated:
                    article['dateModified'] = post.updated.date().isoformat()
                people = [{'@type': 'Person', 'name': a['name'], **({'url': a['url']} if a.get('url') else {})}
                          for a in post.authors if a.get('name')]
                if people:
                    article['author'] = people
            elif ctx.get('last_updated'):
                article['dateModified'] = ctx['last_updated'].date().isoformat()
            if 'author' not in article and config.site_author:
                article['author'] = {'@type': 'Person', 'name': config.site_author}
            graph.append(article)
        crumbs = [{'name': config.site_name, 'url': site}]
        if ctx.get('is_post') and ctx.get('blog_index_url'):
            crumbs.append({'name': translator(self.language)('blog'), 'url': site + ctx['blog_index_url']})
        for anc in reversed(page.ancestors):
            first = anc.children[0] if anc.children else None
            if isinstance(first, Page) and first.file.name == 'index' and first is not page and first.canonical_url:
                crumbs.append({'name': anc.title, 'url': first.canonical_url})
        if not page.is_homepage:
            crumbs.append({'name': title, 'url': page.canonical_url})
            graph.append({'@type': 'BreadcrumbList', 'itemListElement': [
                {'@type': 'ListItem', 'position': i + 1, 'name': c_['name'], 'item': c_['url']}
                for i, c_ in enumerate(crumbs)]})
        out['jsonld'] = Markup(_json_html({'@context': 'https://schema.org', '@graph': graph}))
        return out

    def _latest_version_url(self, page: Page, config: MkDocsConfig) -> str | None:
        """On a page of an old version under `theme.versions`, the same page of the latest one."""
        versions = config.theme.get('versions')
        if not isinstance(versions, list) or len(versions) < 2 or not config.site_url:
            return None
        paths = [str(v.get('path') or '') if isinstance(v, dict) else '' for v in versions]
        current = max((p for p in paths if p and page.url.startswith(p)), key=len, default=None)
        if current is None or current == paths[0]:
            return None
        url = paths[0] + page.url[len(current):]
        urls = self.__dict__.setdefault('_page_urls', None)
        if urls is None:
            urls = {f.url for f in (self.files.documentation_pages() if self.files else [])}
            self._page_urls = urls
        if url not in urls:
            return None
        return config.site_url.rstrip('/') + '/' + url

    def _translations(self, page: Page, config: MkDocsConfig, i18n: dict | None) -> list[dict[str, str]]:
        """The other languages that have their own version of this page, for the bilingual view."""
        if not i18n or i18n.get('fallback') or config.theme.get('bilingual_view') is False:
            return []
        out = []
        for lang in i18n.get('languages') or []:
            if lang.get('current') or not lang.get('available'):
                continue
            if page.file.src_uri in self._translated_pages(config, lang['code']):
                out.append({'lang': lang['code'], 'name': lang['name'], 'link': lang['link']})
        return out

    def _language_suggestions(self, page: Page, config: MkDocsConfig, i18n: dict | None) -> list[dict[str, str]]:
        """Translations of this page that sumi.js offers a reader whose browser prefers their language.

        Each one carries its message in its own language, since the reader it
        is for may not read this one: one sentence, whose link is the name of
        the language. `theme.language_suggest` is `true`, `false` or `home`
        (the home page only); `language_suggest` in front matter decides for
        one page.
        """
        if not i18n or i18n.get('fallback'):
            return []
        site, own = config.theme.get('language_suggest'), page.meta.get('language_suggest')
        if own is False or (own is not True and (site is False or (site == 'home' and not page.is_homepage))):
            return []
        out = []
        for lang in i18n.get('languages') or []:
            if lang.get('current') or not lang.get('available'):
                continue
            if page.file.src_uri in self._translated_pages(config, lang['code']):
                t = translator(lang['code'])
                before, _, after = t('lang_suggest', name='\0').partition('\0')
                out.append({'lang': lang['code'], 'link': lang['link'], 'name': lang['name'],
                            'before': before, 'after': after, 'action': t('lang_switch', name=lang['name'])})
        return out

    def _translated_pages(self, config: MkDocsConfig, code: str) -> set[str]:
        """The pages a language has its own source for, not borrowed from the default language."""
        cache = self.__dict__.setdefault('_translated_cache', {})
        if code in cache:
            return cache[code]
        pages: set[str] = set()
        try:
            from mkdocs import languages as ng_languages

            skipped = ng_languages.docs_dirs(config)

            def walk(src_dir: str):
                for source_dir, dirnames, filenames in os.walk(src_dir, followlinks=True):
                    dirnames[:] = sorted(d for d in dirnames
                                         if os.path.abspath(os.path.join(source_dir, d)) not in skipped)
                    for name in filenames:
                        yield os.path.relpath(os.path.join(source_dir, name), src_dir).replace(os.sep, '/')

            for lang in config.get('languages') or []:
                if lang.code == code:
                    for source in ng_languages.select_sources(config, lang, walk):
                        if not source.is_fallback and utils.is_markdown_file(source.src_uri):
                            pages.add(source.src_uri)
        except (ImportError, AttributeError):  # MkDocs NG before 1.11
            pass
        cache[code] = pages
        return pages

    def _nav_index(self) -> str:
        """Every page in the nav, with its section path, for the command palette."""
        if getattr(self, '_nav_json', None):
            return self._nav_json
        entries: list[dict[str, Any]] = []

        def walk(items: list, path: list[str]) -> None:
            for item in items:
                if isinstance(item, Section):
                    walk(item.children, [*path, item.title or ''])
                elif isinstance(item, Page):
                    entries.append({'t': item.title or item.file.name, 'u': item.url, 's': ' / '.join(path)})
                elif getattr(item, 'is_link', False):
                    entries.append({'t': item.title, 'u': item.url, 's': ' / '.join(path), 'x': 1})

        walk(self.nav.items if self.nav else [], [])
        if self.blog_index:
            for post in sorted(self.posts, key=lambda p: p.date, reverse=True):
                entries.append({'t': post.title, 'u': post.url, 's': translator(self.language)('blog')})
        self._nav_entries = entries
        self._nav_json = _json_html(entries)
        return self._nav_json

    def _nav_context(self) -> dict[str, Any]:
        """The page list of the command palette, for the template.

        A short list goes into every page. A long one would add the same tens or
        hundreds of kilobytes to every page, so pages carry the first entries
        (what the palette shows before you type) and fetch the rest from
        `assets/sumi/nav.json` when the palette opens."""
        full = self._nav_index()
        entries = self._nav_entries
        if len(entries) <= NAV_INLINE_MAX:
            return {'nav_json': Markup(full), 'nav_url': None}
        version = hashlib.sha256(full.encode('utf-8')).hexdigest()[:12]
        return {'nav_json': Markup(_json_html(entries[:8])), 'nav_url': f'assets/sumi/nav.json?v={version}'}

    def _write_nav(self, config: MkDocsConfig) -> None:
        if self.nav is None:
            return
        self._nav_index()
        if len(self._nav_entries) > NAV_INLINE_MAX:
            data = json.dumps(self._nav_entries, ensure_ascii=False, separators=(',', ':'))
            utils.write_file(data.encode('utf-8'), os.path.join(config.site_dir, 'assets', 'sumi', 'nav.json'))

    def _strings(self) -> str:
        t = translator(self.language)
        return _json_html({k: t(k) for k in STRINGS['en']})

    @event_priority(-50)
    def on_env(self, env: Environment, *, config: MkDocsConfig, files: Files) -> Environment:
        self.files = files
        self._install(env)
        self._patch_get_env(config)
        return env

    def _patch_get_env(self, config: MkDocsConfig) -> None:
        # Some plugins (print-site, for one) render the theme's templates with
        # a fresh `theme.get_env()` after the build: give that env Sumi's
        # helpers too, or base.html fails on `t` and `icon`.
        theme = config.theme
        if not getattr(theme, '_sumi_env_patched', False):
            get_env = theme.get_env

            def sumi_get_env() -> Environment:
                return self._install(get_env())

            theme.get_env = sumi_get_env  # type: ignore[method-assign]
            theme._sumi_env_patched = True  # type: ignore[attr-defined]

    def _install(self, env: Environment) -> Environment:
        # `mkdocs serve` (MkDocs NG 1.11+) wraps the loader to note which template
        # files a page used, and reuses the HTML of unchanged pages only while
        # that wrapper is the env's loader: go inside it rather than around it.
        holder: Any = env
        if type(env.loader).__name__ == '_RecordingLoader' and isinstance(getattr(env.loader, 'loader', None), BaseLoader):
            holder = env.loader
        if self.theme_dirs and holder.loader is not None and not isinstance(holder.loader, MaterialFallbackLoader):
            # Overrides written for Material (custom_dir) render without failing the build.
            own = [i for i, d in enumerate(self.theme_dirs) if os.path.abspath(d) == _THEME_DIR]
            if own:
                holder.loader = MaterialFallbackLoader(holder.loader, _THEME_DIR, self.theme_dirs[:own[0]])
        env.globals['icon'] = icon
        env.globals['t'] = translator(self.language)
        # Material's `lang.t()`, which overrides written for Material call without importing it.
        env.globals['sumi_material_t'] = material_t(env.globals['t'])
        env.globals.setdefault('lang', material_lang(env.globals['sumi_material_t']))
        env.globals['sumi_language'] = self.language
        env.globals['sumi_dir'] = 'rtl' if is_rtl(self.language) else 'ltr'
        env.globals['sumi_og_locale'] = og_locale(self.language)
        env.filters['sumi_date'] = _format_date
        env.filters['sumi_md'] = _inline_markdown
        env.filters['sumi_strip_tags'] = lambda s: Markup(_TAG_RE.sub('', str(s or ''))).unescape()
        env.filters['sumi_links'] = _site_links
        env.filters['sumi_announcement'] = _announcement
        return env

    def _releases(self, page: Page, config: MkDocsConfig) -> list[dict[str, Any]]:
        from mkdocs_sumi import releases as sources

        data = page.meta.get('releases')
        remote: dict[str, Any] = {}
        if isinstance(data, dict):
            unknown = set(data) - {'file', 'github', 'pypi'}
            if unknown:
                raise PluginError(f"Unknown 'releases' keys in '{page.file.src_uri}': {', '.join(sorted(unknown))}. "
                                  "Use 'file', 'github' or 'pypi'.")
            remote, data = data, data.get('file')
        if isinstance(data, str):
            path = _source_path(self.files, config, data)
            if not os.path.isfile(path):
                raise PluginError(f"Releases file '{data}' referenced by '{page.file.src_uri}' does not exist.")
            with open(path, encoding='utf-8') as fh:
                data = yaml.safe_load(fh) or []
        import markdown as md_lib

        releases = []
        if data is not None and not isinstance(data, list):
            raise PluginError(f"Releases of '{page.file.src_uri}' must be a list, got: {data!r}")
        for n, rel in enumerate(data or []):
            if not isinstance(rel, dict):
                raise PluginError(f"Release {n + 1} of '{page.file.src_uri}' must be a mapping, got: {rel!r}")
        data = list(data or [])
        if remote.get('github'):
            data = sources.merge(sources.github_releases(str(remote['github'])), data)
        if remote.get('pypi'):
            files = sources.pypi_assets(str(remote['pypi']))
            data = [rel if rel.get('assets') or str(rel.get('version')) not in files
                    else {**rel, 'assets': files[str(rel.get('version'))]} for rel in data]
        for n, rel in enumerate(data):
            rel = dict(rel)
            if rel.get('notes'):
                rel['notes_html'] = Markup(md_lib.markdown(str(rel['notes']), extensions=['fenced_code', 'tables']))
            rel['date'] = _parse_date(rel.get('date'))
            rel.setdefault('status', 'latest' if n == 0 else 'stable')
            releases.append(rel)
        return releases

    # -- outputs ---------------------------------------------------------------

    def _on_post_build(self, *, config: MkDocsConfig) -> None:
        if unknown_material_icons:
            names = sorted(unknown_material_icons)
            more = f' and {len(names) - 3} more' if len(names) > 3 else ''
            them = 'they are' if len(names) > 1 else 'it is'
            log.info(f"Sumi has no icon for {', '.join(f':{n}:' for n in names[:3])}{more}, so {them} left out. "
                     "Write `:lucide-name:` icons instead: https://sumi.mkdocs-ng.org/docs/write/keys-icons/")
        used = set().union(*self.features.values()) if self.features else set()
        vendor = resources.files('mkdocs_sumi').joinpath('vendor')
        dest = os.path.join(config.site_dir, 'assets', 'sumi', 'vendor')
        wanted = {'mermaid': 'mermaid', 'math': 'katex', 'echarts': 'echarts', 'markmap': 'markmap'}
        for feature, name in wanted.items():
            if feature in used:
                with resources.as_file(vendor.joinpath(name)) as src:
                    shutil.copytree(src, os.path.join(dest, name), dirs_exist_ok=True)
        self._write_nav(config)
        if self.config.print.enabled and self.nav is not None:
            self._write_print(config)
        if self.blog_index and self.config.blog.feed and self.posts:
            self._write_feed(config)
        if self.config.robots_txt:
            self._write_robots(config)

    @event_priority(-100)
    def _index_fields(self, *, config: MkDocsConfig) -> None:
        """Add every `{.fields}` entry to the search index, so `site_url` lands on its row.

        After the search plugin has written the index, whatever its place in `plugins`."""
        path = os.path.join(config.site_dir, 'search', 'search_index.json')
        if not self.fields or 'search' not in config.plugins or not os.path.isfile(path):
            return
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
        docs = data.get('docs')
        if not isinstance(docs, list):
            return
        known = {d.get('location') for d in docs}
        out: list[dict] = []
        pending = {url: list(entries) for url, entries in self.fields.items()}
        for i, d in enumerate(docs):
            out.append(d)
            loc = d.get('location', '')
            page = loc.split('#', 1)[0]
            nxt = docs[i + 1].get('location', '').split('#', 1)[0] if i + 1 < len(docs) else None
            # After the page's last section, so its own results come first.
            if page in pending and nxt != page:
                for e in pending.pop(page):
                    entry = {'location': f"{page}#{e['id']}", 'title': e['title'], 'text': e['text']}
                    if entry['location'] not in known:
                        out.append(entry)
        data['docs'] = out
        utils.write_file(json.dumps(data, sort_keys=True, separators=(',', ':')).encode('utf-8'), path)

    on_post_build = CombinedEvent(_on_post_build, _index_fields)

    def _write_robots(self, config: MkDocsConfig) -> None:
        """A robots.txt that points crawlers at the sitemap of every language.

        Only for a site at the root of its host, where crawlers look for the file,
        and never over a robots.txt of the site's own."""
        try:
            from mkdocs import languages as ng_languages
        except ImportError:  # MkDocs NG before 1.11
            ng_languages = None
        lang = ng_languages.current(config) if ng_languages else None
        if lang is not None and not lang.default:
            return
        site = config.site_url or ''
        parts = urlsplit(site)
        path = os.path.join(config.site_dir, 'robots.txt')
        # The site's own robots.txt is a file of the build; one on disk may be
        # ours from the previous rebuild of `mkdocs serve`.
        files = getattr(self, 'files', None)
        has_own = files.get_file_from_path('robots.txt') is not None if files is not None else os.path.exists(path)
        if not parts.netloc or parts.path.strip('/') or has_own:
            return
        root = site.rstrip('/') + '/'
        maps = [root + 'sitemap.xml']
        for other in config.get('languages') or []:
            if not other.default and other.path:
                maps.append(root + other.path.strip('/') + '/sitemap.xml')
        text = 'User-agent: *\nAllow: /\n\n' + ''.join(f'Sitemap: {m}\n' for m in maps)
        utils.write_file(text.encode('utf-8'), path)

    def _write_print(self, config: MkDocsConfig) -> None:
        from mkdocs.commands.build import get_context

        env = config.theme.get_env()
        self.on_env(env, config=config, files=self.files or Files([]))
        path = self.config.print.path.strip('/') + '/'
        sections = []
        for page in _pages_in(self.nav.items if self.nav else []):
            html = self.contents.get(page.file.src_uri)
            if html is None or page.meta.get('print') is False:
                continue
            if page.meta.get('template') in ('landing.html', 'blog.html') and not _strip_tags(html).strip():
                continue
            anchor = 'p-' + (re.sub(r'[^a-z0-9]+', '-', page.url.lower()).strip('-') or 'home')
            sections.append({'page': page, 'anchor': anchor,
                             'html': Markup(_rebase(html, page.url, path, anchor))})
        context = get_context(self.nav, self.files or Files([]), config,
                              base_url=utils.get_relative_url('.', path))
        context['sumi'] = {'features': sorted(set().union(*self.features.values())) if self.features else [],
                           'print_sections': sections, 'print_url': path, 'is_print': True}
        output = env.get_template('print.html').render(context)
        utils.write_file(output.encode('utf-8'), os.path.join(config.site_dir, path, 'index.html'))

    def _write_feed(self, config: MkDocsConfig) -> None:
        site = (config.site_url or '').rstrip('/') + '/'
        posts = sorted(self.posts, key=lambda p: p.date, reverse=True)[: self.config.blog.feed_items]
        updated = max(p.updated or p.date for p in posts)

        def esc(s: str) -> str:
            return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')

        def iso(d: datetime.datetime) -> str:
            return (d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)).isoformat()

        entries = []
        for p in posts:
            url = site + p.url
            authors = ''.join(f'<author><name>{esc(a.get("name", ""))}</name></author>' for a in p.authors)
            content = _rebase(p.excerpt, p.url, '', None, absolute=site)
            entries.append(
                f'<entry><title>{esc(p.title)}</title><link href="{esc(url)}"/><id>{esc(url)}</id>'
                f'<published>{iso(p.date)}</published><updated>{iso(p.updated or p.date)}</updated>{authors}'
                + ''.join(f'<category term="{esc(t)}"/>' for t in p.tags)
                + f'<summary type="html">{esc(content)}</summary></entry>')
        feed_url = site + self._blog_dir() + '/feed.xml'
        xml = ('<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
               f'<title>{esc(config.site_name)}</title><id>{esc(feed_url)}</id>'
               f'<link rel="self" href="{esc(feed_url)}"/><link href="{esc(site)}"/>'
               f'<updated>{iso(updated)}</updated>' + ''.join(entries) + '</feed>\n')
        utils.write_file(xml.encode('utf-8'), os.path.join(config.site_dir, self._blog_dir(), 'feed.xml'))


@pass_context
def _site_links(context: Any, html: Any) -> Markup:
    """Resolve relative `href`/`src` in site-wide HTML (e.g. the announcement) from the site root."""
    base = str(context.get('base_url') or '.').rstrip('/') + '/'

    def sub(m: re.Match[str]) -> str:
        url = m.group(2)
        if re.match(r'^(?:[a-z][a-z0-9+.-]*:|/|#)', url, re.I):
            return m.group(0)
        return f'{m.group(1)}{base}{url}{m.group(3)}'

    return Markup(re.sub(r'(\b(?:href|src)=")([^"]*)(")', sub, str(html or '')))


_ANNOUNCEMENT_TONES = ('accent', 'warning')


def _announcement(value: Any) -> dict[str, Any] | None:
    """`theme.announcement`, or `announcement` in a page's front matter, ready for the bar.

    A string is the message, in Markdown or HTML. A mapping also takes `id`
    (a reader who closed the bar sees it again when the id changes), `tone`
    (`accent` or `warning`), `icon` and `dismissible`. Anything empty, and
    `false`, means no bar.
    """
    options = value if isinstance(value, dict) else {'text': value}
    text = options.get('text')
    if not text or not isinstance(text, str) or not text.strip():
        return None
    tone = options.get('tone')
    icon_name = options.get('icon')
    return {
        'html': _inline_markdown(text),
        'id': str(options['id']) if options.get('id') not in (None, '') else None,
        'tone': tone if tone in _ANNOUNCEMENT_TONES else None,
        'icon': icon_name if isinstance(icon_name, str) and has_icon(icon_name) else None,
        'dismissible': options.get('dismissible') is not False,
    }


_GITHUB_REPO_RE = re.compile(r'^https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?$')
_stars: dict[str, str | None] = {}


def format_stars(count: int) -> str:
    """A star count as GitHub shows it: 101, 1.2k, 12k."""
    if count < 1000:
        return str(count)
    thousands = round(count / 100) / 10
    if thousands < 10:
        return f'{thousands:.1f}'.removesuffix('.0') + 'k'
    return f'{round(count / 1000)}k'


def _repo_stars(config: MkDocsConfig) -> str | None:
    """The star count of `repo_url` when `theme.repo_stars` is on and it is a GitHub repository.

    It is read once per build process, so `mkdocs serve` asks GitHub once. A
    build never fails over it: when GitHub can't be reached, the header shows
    the plain repository icon. `GITHUB_TOKEN` (or `GH_TOKEN`) is used when set.
    """
    if not config.theme.get('repo_stars') or not config.repo_url:
        return None
    m = _GITHUB_REPO_RE.match(config.repo_url.strip())
    if not m:
        return None
    repo = f'{m.group(1)}/{m.group(2)}'
    if repo not in _stars:
        from mkdocs_sumi.releases import _get_json

        try:
            _stars[repo] = format_stars(int(_get_json(f'https://api.github.com/repos/{repo}')['stargazers_count']))
        except (OSError, ValueError, TypeError, KeyError) as e:
            log.info(f"sumi: couldn't read the star count of {repo} from GitHub: {e}")
            _stars[repo] = None
    return _stars[repo]


def qr_svg(text: str) -> Markup | None:
    """The QR code of `text` as inline SVG, one path of dark modules, or None without segno."""
    cache = qr_svg.__dict__.setdefault('cache', {})
    if text in cache:
        return cache[text]
    try:
        import segno
    except ImportError:  # pragma: no cover - segno is a dependency
        log.warning("Sumi: the 'qr' and 'wechat' share buttons need the segno package.")
        cache[text] = None
        return None
    matrix = segno.make(text, error='m', micro=False).matrix
    size = len(matrix)
    border = 2
    parts = []
    for y, row in enumerate(matrix):
        x = 0
        while x < size:
            if row[x]:
                start = x
                while x < size and row[x]:
                    x += 1
                parts.append(f'M{start + border} {y + border}h{x - start}v1h-{x - start}z')
            else:
                x += 1
    full = size + 2 * border
    svg = Markup(
        f'<svg class="sumi-qr" viewBox="0 0 {full} {full}" shape-rendering="crispEdges" aria-hidden="true">'
        f'<rect width="{full}" height="{full}" fill="#fff"/><path fill="#111" d="{"".join(parts)}"/></svg>'
    )
    cache[text] = svg
    return svg


def _markdown_path(page: Page) -> str:
    return posixpath.splitext(page.file.src_uri)[0] + '.md'


def _page_markdown(page: Page) -> str:
    markdown = page.markdown or ''
    if getattr(page, 'content_title', None) is None and page.title and not re.match(r'\s*#\s', markdown):
        markdown = f'# {page.title}\n\n{markdown}'
    return markdown.strip() + '\n'


_POST_NAME_RE = re.compile(r'^(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})-(?P<slug>.+)\.md$')


class _FieldParser(HTMLParser):
    """The `{.fields}` entries of a page: anchor, name and description text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.entries: list[dict[str, str]] = []
        self._depth = 0
        self._part: str | None = None
        self._part_depth = 0
        self._cur: dict[str, Any] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        cls = (a.get('class') or '').split()
        if self._cur is None:
            if tag == 'div' and 'sumi-field' in cls and a.get('id'):
                self._cur = {'id': a['id'], 'title': [], 'meta': [], 'text': []}
                self._depth = 1
            return
        if tag in ('br', 'img', 'hr', 'input', 'source', 'wbr'):
            return
        self._depth += 1
        if self._part is None:
            for name, part in (('sumi-field-name', 'title'), ('sumi-chip', 'meta'), ('sumi-field-body', 'text')):
                if name in cls:
                    self._part, self._part_depth = part, self._depth
        elif tag in ('p', 'div', 'li'):
            self._cur[self._part].append(' ')

    def handle_endtag(self, tag: str) -> None:
        if self._cur is None or tag in ('br', 'img', 'hr', 'input', 'source', 'wbr'):
            return
        if self._part is not None and self._depth == self._part_depth:
            self._cur[self._part].append(' ')
            self._part = None
        self._depth -= 1
        if self._depth == 0:
            c = self._cur
            clean = lambda parts: ' '.join(''.join(parts).split())  # noqa: E731
            text = clean(c['text'])
            meta = clean(c['meta'])
            self.entries.append({'id': c['id'], 'title': clean(c['title']),
                                 'text': f'{meta} · {text}' if meta and text else meta or text})
            self._cur = None

    def handle_data(self, data: str) -> None:
        if self._cur is not None and self._part is not None:
            self._cur[self._part].append(data)


def _field_entries(html: str) -> list[dict[str, str]]:
    parser = _FieldParser()
    parser.feed(html)
    parser.close()
    return [e for e in parser.entries if e['title']]


def _strip_tags(html: str) -> str:
    return re.sub(r'<[^>]+>', '', html)


# Above this many entries, the palette's page list is fetched from a file
# instead of being written into every page.
NAV_INLINE_MAX = 200


def _json_html(data: Any) -> str:
    """JSON that is safe inside a <script> element."""
    return (json.dumps(data, ensure_ascii=False, separators=(',', ':'))
            .replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026'))


def _pages_in(items: list) -> list[Page]:
    pages: list[Page] = []
    for item in items:
        if isinstance(item, Section):
            pages.extend(_pages_in(item.children))
        elif isinstance(item, Page):
            pages.append(item)
    return pages


def _doc_link(link: str, page: Page, files: Files) -> str:
    """Turn a link to a Markdown source file into the URL of its page.

    Like a Markdown link, the path is relative to the page; a path from the
    docs root works too. Other links are returned unchanged.
    """
    parts = urlsplit(link)
    if parts.scheme or parts.netloc or link.startswith('/') or not utils.is_markdown_file(parts.path):
        return link
    path = unquote(parts.path)
    for candidate in (posixpath.join(posixpath.dirname(page.file.src_uri), path), path):
        target = files.get_file_from_path(posixpath.normpath(candidate))
        if target is not None and target.is_documentation_page():
            return target.url + (f'?{parts.query}' if parts.query else '') + (f'#{parts.fragment}' if parts.fragment else '')
    log.warning("Doc file '%s' links to '%s' in its front matter, but the target is not found "
                'among documentation files.', page.file.src_uri, link)
    return link


_MD_LINK_RE = re.compile(r'(\]\()(<[^>\n]+>|[^)\s]+)')


def _text_links(value: Any, page: Page, files: Files, key: str | None = None) -> Any:
    """Resolve `.md` targets of Markdown links in landing front-matter text.

    `link` fields are handled by `_doc_link` itself and `code` blocks are left
    alone. A resolved target is made relative to the page, as MkDocs does.
    """
    if key in ('link', 'code', 'icon', 'image'):
        return value
    if isinstance(value, dict):
        return {k: _text_links(v, page, files, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_text_links(v, page, files, key) for v in value]
    if not isinstance(value, str) or '](' not in value:
        return value

    def sub(m: re.Match[str]) -> str:
        target = m.group(2)
        bare = target[1:-1] if target.startswith('<') else target
        resolved = _doc_link(bare, page, files)
        if resolved == bare:
            return m.group(0)
        return m.group(1) + utils.get_relative_url(resolved, page.url)

    return _MD_LINK_RE.sub(sub, value)


def _rebase(html: str, page_url: str, target: str, anchor: str | None, absolute: str | None = None) -> str:
    """Rewrite relative URLs in `html`, written for `page_url`, so they work from `target`.

    With `anchor`, ids and same-page fragments are prefixed so several pages
    can share one document (the print edition).
    """
    page_dir = page_url if page_url.endswith('/') or not page_url else posixpath.dirname(page_url) + '/'

    def sub(m: re.Match[str]) -> str:
        url = m.group('url')
        parts = urlsplit(url)
        if parts.scheme or parts.netloc or url.startswith(('/', 'data:', 'mailto:')):
            return m.group(0)
        if url.startswith('#'):
            if anchor and m.group('attr').strip() == 'href':
                return f'{m.group("attr")}="#{anchor}--{url[1:]}"'
            return m.group(0)
        resolved = posixpath.normpath(posixpath.join(page_dir, parts.path)) if parts.path else page_dir.rstrip('/')
        if resolved == '.':
            resolved = ''
        if (parts.path.endswith('/') or not parts.path) and resolved:
            resolved += '/'
        if absolute is not None:
            new = absolute + resolved
        else:
            new = utils.get_relative_url(resolved or '.', target or '.')
            if resolved.endswith('/') and not new.endswith('/'):
                new += '/'
        if parts.query:
            new += '?' + parts.query
        if parts.fragment:
            new += '#' + parts.fragment
        return f'{m.group("attr")}="{new}"'

    html = _URL_ATTR_RE.sub(sub, html)
    if anchor:
        html = re.sub(r'\s(id|for|aria-controls|aria-labelledby|aria-describedby)="([^"]+)"',
                      lambda m: f' {m.group(1)}="' + ' '.join(f'{anchor}--{i}' for i in m.group(2).split()) + '"', html)
    return html


def _source_path(files: Files | None, config: MkDocsConfig, rel: str) -> str:
    """The file at `rel` in the docs, wherever it really is (a language's own or the default one)."""
    file = files.get_file_from_path(rel) if files is not None else None
    if file is not None and file.abs_src_path:
        return file.abs_src_path
    return os.path.normpath(os.path.join(config.docs_dir, rel))


def _git_dates(docs_dirs: list[str]) -> dict[str, datetime.datetime]:
    """Map each docs file (absolute, real path) to its last commit date, in one `git log` call."""
    try:
        root = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=docs_dirs[0], capture_output=True,
                              text=True, check=True).stdout.strip()
        out = subprocess.run(['git', 'log', '--format=@%cI', '--name-only', '--', *docs_dirs], cwd=root,
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        log.info('sumi: git_dates is enabled but git history is unavailable.')
        return {}
    root = os.path.realpath(root)
    dates: dict[str, datetime.datetime] = {}
    current = None
    for line in out.splitlines():
        if line.startswith('@'):
            stamp = line[1:]
            if stamp.endswith('Z'):  # newer Git writes UTC as "Z", which Python 3.10 can't parse
                stamp = stamp[:-1] + '+00:00'
            current = datetime.datetime.fromisoformat(stamp)
        elif line and current is not None:
            dates.setdefault(os.path.normcase(os.path.join(root, line)), current)
    return dates


def _slug(value: str, used: set[str]) -> str:
    """A URL segment for a tag or an author: lower case, words joined by dashes, unique."""
    from markdown.extensions.toc import slugify_unicode

    base_slug = slugify_unicode(value, '-').lower() or 'tag'
    slug, n = base_slug, 2
    while slug in used:
        slug, n = f'{base_slug}-{n}', n + 1
    used.add(slug)
    return slug


def _tag_list(tags: Any) -> list[str]:
    """Front matter tags as a list: `tags: release` is one tag, not seven."""
    if tags is None:
        return []
    if not isinstance(tags, (list, tuple)):
        tags = [tags]
    return [str(t) for t in tags if t is not None and str(t).strip()]


def _file_date(file: File) -> datetime.datetime:
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', file.src_uri)
    if m:
        try:
            return datetime.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            log.warning(f"Sumi: '{file.src_uri}' has an invalid date in its name: {m.group(0)}.")
    if file.abs_src_path and os.path.exists(file.abs_src_path):
        return datetime.datetime.fromtimestamp(os.path.getmtime(file.abs_src_path))
    return datetime.datetime.now()



def _noindex(page: Page, config: MkDocsConfig) -> bool:
    """True when search engines should leave the page out: front matter first, then `theme.noindex`."""
    own = page.meta.get('noindex')
    if isinstance(own, bool):
        return own
    return config.theme.get('noindex') is True


def _hidden(page: Page, config: MkDocsConfig, part: str) -> bool:
    """Whether `hide:` in the page's front matter or in the theme options lists `part`."""
    for hide in (page.meta.get('hide'), config.theme.get('hide')):
        if isinstance(hide, list) and part in hide:
            return True
    return False


def _feedback_icon(name: str, index: int) -> str:
    """A Lucide icon for a feedback rating, also for Material's `material/emoticon-happy-outline` and the like."""
    name = name.rsplit('/', 1)[-1]
    if any(k in name for k in ('happy', 'thumb-up', 'thumbs-up', 'heart', 'smile')):
        return 'thumbs-up'
    if any(k in name for k in ('sad', 'thumb-down', 'thumbs-down', 'frown', 'neutral')):
        return 'thumbs-down'
    if name and has_icon(name):
        return name
    return 'thumbs-up' if index == 0 else 'thumbs-down'


def _giscus_lang(language: str) -> str:
    norm = language.replace('_', '-')
    if norm.lower() in ('zh-tw', 'zh-hk', 'zh-hant'):
        return 'zh-TW'
    base = norm.split('-')[0].lower()
    return {'zh': 'zh-CN', 'pt': 'pt'}.get(base, base)


def _format_date(value: Any, language: str = 'en', short: bool = False) -> str:
    d = value if isinstance(value, datetime.datetime) else _parse_date(value)
    if d is None:
        return ''
    return format_date(d.year, d.month, d.day, language, short)


_MD_LANGUAGE = 'en'  # the interface language of the build, for callout titles in front-matter Markdown


def _inline_markdown(text: Any, block: bool = False) -> Markup:
    """Render a short Markdown string from front matter (hero text, feature blurbs)."""
    import markdown as md_lib

    html = md_lib.markdown(
        str(text or ''),
        extensions=['attr_list', 'tables', 'fenced_code', 'codehilite', 'mkdocs_sumi.markdown.extension'],
        extension_configs={'codehilite': {'css_class': 'highlight', 'guess_lang': False, 'pygments_lang_class': True},
                           'mkdocs_sumi.markdown.extension': {'language': _MD_LANGUAGE}})
    if not block and html.startswith('<p>') and html.endswith('</p>') and html.count('<p>') == 1:
        html = html[3:-4]
    return Markup(html)
