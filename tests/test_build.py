"""Build small sites with the theme and plugin and check the outputs."""

from __future__ import annotations

import json
import os
import re
import textwrap
from pathlib import Path

import jinja2
import pytest
from mkdocs.commands import build
from mkdocs.config import load_config
from mkdocs.exceptions import Abort

ROOT = Path(__file__).resolve().parent.parent

try:
    import mkdocs.contrib.llms_txt  # noqa: F401

    HAS_LLMS_TXT = True
except ImportError:  # MkDocs NG before 1.9
    HAS_LLMS_TXT = False
needs_llms_txt = pytest.mark.skipif(not HAS_LLMS_TXT, reason='needs the llms_txt plugin of MkDocs NG 1.9')


def _site(tmp_path: Path, files: dict[str, str], config: str) -> Path:
    for name, content in files.items():
        path = tmp_path / 'docs' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(content).lstrip('\n'), encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text(textwrap.dedent(config), encoding='utf-8')
    cfg = load_config(str(tmp_path / 'mkdocs.yml'))
    build.build(cfg)
    return tmp_path / 'site'


BASIC = """
    site_name: Test
    site_url: https://example.com/
    theme:
      name: sumi
      announcement: 'New: <a href="blog/">the blog</a>'
    plugins:
      - search
      - sumi
""" + ('      - llms_txt\n' if HAS_LLMS_TXT else '')


@pytest.fixture
def site(tmp_path):
    return _site(tmp_path, {
        'index.md': """
            ---
            template: landing.html
            hero:
              title: "Hello<br>world"
              text: A test site.
            sections:
              - type: features
                title: Features
                items:
                  - {icon: zap, title: Fast, text: Very fast., link: guide/}
            ---
            """,
        'guide/index.md': '# Guide\n\nSee [the post](../blog/posts/2026-01-02-hello.md).\n',
        'guide/math.md': '# Math\n\n$x^2$\n',
        'blog/.authors.yml': 'authors:\n  me: {name: Me}\n',
        'blog/posts/2026-01-02-hello.md': """
            ---
            date: 2026-01-02
            authors: [me]
            tags: [news]
            ---
            # Hello

            Excerpt.

            <!-- more -->

            Rest.
            """,
    }, BASIC)


def test_pages_and_assets(site):
    assert (site / 'index.html').is_file()
    assert (site / 'assets' / 'css' / 'sumi.css').is_file()
    # Vendor runtimes are copied only when a page uses them.
    assert (site / 'assets' / 'sumi' / 'vendor' / 'katex').is_dir()
    assert not (site / 'assets' / 'sumi' / 'vendor' / 'mermaid').exists()


def test_social_meta(site):
    html = (site / 'guide' / 'index.html').read_text()
    assert '<meta property="og:type" content="article">' in html
    assert '<meta property="og:locale" content="en_US">' in html
    assert '<meta name="twitter:card" content="summary">' in html
    home = (site / 'index.html').read_text()
    assert '<meta property="og:type" content="website">' in home


def test_landing_page(site):
    html = (site / 'index.html').read_text()
    assert 'sumi-hero' in html and 'Hello<br>world' in html
    assert 'sumi-feature' in html
    md = (site / 'index.md').read_text()
    assert '**Hello world**' in md
    assert '> A test site.' in md
    assert '[**Fast**](guide/): Very fast.' in md


def test_landing_hero_demo(tmp_path):
    """`hero.demo` shows the Markdown source beside the page built from it."""
    site = _site(tmp_path, {
        'index.md': """
            ---
            template: landing.html
            hero:
              title: Hi
              demo:
                title: docs/deploy.md
                brand: Demo Co
                nav: [Intro, Deploy]
                current: Deploy
                markdown: |
                  # Deploy

                  > [!TIP]
                  > Preview first.
            ---
            """,
    }, BASIC)
    html = (site / 'index.html').read_text()
    assert 'sumi-hero--demo' in html and 'sumi-hero--split' not in html
    demo = html[html.index('<div class="sumi-hero-demo"'):]
    assert 'aria-hidden="true" inert' in demo[:80]
    assert 'docs/deploy.md' in demo and 'Demo Co' in demo
    assert '<li class="is-current">Deploy</li>' in demo
    assert 'sumi-callout' in demo or 'callout' in demo
    md = (site / 'index.md').read_text()
    assert '```markdown title="docs/deploy.md"' in md and '> [!TIP]' in md


def test_landing_links_to_markdown_files(tmp_path, caplog):
    """`link: page.md` in front matter leads to the built page, as in Markdown."""
    site = _site(tmp_path, {
        'index.md': """
            ---
            template: landing.html
            hero:
              actions:
                - {text: Start, link: getting-started.md, primary: true}
                - {text: Guide, link: guide/README.md}
                - {text: GitHub, link: "https://github.com/x/y"}
            sections:
              - type: features
                items:
                  - {title: Config, text: x, link: "guide/config.md#llmstxt"}
                  - {title: Old style, text: x, link: guide/}
                  - {title: Missing, text: x, link: nope.md}
              - type: cta
                actions:
                  - {text: Start, link: getting-started.md}
            ---
            """,
        'getting-started.md': '# Start\n',
        'guide/README.md': '# Guide\n',
        'guide/config.md': '# Config\n',
        'guide/landing.md': """
            ---
            template: landing.html
            hero:
              actions:
                - {text: Relative, link: config.md}
                - {text: From the root, link: getting-started.md}
            ---
            """,
    }, BASIC)
    html = (site / 'index.html').read_text()
    assert 'href="getting-started/"' in html
    assert 'href="guide/"' in html
    assert 'href="guide/config/#llmstxt"' in html
    assert 'href="https://github.com/x/y"' in html
    assert re.findall(r'href="([^"]*\.md[^"]*)"', html.split('<main', 1)[1]) == ['nope.md']
    assert "links to 'nope.md' in its front matter" in caplog.text
    sub = (site / 'guide' / 'landing' / 'index.html').read_text()
    assert 'href="../config/"' in sub
    assert 'href="../../getting-started/"' in sub
    if HAS_LLMS_TXT:
        # The Markdown copy keeps links to the other Markdown copies.
        assert '[Start](getting-started.md)' in (site / 'index.md').read_text()


def test_landing_text_links_to_markdown_files(tmp_path):
    """`[x](page.md)` inside front-matter text leads to the built page too."""
    site = _site(tmp_path, {
        'index.md': """
            ---
            template: landing.html
            hero:
              text: "Read [the guide](guide/README.md) first."
            sections:
              - type: features
                text: "[All settings](guide/config.md#llmstxt)"
                items:
                  - title: Start
                    text: >-
                      [Begin](getting-started.md)<br>
                      [Site](https://example.com/a.md) · [Here](#top)
              - type: faq
                items:
                  - {q: Where?, a: "See [config](<guide/config.md>)."}
              - type: split
                code: {lang: md, content: "[keep](getting-started.md)"}
            ---
            """,
        'getting-started.md': '# Start\n',
        'guide/README.md': '# Guide\n',
        'guide/config.md': '# Config\n',
        'guide/landing.md': """
            ---
            template: landing.html
            hero:
              text: "[Config](config.md) and [start](getting-started.md)"
            ---
            """,
    }, BASIC)
    html = (site / 'index.html').read_text()
    main = html.split('<main', 1)[1]
    assert 'href="guide/"' in main
    assert 'href="guide/config/#llmstxt"' in main
    assert 'href="getting-started/"' in main
    assert 'href="https://example.com/a.md"' in main
    assert 'href="#top"' in main
    assert 'keep' in main and 'getting-started.md' in main  # code is left alone
    assert re.findall(r'href="([^"]*\.md[^"]*)"', main) == ['https://example.com/a.md']
    if HAS_LLMS_TXT:
        # The Markdown copy keeps .md links.
        assert '](guide/README.md)' in (site / 'index.md').read_text()
    sub = (site / 'guide' / 'landing' / 'index.html').read_text()
    assert 'href="../config/"' in sub
    assert 'href="../../getting-started/"' in sub


def test_blog(site):
    post = site / 'blog' / '2026' / '01' / '02' / 'hello' / 'index.html'
    assert post.is_file()
    index = (site / 'blog' / 'index.html').read_text()
    assert 'Hello' in index and 'data-tags="news"' in index and 'Excerpt.' in index
    assert 'data-view="list"' in index
    assert 'sumi-post-cover--blank' in index and '<span>news</span>' in index
    feed = (site / 'blog' / 'feed.xml').read_text()
    assert '<feed' in feed and 'https://example.com/blog/2026/01/02/hello/' in feed
    # The excerpt before <!-- more --> leaves out the post's title and its permalink sign.
    excerpt = index.split('class="sumi-post-excerpt">')[1].split('</p>')[0]
    assert excerpt.strip() == 'Excerpt.'
    summary = feed.split('<summary')[1].split('</summary>')[0]
    assert 'Excerpt.' in summary and 'Hello' not in summary and 'headerlink' not in summary
    guide = (site / 'guide' / 'index.html').read_text()
    assert 'href="../blog/2026/01/02/hello/"' in guide
    # Posts stay out of the navigation.
    nav = guide.split('<nav class="sumi-nav">')[1].split('</nav>')[0]
    assert 'hello' not in nav


def test_markdown_discovery_and_llms(site):
    html = (site / 'guide' / 'index.html').read_text()
    assert '<link rel="alternate" type="text/markdown" href="../index.md"' not in html
    assert 'type="text/markdown"' in html
    if HAS_LLMS_TXT:
        assert (site / 'llms.txt').read_text().startswith('# Test')


def test_landing_card_is_one_link_and_keeps_the_links_in_its_text(tmp_path):
    site = _site(tmp_path, {
        'index.md': """
            ---
            template: landing.html
            sections:
              - type: features
                items:
                  - {icon: zap, title: Fast, text: "See the [numbers](guide.md).", link: guide.md, more: Read}
                  - {icon: zap, text: No title here., link: guide.md}
                  - {icon: zap, title: Plain, text: Not a link.}
                  - {title: Buttons, link: guide.md, actions: [{text: Open, link: guide.md}]}
            ---
            """,
        'guide.md': '# Guide\n',
    }, BASIC)
    html = (site / 'index.html').read_text()
    # The title is the link, stretched over the card by the style sheet; no link holds another.
    assert '<div class="sumi-feature sumi-feature--link">' in html
    assert '<h3><a class="sumi-feature-link" href="guide/">Fast</a></h3>' in html
    assert '<p>See the <a href="guide/">numbers</a>.</p>' in html
    assert '<a class="sumi-feature"' not in html
    assert '<span class="sumi-feature-more" aria-hidden="true">Read<svg' in html
    # Without a title the link is named after the text, and there is no empty heading.
    assert '<a class="sumi-feature-link" href="guide/" aria-label="No title here."></a>' in html
    assert '<h3></h3>' not in html
    # A card with no link, or with its own buttons, is not a link.
    assert html.count('sumi-feature--link">') == 2
    assert '<h3>Plain</h3>' in html and '<h3>Buttons</h3>' in html


def test_announcement_links_are_rebased(site):
    html = (site / 'guide' / 'math' / 'index.html').read_text()
    assert 'href="../../blog/"' in html


def test_announcement_sits_above_the_header(site):
    html = (site / 'index.html').read_text()
    assert html.index('class="sumi-notices"') < html.index('class="sumi-announce"') < html.index('class="sumi-header"')
    # The reader's choice to close it is read before the first paint, so it never flashes.
    assert html.index("get('announce.'") < html.index('class="sumi-header"')
    assert '<div class="sumi-announce" data-key="New: the blog">' in html
    assert 'sumi-announce-close' in html


def test_announcement_options(tmp_path):
    config = BASIC.replace("      announcement: 'New: <a href=\"blog/\">the blog</a>'\n", """      announcement:
        text: '**Sumi 1.0** is out: [read the notes](notes/) for `mkdocs.yml`'
        id: v1
        tone: accent
        icon: megaphone
        dismissible: false
""")
    site = _site(tmp_path, {
        'index.md': '# Home\n',
        'notes.md': '# Notes\n',
        'guide/own.md': '---\nannouncement: {text: "Maintenance on *Saturday*.", tone: warning, icon: no-such-icon}\n---\n# Own\n',
        'guide/plain.md': '---\nannouncement: Only here.\n---\n# Plain\n',
        'guide/none.md': '---\nannouncement: false\n---\n# None\n',
        'guide/site.md': '# Site\n',
    }, config)
    html = (site / 'index.html').read_text()
    # Markdown in the text, the `id` as the key a closed bar is remembered by, and no close button.
    assert '<div class="sumi-announce sumi-announce--accent" data-key="v1">' in html
    assert re.search(r'<div class="sumi-announce-inner"><svg class="sumi-icon"[^>]*>.*?</svg><strong>Sumi 1\.0</strong> is out: '
                     r'<a href="\./notes/">read the notes</a> for <code>mkdocs\.yml</code></div>', html)
    assert 'sumi-announce-close' not in html
    assert "get('announce.'" not in html
    # A link in the site's announcement is resolved from the site root on every page.
    assert '<a href="../../notes/">read the notes</a>' in (site / 'guide' / 'site' / 'index.html').read_text()
    # A page's own announcement replaces the site's; an unknown icon is left out; `false` shows none.
    own = (site / 'guide' / 'own' / 'index.html').read_text()
    assert '<div class="sumi-announce sumi-announce--warning" data-key="Maintenance on Saturday.">' in own
    assert '<div class="sumi-announce-inner">Maintenance on <em>Saturday</em>.</div>' in own
    assert 'sumi-announce-close' in own and 'Sumi 1.0' not in own
    plain = (site / 'guide' / 'plain' / 'index.html').read_text()
    assert '<div class="sumi-announce" data-key="Only here.">' in plain
    assert 'class="sumi-announce' not in (site / 'guide' / 'none' / 'index.html').read_text()
    # The 404 page has no front matter and shows the site's.
    assert '<div class="sumi-announce sumi-announce--accent" data-key="v1">' in (site / '404.html').read_text()


def test_print_edition(site):
    html = (site / 'print' / 'index.html').read_text()
    assert 'sumi-print' in html
    assert 'Guide' in html and 'Math' in html


def _supports_languages() -> bool:
    from mkdocs.config.defaults import MkDocsConfig

    return any(name == 'languages' for name, _ in MkDocsConfig._schema)


@needs_llms_txt
@pytest.mark.skipif(not _supports_languages(), reason='the docs site needs MkDocs NG 1.11 (`languages`)')
def test_docs_site_builds_without_warnings(tmp_path, caplog):
    """The documentation of Sumi is its own regression suite."""
    cfg = load_config(str(ROOT / 'mkdocs.yml'), site_dir=str(tmp_path / 'site'))
    cfg['strict'] = True
    build.build(cfg)
    assert (tmp_path / 'site' / 'docs' / 'write' / 'callouts' / 'index.html').is_file()
    assert not [r for r in caplog.records if r.levelname == 'WARNING']


def test_git_dates_parse_utc_written_as_z(tmp_path, monkeypatch):
    """Newer Git writes UTC commit dates with a "Z" suffix; Python 3.10 must still parse them."""
    import datetime
    import subprocess

    from mkdocs_sumi import plugin

    outputs = iter([f'{tmp_path}\n', '@2026-11-01T12:02:53Z\n\ndocs/a.md\n@2026-10-31T23:18:41+02:00\n\ndocs/b.md\n'])

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args, 0, stdout=next(outputs))

    monkeypatch.setattr(plugin.subprocess, 'run', fake_run)
    (tmp_path / 'docs').mkdir()
    dates = plugin._git_dates([str(tmp_path / 'docs')])
    key = lambda name: os.path.normcase(os.path.join(os.path.realpath(tmp_path), 'docs', name))  # noqa: E731
    assert dates[key('a.md')] == datetime.datetime(2026, 11, 1, 12, 2, 53, tzinfo=datetime.timezone.utc)
    assert dates[key('b.md')].utcoffset() == datetime.timedelta(hours=2)


def test_logo_dark(tmp_path):
    """`logo_dark` adds a second header logo shown only in the dark palette."""
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      logo: img/logo.svg\n      logo_dark: img/logo-dark.svg\n')
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'img/logo.svg': '<svg xmlns="http://www.w3.org/2000/svg"/>',
        'img/logo-dark.svg': '<svg xmlns="http://www.w3.org/2000/svg"/>',
    }, config)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert '<img class="sumi-logo sumi-when-light" src="img/logo.svg"' in html
    assert '<img class="sumi-logo sumi-when-dark" src="img/logo-dark.svg"' in html


def test_material_variables_are_mapped():
    """Plugin CSS written for Material reads --md-* variables; Sumi defines the common ones."""
    css = (ROOT / 'src/mkdocs_sumi/theme/assets/css/sumi.css').read_text(encoding='utf-8')
    for name in ('--md-primary-fg-color', '--md-accent-fg-color', '--md-default-fg-color--lighter',
                 '--md-default-bg-color', '--md-code-bg-color', '--md-typeset-a-color', '--md-code-font-family'):
        assert re.search(rf'^\s*{name}:', css, re.M), name


def test_mkdocstrings_page(tmp_path):
    """An API page built by mkdocstrings gets Sumi's symbol badges and loads its CSS after Sumi's."""
    pytest.importorskip('mkdocstrings_handlers.python')
    (tmp_path / 'src').mkdir()
    (tmp_path / 'src' / 'demo.py').write_text(textwrap.dedent('''
        """Demo module."""

        def add(a: int, b: int = 0) -> int:
            """Add numbers.

            Args:
                a: First.
                b: Second.
            """
            return a + b
        '''), encoding='utf-8')
    out = _site(tmp_path, {'index.md': '# API\n\n::: demo\n'}, BASIC + """
      - mkdocstrings:
          handlers:
            python:
              paths: [src]
              options:
                show_root_heading: true
                show_symbol_type_heading: true
                show_source: true
    """)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert 'doc-symbol-function' in html
    assert 'class="mkdocstrings-source"' in html
    assert html.index('assets/css/sumi.css') < html.index('assets/_mkdocstrings.css')


def test_social_preview_tags(tmp_path):
    """Shared links get a title, description and image; the home page uses the site name."""
    config = BASIC.replace('site_name: Test\n', 'site_name: Test\n    site_description: A test site.\n').replace(
        '      name: sumi\n', '      name: sumi\n      social_image: img/social.png\n')
    out = _site(tmp_path, {
        'index.md': '# Welcome\n',
        'guide.md': '---\ndescription: How to use it.\nimage: https://cdn.example.com/guide.png\n---\n# Guide\n',
        'img/social.png': '',
    }, config)
    home = (out / 'index.html').read_text(encoding='utf-8')
    assert '<meta property="og:title" content="Test">' in home
    assert '<meta property="og:description" content="A test site.">' in home
    assert '<meta property="og:image" content="https://example.com/img/social.png">' in home
    assert '<meta name="twitter:card" content="summary_large_image">' in home
    guide = (out / 'guide' / 'index.html').read_text(encoding='utf-8')
    assert '<meta property="og:title" content="Guide">' in guide
    assert '<meta property="og:description" content="How to use it.">' in guide
    assert '<meta property="og:image" content="https://cdn.example.com/guide.png">' in guide


def test_social_preview_without_image(tmp_path):
    """Without an image, links still share as a small summary card."""
    out = _site(tmp_path, {'index.md': '# Home\n'}, BASIC)
    home = (out / 'index.html').read_text(encoding='utf-8')
    assert 'og:image' not in home
    assert '<meta name="twitter:card" content="summary">' in home


@pytest.mark.skipif(not _supports_languages(), reason='needs MkDocs NG 1.11 (`languages`)')
def test_multi_language_site(tmp_path):
    """One config builds both languages; untranslated pages say so and pages list their translations."""
    config = BASIC + """
    languages:
      en: English
      zh:
        name: 简体中文
        site_name: 测试
    """
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'index.zh.md': '# 首页\n',
        'guide.md': '# Guide\n',
    }, config)
    home = (out / 'zh' / 'index.html').read_text(encoding='utf-8')
    assert '<html lang="zh"' in home
    assert 'sumi-untranslated' not in home
    assert '<link rel="alternate" hreflang="en" href="https://example.com/">' in home
    assert '<link rel="alternate" hreflang="zh" href="https://example.com/zh/">' in home
    assert '<link rel="alternate" hreflang="x-default" href="https://example.com/">' in home
    guide = (out / 'zh' / 'guide' / 'index.html').read_text(encoding='utf-8')
    assert 'sumi-untranslated' in guide
    assert '本页还没有翻译，下面是 English 版本。' in guide
    assert 'lang="en"' in guide
    # The language menu links to the same page in the other language.
    assert 'href="../../guide/" hreflang="en"' in guide
    assert 'sumi-untranslated' not in (out / 'guide' / 'index.html').read_text(encoding='utf-8')
    robots = (out / 'robots.txt').read_text(encoding='utf-8')
    assert 'Sitemap: https://example.com/sitemap.xml\n' in robots
    assert 'Sitemap: https://example.com/zh/sitemap.xml\n' in robots
    assert not (out / 'zh' / 'robots.txt').exists()


def test_robots_txt(tmp_path):
    """Written at the root of a host only, and never over the site's own."""
    out = _site(tmp_path / 'a', {'index.md': '# Home\n'}, BASIC)
    assert (out / 'robots.txt').read_text(encoding='utf-8') == (
        'User-agent: *\nAllow: /\n\nSitemap: https://example.com/sitemap.xml\n')
    sub = _site(tmp_path / 'b', {'index.md': '# Home\n'}, BASIC.replace('https://example.com/', 'https://example.com/docs/'))
    assert not (sub / 'robots.txt').exists()
    own = _site(tmp_path / 'c', {'index.md': '# Home\n', 'robots.txt': 'User-agent: *\nDisallow: /\n'}, BASIC)
    assert (own / 'robots.txt').read_text(encoding='utf-8') == 'User-agent: *\nDisallow: /\n'


def test_copy_formatted(tmp_path):
    """The page menu offers Copy with formatting, and typeset.js ships; the option removes the item."""
    out = _site(tmp_path / 'a', {'index.md': '# Home\n'}, BASIC)
    assert 'data-sumi-copy-rich' in (out / 'index.html').read_text(encoding='utf-8')
    assert (out / 'assets' / 'js' / 'typeset.js').is_file()
    off = _site(tmp_path / 'b', {'index.md': '# Home\n'}, BASIC.replace('      - sumi\n', '      - sumi:\n          copy_formatted: false\n'))
    assert 'data-sumi-copy-rich' not in (off / 'index.html').read_text(encoding='utf-8')


def test_theme_env_from_other_plugins(tmp_path):
    """Plugins that render main.html with a fresh `theme.get_env()` (print-site does) get Sumi's helpers."""
    from mkdocs.plugins import BasePlugin

    out = {}

    class RenderLater(BasePlugin):
        def on_post_build(self, *, config):
            env = config.theme.get_env()
            out['html'] = env.get_template('main.html').render(config=config, base_url='.', nav=[], page=None)

    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs' / 'index.md').write_text('# Home\n', encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text(textwrap.dedent(BASIC), encoding='utf-8')
    cfg = load_config(str(tmp_path / 'mkdocs.yml'))
    cfg.plugins['render-later'] = RenderLater()
    build.build(cfg)
    assert 'class="sumi-skip"' in out['html']


def test_section_index_link_is_outside_the_toggle(tmp_path):
    """A section's index link sits next to its <summary>, not inside it (no control inside a control)."""
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'docs/index.md': '# Docs\n',
        'docs/guide/index.md': '# Guide\n',
        'docs/guide/one.md': '# One\n',
        'docs/more/two.md': '# Two\n',
    }, BASIC)
    html = (out / 'docs' / 'guide' / 'one' / 'index.html').read_text(encoding='utf-8')
    html = html.split('<nav class="sumi-nav">')[1].split('</nav>')[0]
    summaries = re.findall(r'<summary\b.*?</summary>', html, re.S)
    assert summaries and not any('<a ' in s for s in summaries)
    assert re.search(r'<a class="sumi-nav-head" href="\.\./">Guide</a>', html)
    assert '<summary class="sumi-nav-toggle" aria-label="Guide">' in html
    # A section without an index page keeps its title inside the toggle.
    assert re.search(r'<summary><span>More</span>', html)


def test_theme_without_plugin_says_what_is_missing(tmp_path):
    with pytest.raises(jinja2.TemplateNotFound, match='needs its plugin'):
        _site(tmp_path, {'index.md': '# Home\n'}, 'site_name: Test\ntheme: sumi\n')


def test_blog_tags_written_as_one_string(tmp_path):
    out = _site(tmp_path, {
        'blog/index.md': '# Blog\n',
        'blog/posts/2026-01-02-hello.md': """
            ---
            tags: release
            ---
            # Hello
        """,
        'blog/posts/2026-01-03-more.md': """
            ---
            tags: [news, null]
            ---
            # More
        """,
    }, BASIC + '    extra:\n      sumi:\n        blog: blog/index.md\n')
    html = (out / 'blog' / 'index.html').read_text(encoding='utf-8')
    assert re.findall(r'class="sumi-tag" href="[^"]*" data-tag="([^"]*)"', html) == ['news', 'release']
    assert (out / 'blog' / 'tags' / 'release' / 'index.html').is_file()


def test_invalid_date_in_post_name_warns(tmp_path, caplog):
    _site(tmp_path, {
        'blog/index.md': '# Blog\n',
        'blog/posts/2026-13-45-oops.md': '# Oops\n',
    }, BASIC + '    extra:\n      sumi:\n        blog: blog/index.md\n')
    assert 'invalid date in its name: 2026-13-45' in caplog.text


def test_meta_values_are_escaped(tmp_path):
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'page.md': """
            ---
            description: The "fast" way <b>now</b>
            ---
            # Fish & "chips"
        """,
    }, BASIC)
    html = (out / 'page' / 'index.html').read_text(encoding='utf-8')
    assert '<meta name="description" content="The &#34;fast&#34; way &lt;b&gt;now&lt;/b&gt;">' in html
    assert '<meta property="og:title" content="Fish &amp; &#34;chips&#34;">' in html


@pytest.mark.parametrize(('meta', 'message'), [
    ('template: landing.html\nhero: just a string', "'hero' must be a mapping"),
    ('template: landing.html\nsections: features', "'sections' must be a list"),
    ('template: releases.html\nreleases:\n  - just-a-string', 'must be a mapping'),
])
def test_malformed_front_matter_is_a_clear_error(tmp_path, caplog, meta, message):
    with pytest.raises(Abort):
        _site(tmp_path, {'index.md': f'---\n{meta}\n---\n# Home\n'}, BASIC)
    assert message in caplog.text
    assert 'Traceback' not in caplog.text


def test_every_language_has_every_string():
    """Each interface language translates every key, with the same placeholders as English."""
    import string

    from mkdocs_sumi.i18n import STRINGS

    def fields(text):
        return {f for _, f, _, _ in string.Formatter().parse(text) if f}

    for code, table in STRINGS.items():
        assert set(table) == set(STRINGS['en']), code
        for key, text in table.items():
            assert fields(text) == fields(STRINGS['en'][key]), (code, key)


@pytest.mark.parametrize(('locale', 'lang', 'text'), [
    ('de', 'de', 'Auf dieser Seite'),
    ('ja', 'ja', 'このページの内容'),
    ('pt_BR', 'pt-BR', 'Nesta página'),
])
def test_interface_language(tmp_path, locale, lang, text):
    config = BASIC.replace('      name: sumi\n', f'      name: sumi\n      locale: {locale}\n')
    out = _site(tmp_path, {'index.md': '# Home\n\n## One\n\n## Two\n'}, config)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert f'<html lang="{lang}" data-palette' in html
    assert text in html


def test_material_language_key_is_honoured(tmp_path):
    """A site moving from Material keeps `theme.language` and gets its interface language."""
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      language: fr\n')
    out = _site(tmp_path, {'index.md': '# Home\n\n## One\n\n## Two\n'}, config)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert '<html lang="fr"' in html
    assert 'Sur cette page' in html
    assert '<meta property="og:locale" content="fr_FR">' in html


def test_right_to_left_language(tmp_path):
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      locale: ar\n')
    out = _site(tmp_path, {'index.md': '# Home\n\n## One\n\n## Two\n'}, config)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert '<html lang="ar" dir="rtl"' in html
    assert 'في هذه الصفحة' in html


def test_dates_in_the_page_language():
    from mkdocs_sumi.i18n import format_date

    assert format_date(2026, 11, 5, 'en') == 'November 5, 2026'
    assert format_date(2026, 11, 5, 'en', short=True) == 'Nov 5, 2026'
    assert format_date(2026, 11, 5, 'de') == '5. November 2026'
    assert format_date(2026, 11, 5, 'es') == '5 de noviembre de 2026'
    assert format_date(2026, 11, 5, 'ko') == '2026년 11월 5일'
    assert format_date(2026, 11, 5, 'zh_TW') == '2026年11月5日'


def test_bilingual_view_only_on_translated_pages(tmp_path):
    config = BASIC + """
    languages:
      en: English
      zh:
        name: 简体中文
    """
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'index.zh.md': '# 首页\n',
        'guide.md': '# Guide\n',
    }, config)
    home = (out / 'index.html').read_text(encoding='utf-8')
    assert 'data-sumi-compare' in home
    assert 'class="sumi-compare"' in home
    assert '"href": "zh/", "lang": "zh", "name": "\\u7b80\\u4f53\\u4e2d\\u6587"' in home
    zh_home = (out / 'zh' / 'index.html').read_text(encoding='utf-8')
    assert '"href": "../", "lang": "en"' in zh_home
    # Not translated: no bilingual view in either language.
    assert 'data-sumi-compare' not in (out / 'guide' / 'index.html').read_text(encoding='utf-8')
    assert 'data-sumi-compare' not in (out / 'zh' / 'guide' / 'index.html').read_text(encoding='utf-8')


def test_bilingual_view_can_be_turned_off(tmp_path):
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      bilingual_view: false\n') + """
    languages:
      en: English
      zh: 简体中文
    """
    out = _site(tmp_path, {'index.md': '# Home\n', 'index.zh.md': '# 首页\n'}, config)
    assert 'data-sumi-compare' not in (out / 'index.html').read_text(encoding='utf-8')


def test_language_suggestion_bar(tmp_path):
    config = BASIC + """
    languages:
      en: English
      zh:
        name: 简体中文
    """
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'index.zh.md': '# 首页\n',
        'guide.md': '# Guide\n',
        'quiet.md': '---\nlanguage_suggest: false\n---\n# Quiet\n',
        'quiet.zh.md': '# 安静\n',
    }, config)
    home = (out / 'index.html').read_text(encoding='utf-8')
    # Written in the language it offers, hidden until the page finds the reader prefers it:
    # one sentence, whose link is the name of the language.
    assert '<div class="sumi-lang-suggest" data-lang="zh" lang="zh" hidden>' in home
    assert '<span>本页有<a href="zh/" hreflang="zh" title="切换到简体中文" data-lang-link>简体中文</a>版本。</span>' in home
    zh_home = (out / 'zh' / 'index.html').read_text(encoding='utf-8')
    assert ('<span>This page is also available in <a href="../" hreflang="en" title="Switch to English" data-lang-link>'
            'English</a>.</span>') in zh_home
    # With the other notices, above the header.
    assert home.index('class="sumi-notices"') < home.index('sumi-lang-suggest"') < home.index('class="sumi-header"')
    # Not offered where there is no translation, nor where the page turns it off.
    assert 'sumi-lang-suggest"' not in (out / 'guide' / 'index.html').read_text(encoding='utf-8')
    assert 'sumi-lang-suggest"' not in (out / 'quiet' / 'index.html').read_text(encoding='utf-8')
    off = _site(tmp_path / 'off', {'index.md': '# Home\n', 'index.zh.md': '# 首页\n'},
                config.replace('      name: sumi\n', '      name: sumi\n      language_suggest: false\n'))
    assert 'sumi-lang-suggest"' not in (off / 'index.html').read_text(encoding='utf-8')


def test_language_suggestion_on_the_home_page_only(tmp_path):
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      language_suggest: home\n') + """
    languages:
      en: English
      zh: 简体中文
    """
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'index.zh.md': '# 首页\n',
        'guide.md': '# Guide\n',
        'guide.zh.md': '# 指南\n',
        'start.md': '---\nlanguage_suggest: true\n---\n# Start\n',
        'start.zh.md': '# 开始\n',
    }, config)
    assert 'sumi-lang-suggest"' in (out / 'index.html').read_text(encoding='utf-8')
    assert 'sumi-lang-suggest"' in (out / 'zh' / 'index.html').read_text(encoding='utf-8')
    assert 'sumi-lang-suggest"' not in (out / 'guide' / 'index.html').read_text(encoding='utf-8')
    # A page can still ask for it.
    assert 'sumi-lang-suggest"' in (out / 'start' / 'index.html').read_text(encoding='utf-8')


def test_feedback_widget(tmp_path):
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      feedback: true\n')
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'quiet.md': '---\nhide: [feedback]\n---\n# Quiet\n',
    }, config)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert '<form class="sumi-feedback" data-pagefind-ignore hidden>' in html
    assert 'Was this page helpful?' in html
    assert html.count('class="sumi-feedback-btn"') == 2
    assert 'sumi-feedback' not in (out / 'quiet' / 'index.html').read_text(encoding='utf-8')


def test_feedback_reads_material_settings(tmp_path):
    config = BASIC + """
    extra:
      analytics:
        provider: google
        property: G-TEST
        feedback:
          title: Useful?
          ratings:
            - icon: material/emoticon-happy-outline
              name: Helpful
              data: 1
              note: 'Thanks! <a href="https://example.com/?t={title}">Tell us more</a>'
            - icon: material/emoticon-sad-outline
              name: Not helpful
              data: 0
              note: Thanks for telling us.
    """
    out = _site(tmp_path, {'index.md': '# Home\n'}, config)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert 'Useful?' in html and 'Not helpful' in html
    assert 'data-note="Thanks! &lt;a href=&#34;https://example.com/?t={title}&#34;&gt;Tell us more&lt;/a&gt;"' in html
    # Material's emoticon icons become Lucide thumbs.
    assert 'M15 5.88 14 10h5.83' in html and 'M9 18.12 10 14H4.17' in html
    assert "gtag('config', \"G-TEST\")" in html


def test_giscus_comments(tmp_path):
    config = BASIC.replace('      name: sumi\n', """      name: sumi
      locale: zh
      comments:
        provider: giscus
        repo: acme/docs
        repo_id: R_1
        category: Comments
        category_id: DIC_1
""")
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'off.md': '---\ncomments: false\n---\n# Off\n',
    }, config)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert 'class="sumi-giscus" data-repo="acme/docs" data-repo-id="R_1"' in html
    assert 'data-lang="zh-CN"' in html
    assert 'id="__comments"' in html
    assert 'sumi-giscus' not in (out / 'off' / 'index.html').read_text(encoding='utf-8')


def test_giscus_comments_opt_in(tmp_path):
    config = BASIC.replace('      name: sumi\n', """      name: sumi
      comments:
        repo: acme/docs
        opt_in: true
""")
    out = _site(tmp_path, {'index.md': '# Home\n', 'on.md': '---\ncomments: true\n---\n# On\n'}, config)
    assert 'sumi-giscus' not in (out / 'index.html').read_text(encoding='utf-8')
    assert 'sumi-giscus' in (out / 'on' / 'index.html').read_text(encoding='utf-8')


def test_share_links(tmp_path):
    config = BASIC.replace('      name: sumi\n', """      name: sumi
      share: [x, bluesky, mastodon, linkedin, hackernews, reddit, email, copy, native, nope]
""")
    post = '---\ndate: 2026-01-02\n---\n# Hello & welcome\n\nText.\n'
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'on.md': '---\nshare: true\n---\n# On\n',
        'own.md': '---\nshare: [telegram, weibo]\n---\n# Own\n',
        'blog/posts/2026-01-02-hello.md': post,
        'blog/posts/2026-01-03-off.md': '---\ndate: 2026-01-03\nshare: false\n---\n# Off\n',
    }, config)
    html = (out / 'blog' / '2026' / '01' / '02' / 'hello' / 'index.html').read_text(encoding='utf-8')
    url = 'https%3A%2F%2Fexample.com%2Fblog%2F2026%2F01%2F02%2Fhello%2F'
    assert 'class="sumi-share"' in html
    assert f'href="https://x.com/intent/post?text=Hello%20%26%20welcome&amp;url={url}"' in html
    assert f'href="https://bsky.app/intent/compose?text=Hello%20%26%20welcome%20{url}"' in html
    assert f'href="https://share.joinmastodon.org/#text=Hello%20%26%20welcome%20{url}"' in html
    assert f'href="https://www.linkedin.com/sharing/share-offsite/?url={url}"' in html
    assert f'href="https://news.ycombinator.com/submitlink?u={url}&amp;t=Hello%20%26%20welcome"' in html
    assert f'href="mailto:?subject=Hello%20%26%20welcome&amp;body={url}" aria-label="Email" title="Email" data-share="email"' in html
    assert 'data-sumi-share-copy="https://example.com/blog/2026/01/02/hello/"' in html
    assert '<li hidden><button type="button" class="sumi-share-btn" aria-label="More" title="More" data-sumi-share-native=' in html
    # In the order given, each a round icon button; an unknown name is left out.
    names = re.findall(r'class="sumi-share-btn"[^>]*aria-label="([^"]+)"', html)
    assert names == ['X', 'Bluesky', 'Mastodon', 'LinkedIn', 'Hacker News', 'Reddit', 'Email', 'Copy link', 'More']
    assert 'sumi-share' not in (out / 'blog' / '2026' / '01' / '03' / 'off' / 'index.html').read_text(encoding='utf-8')
    # Pages other than posts only when they ask.
    assert 'sumi-share' not in (out / 'index.html').read_text(encoding='utf-8')
    assert 'data-share="hackernews"' in (out / 'on' / 'index.html').read_text(encoding='utf-8')
    own = (out / 'own' / 'index.html').read_text(encoding='utf-8')
    assert re.findall(r'data-share="(\w+)"', own) == ['telegram', 'weibo']


def test_share_links_in_chinese_need_site_url(tmp_path):
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      locale: zh\n      share: [weibo, email, copy]\n')
    post = {'blog/posts/2026-01-02-hello.md': '---\ndate: 2026-01-02\n---\n# 你好\n'}
    out = _site(tmp_path / 'a', {'index.md': '# Home\n', **post}, config)
    html = (out / 'blog' / '2026' / '01' / '02' / 'hello' / 'index.html').read_text(encoding='utf-8')
    assert re.findall(r'class="sumi-share-btn"[^>]*aria-label="([^"]+)"', html) == ['微博', '邮件', '复制链接']
    assert 'aria-label="分享"' in html
    # Without site_url there is no address to share.
    out = _site(tmp_path / 'b', {'index.md': '# Home\n', **post}, config.replace('    site_url: https://example.com/\n', ''))
    assert 'sumi-share' not in (out / 'blog' / '2026' / '01' / '02' / 'hello' / 'index.html').read_text(encoding='utf-8')


def test_share_qr_code(tmp_path):
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      locale: zh\n      share: [wechat, qr, x]\n')
    post = {'blog/posts/2026-01-02-hello.md': '---\ndate: 2026-01-02\n---\n# 你好\n'}
    out = _site(tmp_path, {'index.md': '# Home\n', **post}, config)
    html = (out / 'blog' / '2026' / '01' / '02' / 'hello' / 'index.html').read_text(encoding='utf-8')
    # Drawn when the site is built, inside <details>: no script needed to open it.
    assert html.count('<details class="sumi-share-qr">') == 2
    assert html.count('<svg class="sumi-qr"') == 2
    assert '用微信扫一扫，在手机上阅读或分享' in html and '扫码在手机上打开本页' in html
    assert re.findall(r'class="sumi-share-btn"[^>]*aria-label="([^"]+)"', html) == ['微信', '二维码', 'X']
    # The dark modules are those of the page address.
    import segno
    matrix = segno.make('https://example.com/blog/2026/01/02/hello/', error='m', micro=False).matrix
    svg = re.search(r'<svg class="sumi-qr".*?</svg>', html).group(0)
    drawn = set()
    for x, y, w in re.findall(r'M(\d+) (\d+)h(\d+)v1h-\d+z', svg):
        drawn.update((int(x) - 2 + i, int(y) - 2) for i in range(int(w)))
    assert drawn == {(x, y) for y, row in enumerate(matrix) for x, v in enumerate(row) if v}


def test_json_ld_and_noindex(tmp_path):
    files = {
        'index.md': '# Home\n',
        'guide/index.md': '# Guide\n',
        'guide/setup.md': '---\ndescription: Set it up.\n---\n# Setup\n',
        'draft.md': '---\nnoindex: true\n---\n# Draft\n',
        'blog/posts/2026-01-02-hello.md': '---\ndate: 2026-01-02\n---\n# Hello\n',
    }
    out = _site(tmp_path, files, BASIC)

    def graph(path):
        html = (out / path).read_text(encoding='utf-8')
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html).group(1))
        return {g['@type']: g for g in data['@graph']}

    home = graph('index.html')
    assert list(home) == ['WebSite'] and home['WebSite']['url'] == 'https://example.com/'
    setup = graph('guide/setup/index.html')
    assert setup['TechArticle']['headline'] == 'Setup' and setup['TechArticle']['description'] == 'Set it up.'
    crumbs = setup['BreadcrumbList']['itemListElement']
    assert [c['item'] for c in crumbs] == ['https://example.com/', 'https://example.com/guide/', 'https://example.com/guide/setup/']
    post = graph('blog/2026/01/02/hello/index.html')
    assert post['BlogPosting']['datePublished'] == '2026-01-02'
    # noindex: a robots meta tag, and the page leaves sitemap.xml.
    assert '<meta name="robots" content="noindex, follow">' in (out / 'draft' / 'index.html').read_text(encoding='utf-8')
    assert 'name="robots"' not in (out / 'guide' / 'setup' / 'index.html').read_text(encoding='utf-8')
    sitemap = (out / 'sitemap.xml').read_text(encoding='utf-8')
    assert 'https://example.com/draft/' not in sitemap and 'https://example.com/guide/setup/' in sitemap
    # The whole site, with a page opting back in.
    site_wide = BASIC.replace('      name: sumi\n', '      name: sumi\n      noindex: true\n')
    out = _site(tmp_path / 'all', {'index.md': '# Home\n', 'on.md': '---\nnoindex: false\n---\n# On\n'}, site_wide)
    assert 'name="robots"' in (out / 'index.html').read_text(encoding='utf-8')
    assert 'name="robots"' not in (out / 'on' / 'index.html').read_text(encoding='utf-8')
    assert re.findall(r'<loc>([^<]+)</loc>', (out / 'sitemap.xml').read_text(encoding='utf-8')) == ['https://example.com/on/']


def test_old_version_points_to_latest(tmp_path):
    config = BASIC.replace('      name: sumi\n', """      name: sumi
      versions:
        - {title: '2.0', path: ''}
        - {title: '1.0', path: v1/}
""")
    files = {'index.md': '# Home\n', 'setup.md': '# Setup\n', 'v1/index.md': '# Old home\n',
             'v1/setup.md': '# Old setup\n', 'v1/gone.md': '# Gone\n'}
    out = _site(tmp_path, files, config)
    old = (out / 'v1' / 'setup' / 'index.html').read_text(encoding='utf-8')
    assert '<link rel="canonical" href="https://example.com/setup/">' in old
    # A page the latest version dropped keeps its own address.
    assert '<link rel="canonical" href="https://example.com/v1/gone/">' in (out / 'v1' / 'gone' / 'index.html').read_text(encoding='utf-8')
    assert '/v1/' not in (out / 'sitemap.xml').read_text(encoding='utf-8')


def test_404_page_has_strings_and_pages(tmp_path):
    out = _site(tmp_path, {'index.md': '# Home\n', 'setup.md': '# Setup\n'}, BASIC)
    html = (out / '404.html').read_text(encoding='utf-8')
    assert 'class="sumi-404-guess"' in html and 'Perhaps you were looking for' in html
    assert '"t":"Setup","u":"setup/"' in html
    assert '"not_found_guess":"Perhaps you were looking for"' in html


@pytest.mark.parametrize(('analytics', 'expected'), [
    ('provider: plausible\n        domain: docs.example.com', ['"docs.example.com"', 'https://plausible.io/js/script.js']),
    ('provider: umami\n        website_id: abc-123\n        src: https://stats.example.com/script.js',
     ['"abc-123"', '"https://stats.example.com/script.js"']),
    ('provider: cloudflare\n        token: 0123abcd', ['token: "0123abcd", spa: false', 'https://static.cloudflareinsights.com/beacon.min.js']),
])
def test_privacy_friendly_analytics(tmp_path, analytics, expected):
    config = BASIC + f"""
    extra:
      analytics:
        {analytics}
    """
    html = (_site(tmp_path, {'index.md': '# Home\n'}, config) / 'index.html').read_text(encoding='utf-8')
    for text in expected:
        assert text in html
    assert "window.name !== 'sumi-pane'" in html
    assert 'googletagmanager' not in html


def test_expandable_table(tmp_path):
    out = _site(tmp_path, {'index.md': '# Home\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n{.expand .compact}\n'}, BASIC)
    html = (out / 'index.html').read_text(encoding='utf-8')
    assert 'class="sumi-table sumi-table--compact sumi-table--expand"' in html


def test_gallery_columns_and_style_combine(tmp_path):
    out = _site(tmp_path, {'index.md': '# Home\n\n- ![a](a.png)\n- ![b](b.png)\n{.gallery cols="2" style="--ratio: 16 / 10"}\n'}, BASIC)
    assert 'style="--cols:2;--ratio: 16 / 10"' in (out / 'index.html').read_text(encoding='utf-8')


GITHUB_RELEASES = [
    {'tag_name': 'v0.3.0', 'name': 'v0.3.0', 'draft': True, 'published_at': None, 'body': 'Not out yet.'},
    {'tag_name': 'v0.2.0', 'name': 'v0.2.0', 'published_at': '2026-11-05T16:35:46Z', 'prerelease': False,
     'body': '<!-- Optional: add a release summary here -->\r\nLanguages and comments.\r\n\r\n'
             '## 🚀 New features\r\n\r\n- Ten more languages by @octo-cat in #22\r\n\r\n'
             '**Full Changelog**: https://github.com/o/r/compare/v0.1.0...v0.2.0\r\n',
     'assets': [{'name': 'app.zip', 'browser_download_url': 'https://github.com/o/r/app.zip', 'size': 2_500_000,
                 'digest': 'sha256:' + 'a' * 64}]},
    {'tag_name': 'v0.1.1', 'name': 'Small fixes', 'published_at': '2026-11-02T08:00:00Z', 'prerelease': True,
     'body': '## What\'s Changed\r\n* Fix it by @octo-cat in https://github.com/o/r/pull/5\r\n'},
]
PYPI = {'releases': {
    '0.1.1': [
        {'filename': 'r-0.1.1.tar.gz', 'url': 'https://files/r-0.1.1.tar.gz', 'size': 1200,
         'digests': {'sha256': 'b' * 64}},
        {'filename': 'r-0.1.1-py3-none-any.whl', 'url': 'https://files/r-0.1.1-py3-none-any.whl', 'size': 900,
         'digests': {'sha256': 'c' * 64}},
    ],
    '0.2.0': [{'filename': 'r-0.2.0.tar.gz', 'url': 'https://files/r-0.2.0.tar.gz', 'size': 1,
               'digests': {'sha256': 'd' * 64}}],
}}


@pytest.fixture
def remote(monkeypatch):
    from mkdocs_sumi import releases

    calls = []

    def get_json(url):
        calls.append(url)
        if url.startswith('https://api.github.com/repos/o/r/releases'):
            return GITHUB_RELEASES
        if url == 'https://pypi.org/pypi/r/json':
            return PYPI
        raise OSError('offline')

    monkeypatch.setattr(releases, '_get_json', get_json)
    monkeypatch.setattr(releases, '_cache', {})
    return calls


def test_releases_from_github_and_pypi(tmp_path, remote):
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'releases.md': """
            ---
            template: releases.html
            releases:
              github: o/r
              pypi: r
              file: releases.yml
            ---
            # Releases
        """,
        'releases.yml': """
            - version: 0.1.1
              summary: Hand-written summary.
            - version: 0.0.9
              date: 2026-10-01
              notes: Only in the file.
        """,
    }, BASIC)
    html = (out / 'releases' / 'index.html').read_text(encoding='utf-8')
    # Drafts are left out; GitHub's order, then file-only versions by date.
    assert 'v0-3-0' not in html
    assert html.index('id="v0-2-0"') < html.index('id="v0-1-1"') < html.index('id="v0-0-9"')
    # The first paragraph is the summary; comments go; headings move down; refs and users link.
    assert '<p class="sumi-release-summary">Languages and comments.</p>' in html
    assert 'Optional: add a release summary' not in html
    assert '<h4>🚀 New features</h4>' in html
    assert '<a href="https://github.com/octo-cat">@octo-cat</a>' in html
    assert '<a href="https://github.com/o/r/issues/22">#22</a>' in html
    assert '<a href="https://github.com/o/r/compare/v0.1.0...v0.2.0">' in html
    # GitHub assets win over PyPI's; PyPI fills in the rest, wheels first.
    assert 'app.zip' in html and 'data-copy="' + 'a' * 64 + '"' in html and '2.5 MB' in html
    assert 'r-0.2.0.tar.gz' not in html
    assert html.index('r-0.1.1-py3-none-any.whl') < html.index('r-0.1.1.tar.gz')
    assert '1.2 KB' in html
    # The file's fields win; a GitHub name that isn't the tag is the title; pre-releases are marked.
    assert 'Hand-written summary.' in html
    assert 'Small fixes' in html
    assert 'sumi-release--prerelease' in html
    assert '<a href="https://github.com/o/r/pull/5">https://github.com/o/r/pull/5</a>' in html


def test_releases_sources_are_read_once(tmp_path, remote):
    page = '---\ntemplate: releases.html\nreleases:\n  github: o/r\n---\n# Releases\n'
    _site(tmp_path, {'index.md': '# Home\n', 'a.md': page, 'b.md': page}, BASIC)
    assert len(remote) == 1


def test_releases_unreachable_source_warns_and_keeps_the_file(tmp_path, remote, caplog):
    out = _site(tmp_path, {
        'index.md': '# Home\n',
        'releases.md': '---\ntemplate: releases.html\nreleases:\n  github: x/offline\n  file: releases.yml\n---\n# R\n',
        'releases.yml': '- version: 1.0.0\n  notes: From the file.\n- version: 0.9.0\n',
    }, BASIC)
    assert "couldn't read the releases of x/offline from GitHub: offline" in caplog.text
    html = (out / 'releases' / 'index.html').read_text(encoding='utf-8')
    assert html.index('id="v1-0-0"') < html.index('id="v0-9-0"')
    assert 'From the file.' in html


def test_releases_unknown_source_is_a_clear_error(tmp_path, caplog):
    with pytest.raises(Abort):
        _site(tmp_path, {'index.md': '---\ntemplate: releases.html\nreleases:\n  gitlab: o/r\n---\n# R\n'}, BASIC)
    assert "Unknown 'releases' keys in 'index.md': gitlab" in caplog.text


def test_landing_docs_and_include_sections(tmp_path):
    (tmp_path / 'overrides' / 'partials').mkdir(parents=True)
    (tmp_path / 'overrides' / 'partials' / 'checker.html').write_text('<div class="my-checker">{{ page.title }}</div>')
    (tmp_path / 'overrides' / 'partials' / 'tools.html').write_text('<p class="my-tools">spec.json</p>')
    site = _site(tmp_path, {
        'index.md': """
            ---
            template: landing.html
            hero: {title: Spec, text: A specification.}
            sections:
              - {type: content, toc: true, id: spec, aside: partials/tools.html}
              - {type: include, template: partials/checker.html, title: Try it, class: is-dark}
            ---
            # Spec 1.0

            ## Summary

            Text.

            ## Rules

            More.
            """,
    }, BASIC.replace('  name: sumi\n', '  name: sumi\n      custom_dir: overrides\n'))
    html = (site / 'index.html').read_text()
    docs = html[html.index('sumi-land-docs'):html.index('sumi-land-include')]
    assert 'id="spec"' in html
    assert 'sumi-rail' in docs and 'sumi-toc-inline' in docs and 'href="#rules"' in docs
    assert '<p class="my-tools">spec.json</p>' in docs
    assert '<h2 id="rules">' in docs and 'data-pagefind-body' in docs
    include = html[html.index('sumi-land-include'):]
    assert 'is-dark' in include and 'Try it' in include
    assert '<div class="my-checker">Spec 1.0</div>' in include


def test_versions_in_folders(tmp_path):
    site = _site(tmp_path, {
        'index.md': '# Latest\n',
        'v1/index.md': '# Old\n',
    }, BASIC.replace('  name: sumi\n', '  name: sumi\n      versions:\n        - {title: "2.0", path: ""}\n        - {title: "1.0", path: v1/}\n'))
    latest = (site / 'index.html').read_text()
    assert 'sumi-version-current">2.0<' in latest
    assert '<div class="sumi-version-banner" hidden></div>' in latest
    old = (site / 'v1' / 'index.html').read_text()
    assert 'sumi-version-current">1.0<' in old
    assert re.search(r'<div class="sumi-version-banner">You are reading [^<]*<a href="\.\./">', old)
    assert 'href="./" aria-current="true">1.0' in old
    # With the other notices, above the header.
    assert old.index('class="sumi-notices"') < old.index('class="sumi-version-banner"') < old.index('class="sumi-header"')


def test_version_banner_can_be_left_out(tmp_path):
    versions = ('      versions:\n        - {title: "3.0", path: ""}\n        - {title: "2.0 LTS", path: v2/, banner: false}\n'
                '        - {title: "1.0", path: v1/}\n')
    files = {
        'index.md': '# Latest\n',
        'v2/index.md': '# Supported\n',
        'v1/index.md': '# Old\n',
        'v1/quiet.md': '---\nversion_banner: false\n---\n# Quiet\n',
    }
    site = _site(tmp_path, files, BASIC.replace('  name: sumi\n', '  name: sumi\n' + versions))
    # A version that is still supported says nothing; an old one does, unless the page opts out.
    assert 'sumi-version-banner' not in (site / 'v2' / 'index.html').read_text()
    assert '<div class="sumi-version-banner">You are reading' in (site / 'v1' / 'index.html').read_text()
    assert 'sumi-version-banner' not in (site / 'v1' / 'quiet' / 'index.html').read_text()
    off = _site(tmp_path / 'off', files, BASIC.replace('  name: sumi\n', '  name: sumi\n      version_banner: false\n' + versions))
    for page in ('index.html', 'v1/index.html', 'v2/index.html'):
        assert 'sumi-version-banner' not in (off / page).read_text()


def test_main_html_override_reaches_every_template(tmp_path):
    (tmp_path / 'overrides').mkdir()
    (tmp_path / 'overrides' / 'main.html').write_text(
        '{% extends "base.html" %}{% block extrahead %}<meta name="x-test" content="1">{% endblock %}')
    site = _site(tmp_path, {
        'index.md': '---\ntemplate: landing.html\nhero: {title: Hi}\n---\n',
        'page.md': '# Page\n',
    }, BASIC.replace('  name: sumi\n', '  name: sumi\n      custom_dir: overrides\n'))
    for path in ('index.html', 'page/index.html', '404.html'):
        assert '<meta name="x-test" content="1">' in (site / path).read_text(), path


def test_navigation_tabs_always(tmp_path):
    site = _site(tmp_path, {
        'index.md': '---\ntemplate: landing.html\nhero: {title: Hi}\n---\n',
        'guide.md': '# Guide\n',
    }, BASIC.replace('  name: sumi\n', '  name: sumi\n      navigation_tabs: always\n'))
    for path in ('index.html', 'guide/index.html'):
        html = (site / path).read_text()
        assert 'class="sumi-tabs-nav"' in html, path
        # The header tabs are hidden on small screens, so the drawer lists them.
        # (sumi.js points the menu button at it once the page loads.)
        assert 'sumi-sidebar--tabs-only' in html and 'id="sumi-sidebar"' in html, path


def test_pages_without_a_sidebar_keep_the_nav_in_the_drawer(tmp_path):
    """With `navigation_tabs: false`, landing, wide and blog pages have no sidebar, but phones keep a menu."""
    site = _site(tmp_path, {
        'index.md': '---\ntemplate: landing.html\nhero: {title: Hi}\n---\n',
        'wide.md': '---\nlayout: wide\n---\n# Wide\n',
        'guide.md': '# Guide\n',
        'bare.md': '---\nhide: [navigation]\n---\n# Bare\n',
    }, BASIC.replace('  name: sumi\n', '  name: sumi\n      navigation_tabs: false\n'))
    for path in ('index.html', 'wide/index.html'):
        html = (site / path).read_text()
        assert 'sumi-menu-btn' in html, path
        # The aside is only the small-screen drawer, and it lists the whole nav.
        aside = html.split('id="sumi-sidebar"')[0].rsplit('<aside', 1)[1]
        assert 'sumi-sidebar--drawer-only' in aside and 'sumi-sidebar--tabs-only' not in aside, path
        assert 'class="sumi-nav"' in html and 'href="' in html.split('class="sumi-nav"')[1].split('</nav>')[0], path
    guide = (site / 'guide/index.html').read_text()
    assert '<aside class="sumi-sidebar" id="sumi-sidebar"' in guide
    # A page that hides its navigation still has no menu.
    assert 'sumi-menu-btn' not in (site / 'bare/index.html').read_text()


def test_landing_product_sections(tmp_path):
    """Cards with badges and buttons, recent posts, dark bands and markdown sections."""
    site = _site(tmp_path, {
        'index.md': """
            ---
            template: landing.html
            hero:
              title: Product
              badges: [Free, {text: Stable, tone: tip}]
            sections:
              - type: features
                id: product
                columns: 2
                items:
                  - title: Agent
                    mark: "8"
                    meta: org/agent · MIT
                    badges: [{text: Available, tone: tip}]
                    text: Runs on old hosts.
                    bullets: [Keeps its Java]
                    actions:
                      - {text: Explore, link: guide.md, primary: true}
                      - {text: GitHub, link: "https://github.com/x/y"}
              - type: stats
                items:
                  - {value: CentOS 6, label: tested in CI, link: guide.md}
              - type: steps
                tone: dark
                items: [{title: One, text: First.}]
                markdown: "Run `make`."
              - type: posts
                title: From the blog
                actions: [{text: All posts, link: blog/index.md}]
              - type: markdown
                title: Notes
                markdown: "See the [guide](guide.md)."
            ---
            """,
        'guide.md': '# Guide\n',
        'blog/2026-11-01-hello.md': '---\ntags: [News]\n---\n\n# Hello post\n\nText.\n',
    }, BASIC)
    html = (site / 'index.html').read_text()
    # A card with its own buttons is a <div>, not a link around links.
    assert '<div class="sumi-feature">' in html
    assert 'sumi-features--cards' in html and 'sumi-feature-mark' in html and 'org/agent · MIT' in html
    assert '<span class="badge tip">Available</span>' in html and '<span class="badge">Free</span>' in html
    assert 'href="guide/"' in html
    assert 'sumi-stat-link' in html
    assert 'sumi-land--dark' in html and '<code>make</code>' in html
    assert 'Hello post' in html and 'href="blog/2026/11/01/hello/"' in html and 'href="blog/"' in html
    assert 'href="guide/">guide</a>' in html
    md = (site / 'index.md').read_text()
    # The Markdown copy keeps `.md` links, which lead to the other Markdown copies.
    assert '  - Keeps its Java' in md and '  - [Explore](guide.md)' in md
    assert 'See the [guide](guide.md).' in md


def test_footer_links_and_subtitle(tmp_path):
    site = _site(tmp_path, {
        'index.md': '# Home\n',
        'about.md': '---\nsubtitle: Who we are, in *one* line.\n---\n\n# About\n\nText.\n',
    }, BASIC.replace("      announcement: 'New: <a href=\"blog/\">the blog</a>'\n", """      footer_links:
        - title: Company
          links:
            - {text: About, link: about/}
            - {text: Mail, link: "mailto:a@b.c"}
            - Based in the EU
""") + '    not_in_nav: /about.md\n')
    about = (site / 'about' / 'index.html').read_text()
    assert '</h1><p class="sumi-subtitle">Who we are, in <em>one</em> line.</p>' in about
    assert '<div class="sumi-footer-head">Company</div>' in about
    assert '<a href="./">About</a>' in about and '<a href="mailto:a@b.c">Mail</a>' in about
    assert '<li>Based in the EU</li>' in about


def test_header_and_footer_line_up_with_centred_content(tmp_path):
    """Nothing beside the content: the header and footer take the content's width, not the window's."""
    site = _site(tmp_path, {
        'index.md': '---\ntemplate: landing.html\nhero: {title: Hi}\n---\n',
        'spec.md': '---\ntemplate: landing.html\nhero: {title: Spec}\nsections:\n  - {type: content, toc: true}\n---\n\n# Spec\n\n## Rules\n\nText.\n',
        'guide.md': '# Guide\n\n## Part\n\nText.\n',
        'bare.md': '---\nhide: [sidebar, toc]\n---\n\n# Bare\n\n## Part\n\nText.\n',
        'wide.md': '---\nlayout: wide\n---\n\n# Wide\n',
    }, BASIC)
    narrow = 'data-chrome="narrow"'
    assert narrow in (site / 'index.html').read_text()
    assert narrow in (site / 'bare' / 'index.html').read_text()
    # A sidebar, a table of contents or a full-width page keeps the header at the window's edges.
    for path in ('guide/index.html', 'wide/index.html', 'spec/index.html'):
        assert narrow not in (site / path).read_text(), path


def test_print_edition_keeps_label_targets(tmp_path):
    """Ids are prefixed in the print edition; label[for] must follow them."""
    site = _site(tmp_path, {
        'index.md': '# Home\n',
        'form.md': '# Form\n\n<form><label for="f-name">Name</label>\n<input id="f-name"></form>\n',
    }, BASIC)
    html = (site / 'print' / 'index.html').read_text()
    m = re.search(r'<label for="([^"]+)">Name', html)
    assert m and f'id="{m.group(1)}"' in html


MATERIAL = """
    site_name: Test
    theme:
      name: sumi
      palette:
        - media: "(prefers-color-scheme: light)"
          scheme: default
          primary: deep purple
        - media: "(prefers-color-scheme: dark)"
          scheme: slate
          primary: deep purple
      features:
        - content.code.copy
    plugins:
      - search
      - sumi
    extra:
      version:
        provider: mike
    nav:
      - Home: index.md
      - Guide:
        - guide/index.md
        - guide/setup.md
"""


def test_material_palette_features_and_versions(tmp_path):
    """A Material `mkdocs.yml` keeps its colour, dark mode, sidebar and versions."""
    site = _site(tmp_path, {'index.md': '# Home\n', 'guide/index.md': '# Guide\n', 'guide/setup.md': '# Setup\n'},
                 MATERIAL)
    html = (site / 'guide' / 'setup' / 'index.html').read_text()
    assert 'data-palette="auto"' in html
    assert '<style>:root{--sumi-accent:#4527a0}[data-theme="dark"]{--sumi-accent:#9575cd}</style>' in html
    # No `navigation.tabs` in Material's features: the whole nav is in the sidebar.
    assert 'class="sumi-tabs-nav"' not in html
    assert '<li class="sumi-nav-page"><a href="../..">Home</a></li>' in html
    assert 'versions: "mike"' in html


@pytest.mark.parametrize('palette, mode, accent', [
    ('{scheme: slate, primary: teal}', 'dark', '--sumi-accent:#00695c'),
    ('{scheme: default, primary: white, accent: Blue Grey}', 'light', '--sumi-accent:#37474f'),
    ('[{scheme: default, primary: amber}]', 'light', '--sumi-accent:#9a6512'),
    ('[{scheme: default, primary: custom}]', 'light', None),
])
def test_material_palette_entries(tmp_path, palette, mode, accent):
    config = BASIC.replace('      name: sumi\n', f'      name: sumi\n      palette: {palette}\n')
    html = (_site(tmp_path, {'index.md': '# Home\n'}, config) / 'index.html').read_text()
    assert f'data-palette="{mode}"' in html
    if accent:
        assert accent in html
    else:
        assert '--sumi-accent:' not in html


def test_own_accent_wins_over_material_palette(tmp_path):
    config = BASIC.replace('      name: sumi\n', '      name: sumi\n      accent: moss\n      palette: {primary: red}\n')
    html = (_site(tmp_path, {'index.md': '# Home\n'}, config) / 'index.html').read_text()
    assert '--sumi-accent:#4b6b2f' in html


def test_material_announce_and_outdated_blocks(tmp_path):
    """Material's `announce` and `outdated` blocks in `main.html` work as they did."""
    (tmp_path / 'overrides').mkdir()
    (tmp_path / 'overrides' / 'main.html').write_text(
        '{% extends "base.html" %}'
        '{% block announce %}<strong>Logfire</strong> is out{% endblock %}'
        '{% block outdated %}Old docs. <a href="{{ base_url }}/../">Latest</a>{% endblock %}')
    config = BASIC.replace("      announcement: 'New: <a href=\"blog/\">the blog</a>'\n", '').replace(
        '  name: sumi\n', '  name: sumi\n      custom_dir: overrides\n'
        '      versions:\n        - {title: "2.0", path: ""}\n        - {title: "1.0", path: v1/}\n')
    site = _site(tmp_path, {'index.md': '# Latest\n', 'v1/index.md': '# Old\n'}, config)
    latest = (site / 'index.html').read_text()
    assert '<div class="sumi-announce" data-key="Logfire is out">' in latest
    assert '<div class="sumi-announce-inner"><strong>Logfire</strong> is out</div>' in latest
    # Kept for mike, which shows the banner on an old version.
    assert '<div class="sumi-version-banner" hidden>Old docs. <a href="./../">Latest</a></div>' in latest
    old = (site / 'v1' / 'index.html').read_text()
    assert '<div class="sumi-version-banner">Old docs. <a href="../../">Latest</a></div>' in old


def test_no_announcement_bar_without_text(tmp_path):
    config = BASIC.replace("      announcement: 'New: <a href=\"blog/\">the blog</a>'\n", '')
    html = (_site(tmp_path, {'index.md': '# Home\n'}, config) / 'index.html').read_text()
    assert 'sumi-announce' not in html


def test_material_document_observable_is_available(site):
    html = (site / 'guide' / 'index.html').read_text()
    assert 'if (!window.document$) window.document$ = { subscribe:' in html


HEADER = BASIC.replace("      announcement: 'New: <a href=\"blog/\">the blog</a>'\n", """      navigation_tabs: false
      header_links:
        - {text: Docs, link: guide/, match: [api/]}
        - {text: Pricing, link: "index.md#pricing"}
        - {text: Blog, link: blog/}
        - {text: Forum, link: "https://example.org/forum"}
      header_button: {text: Get started, link: guide/start.md}
""")


def _header_link(html: str, text: str) -> str:
    m = re.search(rf'<a class="sumi-header-link[^"]*"[^>]*>{text}</a>', html)
    assert m, text
    return m.group(0)


def test_fields_are_search_results(tmp_path):
    import json

    site = _site(tmp_path, {
        'index.md': '# Home\n',
        'config.md': """
            # Configuration

            ## Options

            | Name | Type | Default | Description |
            | --- | --- | --- | --- |
            | `site_url` | string | `null` | The **canonical** address. |
            | `strict` | boolean | `false` | Stop on warnings. |
            {.fields}

            ## Later
            """,
    }, BASIC)
    docs = json.loads((site / 'search' / 'search_index.json').read_text(encoding='utf-8'))['docs']
    locs = [d['location'] for d in docs]
    entry = next(d for d in docs if d['location'] == 'config/#site_url')
    assert entry['title'] == 'site_url'
    assert entry['text'] == 'string Default null · The canonical address.'
    # After the page's own sections, before the next page.
    assert locs.index('config/#site_url') > locs.index('config/#later')
    assert locs.index('config/#strict') == locs.index('config/#site_url') + 1


def test_fields_reach_the_index_whatever_the_plugin_order(tmp_path):
    import json

    site = _site(tmp_path, {'index.md': '# Home\n\n| Name | Description |\n| --- | --- |\n| `a_b` | c |\n{.fields}\n'},
                 BASIC.replace('      - search\n      - sumi\n', '      - sumi\n      - search\n'))
    docs = json.loads((site / 'search' / 'search_index.json').read_text(encoding='utf-8'))['docs']
    assert any(d['location'] == '#a_b' for d in docs)


def test_video_paths_follow_the_page(tmp_path):
    site = _site(tmp_path, {
        'guide/index.md': '# Guide\n',
        'guide/demo.md': '# Demo\n\n![Demo](media/demo.mp4){poster="media/demo.jpg"}\n',
        'guide/media/demo.mp4': '',
        'guide/media/demo.jpg': '',
    }, BASIC)
    html = (site / 'guide' / 'demo' / 'index.html').read_text(encoding='utf-8')
    assert 'src="../media/demo.mp4"' in html and '<a href="../media/demo.mp4">Demo</a></video>' in html
    assert 'poster="../media/demo.jpg"' in html


@pytest.mark.parametrize('style', ['paper', 'github'])
def test_style_presets(tmp_path, style):
    site = _site(tmp_path, {
        'index.md': '# Home\n',
        'essay.md': '---\nstyle: paper\n---\n# Essay\n',
    }, BASIC.replace('      name: sumi\n', f'      name: sumi\n      style: {style}\n'))
    home = (site / 'index.html').read_text(encoding='utf-8')
    assert f'data-style="{style}"' in home
    assert ('inter-latin-wght-normal.woff2' in home) == (style != 'github')
    assert f'assets/css/{style}.css' in home and (site / 'assets' / 'css' / f'{style}.css').exists()
    assert 'data-style="paper"' in (site / 'essay' / 'index.html').read_text(encoding='utf-8')


def test_default_style_adds_nothing(tmp_path, caplog):
    site = _site(tmp_path, {'index.md': '# Home\n', 'other.md': '---\nstyle: neon\n---\n# Other\n'}, BASIC)
    assert 'data-style' not in (site / 'index.html').read_text(encoding='utf-8')
    assert 'paper.css' not in (site / 'index.html').read_text(encoding='utf-8')
    assert 'data-style' not in (site / 'other' / 'index.html').read_text(encoding='utf-8')
    _site(tmp_path / 'b', {'index.md': '# Home\n'}, BASIC.replace('      name: sumi\n', '      name: sumi\n      style: neon\n'))
    assert "theme.style 'neon'" in caplog.text


def test_reading_width_and_collapse_controls(tmp_path):
    site = _site(tmp_path, {'index.md': '# Home\n\n## A\n\n> [!NOTE]- More\n> Body\n'}, BASIC)
    html = (site / 'index.html').read_text(encoding='utf-8')
    assert 'data-sumi-width' in html and 'data-sumi-collapse' in html
    assert "localStorage.getItem('sumi.width')" in html


def test_header_links_and_button(tmp_path):
    site = _site(tmp_path, {
        'index.md': '# Home\n\n## Pricing\n',
        'guide/index.md': '# Guide\n',
        'guide/start.md': '# Start\n',
        'api/index.md': '# API\n',
        'blog/index.md': '# Blog\n',
    }, HEADER)
    start = (site / 'guide' / 'start' / 'index.html').read_text()
    assert 'class="sumi-header sumi-header--links"' in start
    assert _header_link(start, 'Docs') == '<a class="sumi-header-link is-active" href="../" aria-current="true">Docs</a>'
    # A Markdown file with an anchor leads to its page; a link into a page is never the current section.
    assert _header_link(start, 'Pricing') == '<a class="sumi-header-link" href="../../#pricing">Pricing</a>'
    assert _header_link(start, 'Forum') == '<a class="sumi-header-link" href="https://example.org/forum" rel="noopener">Forum</a>'
    assert '<a class="sumi-header-button" href="./">Get started</a>' in start
    # `match` makes a link current on other paths too.
    api = (site / 'api' / 'index.html').read_text()
    assert 'is-active' in _header_link(api, 'Docs')
    blog = (site / 'blog' / 'index.html').read_text()
    assert 'is-active' in _header_link(blog, 'Blog') and 'is-active' not in _header_link(blog, 'Docs')
    home = (site / 'index.html').read_text()
    assert 'is-active' not in ''.join(_header_link(home, t) for t in ('Docs', 'Pricing', 'Blog'))
    # Phones get the links and the button in the menu.
    assert '<ul class="sumi-nav-list sumi-sidebar-tabs sumi-sidebar-links">' in home
    assert '<a class="sumi-sidebar-button" href="guide/start/">Get started</a>' in home
    assert 'sumi-menu-btn' in home


def test_no_header_links_by_default(tmp_path):
    site = _site(tmp_path, {'index.md': '# Home\n'}, BASIC)
    html = (site / 'index.html').read_text()
    assert 'sumi-header-links' not in html and 'sumi-header-button' not in html and 'sumi-header--links' not in html


@pytest.mark.parametrize(('count', 'shown'), [
    (0, '0'), (101, '101'), (999, '999'), (1000, '1k'), (1234, '1.2k'), (9960, '10k'), (12345, '12k'),
])
def test_star_counts_read_as_on_github(count, shown):
    from mkdocs_sumi.plugin import format_stars

    assert format_stars(count) == shown


STARS = BASIC.replace("      announcement: 'New: <a href=\"blog/\">the blog</a>'\n", '      repo_stars: true\n') + \
    '    repo_url: https://github.com/me/project\n    repo_name: me/project\n'


def test_repo_stars(tmp_path, monkeypatch):
    from mkdocs_sumi import plugin, releases

    calls = []
    monkeypatch.setattr(plugin, '_stars', {})
    monkeypatch.setattr(releases, '_get_json', lambda url: calls.append(url) or {'stargazers_count': 1234})
    site = _site(tmp_path, {'index.md': '# Home\n', 'other.md': '# Other\n'}, STARS)
    html = (site / 'index.html').read_text()
    assert '<span class="sumi-repo-stars">1.2k</span>' in html
    assert 'class="sumi-repo sumi-repo--stars"' in html
    # Read once per build, not once per page.
    assert calls == ['https://api.github.com/repos/me/project']


def test_repo_stars_unreachable_keeps_the_plain_icon(tmp_path, monkeypatch):
    from mkdocs_sumi import plugin, releases

    def offline(url):
        raise OSError('offline')

    monkeypatch.setattr(plugin, '_stars', {})
    monkeypatch.setattr(releases, '_get_json', offline)
    cfg = STARS
    site = _site(tmp_path, {'index.md': '# Home\n'}, cfg)
    html = (site / 'index.html').read_text()
    assert 'sumi-repo-stars' not in html and 'class="sumi-icon-btn sumi-repo"' in html


def test_prefetch_and_view_transitions(tmp_path):
    site = _site(tmp_path, {'index.md': '# Home\n'}, BASIC)
    html = (site / 'index.html').read_text(encoding='utf-8')
    assert '<script type="speculationrules">' in html and '"eagerness": "moderate"' in html
    assert '@view-transition { navigation: auto; }' in html
    assert 'prefetch: true' in html
    off = _site(tmp_path / 'b', {'index.md': '# Home\n'},
                BASIC.replace('      name: sumi\n', '      name: sumi\n      prefetch: false\n      view_transitions: false\n'))
    html = (off / 'index.html').read_text(encoding='utf-8')
    assert 'speculationrules' not in html and '@view-transition' not in html and 'prefetch: false' in html


def test_page_status(tmp_path):
    site = _site(tmp_path, {
        'index.md': '# Home\n',
        'guide/index.md': '---\nstatus: beta\n---\n# Guide\n',
        'guide/fresh.md': '---\nstatus: new\n---\n# Fresh\n',
        'guide/old.md': '---\nstatus: deprecated\n---\n# Old\n',
        'guide/own.md': '---\nstatus: preview\n---\n# Own\n',
        'guide/plain.md': '# Plain\n',
    }, BASIC + '    extra:\n      status:\n        new: Recently added\n        preview: Preview build\n')
    html = (site / 'guide' / 'fresh' / 'index.html').read_text(encoding='utf-8')
    assert '<span class="sumi-status sumi-status--new" title="Recently added">New</span>' in html
    assert '<span class="sumi-status sumi-status--deprecated">Deprecated</span>' in html
    assert '<span class="sumi-status sumi-status--preview">Preview build</span>' in html
    assert 'sumi-status--beta' in html  # the section's index page, beside its heading
    assert '<div class="sumi-page-status">' in html
    plain = (site / 'guide' / 'plain' / 'index.html').read_text(encoding='utf-8')
    assert 'sumi-page-status' not in plain and 'sumi-status--new' in plain


def test_page_status_follows_the_interface_language(tmp_path):
    site = _site(tmp_path, {'index.md': '---\nstatus: deprecated\n---\n# Home\n'},
                 BASIC.replace('      name: sumi\n', '      name: sumi\n      locale: zh\n'))
    assert '>已弃用</span>' in (site / 'index.html').read_text(encoding='utf-8')


def test_abbreviations_and_glossary(tmp_path):
    (tmp_path / 'includes').mkdir()
    (tmp_path / 'includes' / 'glossary.md').write_text('*[CI]: Continuous integration\n*[API]: Application programming interface\n')
    site = _site(tmp_path, {
        'index.md': '# Home\n\nCI calls the API.\n\n*[API]: Our own API\n',
        'other.md': '# Other\n\nNo terms here except CI.\n',
        'glossary.md': '*[X]: not a page\n',
    }, BASIC.replace('      - sumi\n', '      - sumi:\n          glossary: includes/glossary.md\n'))
    html = (site / 'index.html').read_text(encoding='utf-8')
    assert '<abbr title="Continuous integration">CI</abbr>' in html
    assert '<abbr title="Our own API">API</abbr>' in html  # the page's own meaning wins
    assert '<abbr title="Continuous integration">CI</abbr>' in (site / 'other' / 'index.html').read_text(encoding='utf-8')
    # Abbreviations work without any glossary too.
    plain = _site(tmp_path / 'b', {'index.md': '# Home\n\nHTML\n\n*[HTML]: HyperText\n'}, BASIC)
    assert '<abbr title="HyperText">HTML</abbr>' in (plain / 'index.html').read_text(encoding='utf-8')


def test_glossary_in_docs_is_not_a_page(tmp_path):
    site = _site(tmp_path, {'index.md': '# Home\n\nCI\n', 'glossary.md': '*[CI]: Continuous integration\n'},
                 BASIC.replace('      - sumi\n', '      - sumi:\n          glossary: docs/glossary.md\n'))
    assert not (site / 'glossary').exists()
    assert '<abbr title="Continuous integration">CI</abbr>' in (site / 'index.html').read_text(encoding='utf-8')


def test_missing_glossary_warns(tmp_path, caplog):
    _site(tmp_path, {'index.md': '# Home\n'}, BASIC.replace('      - sumi\n', '      - sumi:\n          glossary: nope.md\n'))
    assert "glossary file 'nope.md'" in caplog.text


def _many_posts(n: int, year: int = 2026) -> dict[str, str]:
    files = {'blog/.authors.yml': 'authors:\n  jane: {name: Jane Doe, description: Writes things}\n'}
    for i in range(1, n + 1):
        month, day = (i - 1) % 12 + 1, (i - 1) // 12 + 1
        tag = 'C#' if i % 3 == 0 else 'travel'
        files[f'blog/posts/{year}-{month:02d}-{day:02d}-post-{i}.md'] = (
            f'---\nauthors: [jane]\ntags: ["{tag}"]\n---\n# Post {i}\n\nExcerpt {i}.\n')
    return files


def test_blog_pages_tags_authors_and_archive(tmp_path):
    files = _many_posts(26)
    files['blog/posts/2025-06-01-old.md'] = '---\ndraft: true\n---\n# Draft\n'
    files['blog/posts/2025-05-01-older.md'] = '---\ntags: [travel]\n---\n# Older\n'
    out = _site(tmp_path, files, BASIC.replace('      - sumi\n', '      - sumi:\n          blog:\n            pagination: 12\n'))
    blog = out / 'blog'
    # 27 posts at 12 a page: the index and two more pages; the draft is in none of them.
    index = (blog / 'index.html').read_text()
    assert index.count('class="sumi-post-card"') == 12
    assert 'href="page/2/" rel="next"' in index and 'Page 1 of 3' in index
    page3 = (blog / 'page' / '3' / 'index.html').read_text()
    assert page3.count('class="sumi-post-card"') == 3 and 'Draft' not in page3
    assert 'href="../2/" rel="prev"' in page3 and 'rel="next"' not in page3
    assert '<title>Blog · Page 3 of 3 · Test</title>' in page3 and '<h1>Blog</h1>' in page3
    assert not (blog / 'page' / '4').exists()
    # A page per tag, with `C#` kept whole in its title, and one listing every tag.
    csharp = (blog / 'tags' / 'c' / 'index.html').read_text()
    assert '<h1>C#</h1>' in csharp and csharp.count('class="sumi-post-card"') == 8
    assert 'class="sumi-tag is-active" href="./" data-tag="C#" aria-current="page"' in csharp
    tags = (blog / 'tags' / 'index.html').read_text()
    assert 'href="travel/">travel<span>19</span>' in tags
    # A page per author, with the name and description from .authors.yml.
    author = (blog / 'author' / 'jane' / 'index.html').read_text()
    assert '<h1>Jane Doe</h1>' in author and 'Writes things' in author
    assert author.count('class="sumi-post-card"') == 26
    # The archive groups every post by year; each year has a page.
    archive = (blog / 'archive' / 'index.html').read_text()
    assert archive.index('href="2026/">2026</a>') < archive.index('href="2025/">2025</a>')
    year = (blog / 'archive' / '2025' / 'index.html').read_text()
    assert 'Older' in year and 'Post 1<' not in year
    # A post links its tags and its author to their pages; none of these pages is in the sidebar.
    post = (blog / '2026' / '01' / '01' / 'post-1' / 'index.html').read_text()
    assert 'href="../../../../tags/travel/"' in post and 'href="../../../../author/jane/"' in post
    nav = post.split('<nav class="sumi-nav">')[1].split('</nav>')[0] if '<nav class="sumi-nav">' in post else ''
    assert 'archive' not in nav and 'tags' not in nav


def test_blog_listing_options(tmp_path):
    config = BASIC.replace('      - sumi\n', '      - sumi:\n          blog:\n            pagination: 0\n'
                           '            tag_pages: false\n            author_pages: false\n            archive: false\n')
    out = _site(tmp_path, _many_posts(15), config)
    blog = out / 'blog'
    index = (blog / 'index.html').read_text()
    assert index.count('class="sumi-post-card"') == 15 and 'sumi-blog-pager' not in index
    # Without tag pages, the tags filter the index in place, as before.
    assert '<button type="button" class="sumi-tag" data-tag="travel">' in index
    for path in ('page', 'tags', 'author', 'archive'):
        assert not (blog / path).exists(), path


def test_blog_from_material_keeps_its_addresses(tmp_path):
    config = BASIC.replace('      - search\n', '      - search\n      - blog:\n          pagination_per_page: 5\n')
    out = _site(tmp_path, _many_posts(11), config)
    blog = out / 'blog'
    assert (blog / 'page' / '3' / 'index.html').is_file() and not (blog / 'page' / '4').exists()
    assert (blog / 'category' / 'travel' / 'index.html').is_file() and not (blog / 'tags').exists()
    assert (blog / 'archive' / '2026' / 'index.html').is_file()


def test_landing_posts_with_excerpts(tmp_path):
    files = _many_posts(4)
    files['index.md'] = ('---\ntemplate: landing.html\nhero: {title: Hi}\nsections:\n'
                         '  - {type: posts, limit: 2, excerpt: true}\n---\n')
    out = _site(tmp_path, files, BASIC)
    html = (out / 'index.html').read_text()
    assert html.count('class="sumi-land-post-excerpt">Excerpt') == 2


def test_blog_has_one_page_by_default(tmp_path):
    out = _site(tmp_path, _many_posts(30), BASIC)
    index = (out / 'blog' / 'index.html').read_text()
    assert index.count('class="sumi-post-card"') == 30 and 'sumi-blog-pager' not in index
    assert not (out / 'blog' / 'page').exists()
    # The other listing pages are still built.
    assert (out / 'blog' / 'tags' / 'travel' / 'index.html').is_file()


def test_long_page_list_is_fetched_by_the_palette(tmp_path, monkeypatch):
    """Past NAV_INLINE_MAX entries, pages carry the first eight and the palette fetches the rest."""
    from mkdocs_sumi import plugin

    monkeypatch.setattr(plugin, 'NAV_INLINE_MAX', 5)
    files = {'index.md': '# Home\n', **{f'p{i:02}.md': f'# Page {i}\n' for i in range(12)}}
    out = _site(tmp_path, files, BASIC)
    nav = json.loads((out / 'assets' / 'sumi' / 'nav.json').read_text(encoding='utf-8'))
    assert [e['t'] for e in nav] == ['Home'] + [f'Page {i}' for i in range(12)]
    html = (out / 'p03' / 'index.html').read_text(encoding='utf-8')
    url = re.search(r'navUrl: "([^"]+)"', html).group(1)
    assert url.startswith('../assets/sumi/nav.json?v=')
    inline = json.loads(re.search(r'\n\s*nav: (\[.*?\]),\n', html).group(1))
    assert inline == nav[:8]
    # A short list stays in the page.
    small = _site(tmp_path / 'small', {'index.md': '# Home\n', 'a.md': '# A\n'}, BASIC)
    assert 'navUrl: null' in (small / 'a' / 'index.html').read_text(encoding='utf-8')
    assert not (small / 'assets' / 'sumi' / 'nav.json').exists()


def test_serve_reuses_unchanged_pages(tmp_path):
    """`mkdocs serve` renders again only the pages whose context changed, and keeps robots.txt."""
    render_cache = pytest.importorskip('mkdocs.structure.render_cache')
    output = pytest.importorskip('mkdocs.utils.output')
    if not hasattr(render_cache.RenderCache, 'get_page'):
        pytest.skip('needs the page cache of MkDocs NG 1.11')
    files = {'index.md': '# Home\n', **{f'p{i}.md': f'# Page {i}\n\nText {i}.\n' for i in range(6)}}
    for name, content in files.items():
        (tmp_path / 'docs').mkdir(exist_ok=True)
        (tmp_path / 'docs' / name).write_text(content, encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text(textwrap.dedent(BASIC), encoding='utf-8')
    site_dir = tmp_path / 'site'
    hits: list[str] = []
    get_page = render_cache.RenderCache.get_page

    def counting_get_page(self, key):
        found = get_page(self, key)
        if found is not None:
            hits.append(key)
        return found

    def rebuild() -> None:
        cfg = load_config(str(tmp_path / 'mkdocs.yml'), site_dir=str(site_dir))
        cfg.plugins.on_startup(command='serve', dirty=False)
        render_cache.active.start_build()
        build.build(cfg, serve_url='http://127.0.0.1:8000/')

    render_cache.active, output.active = render_cache.RenderCache(), output.SiteOutput()
    try:
        render_cache.RenderCache.get_page = counting_get_page  # type: ignore[method-assign]
        rebuild()
        assert hits == []
        (tmp_path / 'docs' / 'p2.md').write_text('# Page 2\n\nOther text.\n', encoding='utf-8')
        for reused in (6, 7):  # Every page but the edited one, then all of them.
            hits.clear()
            rebuild()
            assert len(hits) == reused
            assert (site_dir / 'robots.txt').is_file()
        assert 'Other text.' in (site_dir / 'p2' / 'index.html').read_text(encoding='utf-8')
    finally:
        render_cache.RenderCache.get_page = get_page  # type: ignore[method-assign]
        render_cache.active = output.active = None
