"""Sites written for Material for MkDocs switch to Sumi with two lines and keep building.

Each config here condenses patterns from public Material sites: the plugins,
Markdown extensions, icon shortcodes and template overrides they use.
"""

from __future__ import annotations

import importlib.util
import logging
import textwrap
from pathlib import Path

import pytest
from mkdocs.commands import build
from mkdocs.config import load_config

HAS_MATERIAL = importlib.util.find_spec('material') is not None
# MkDocs NG 1.11.4 reads Material's emoji functions, extensions and `material/…` plugins.
HAS_NG_MATERIAL = importlib.util.find_spec('mkdocs.utils.material') is not None
needs_ng = pytest.mark.skipif(not HAS_NG_MATERIAL, reason='needs MkDocs NG 1.11.4')

PAGE = """
---
tags: [Guide, Setup]
---

# Welcome

!!! note
    An admonition.

=== "Linux"

    ```sh
    pip install thing
    ```

=== "Windows"

    ```sh
    py -m pip install thing
    ```

<div class="grid cards" markdown>

- :material-clock-fast:{ .lg .middle } __Fast__ to set up
- :fontawesome-brands-github: __Open__ source

</div>

Icons :octicons-heart-16: :simple-python: :material-unicorn-variant: and emoji :smile:.
"""

POST = """
---
date: 2026-11-01
authors: [someone]
categories: [News]
---

# Hello

First paragraph.

<!-- more -->

Rest.
"""

PLUGINS = """
plugins:
  - search:
      lang: en
  - tags:
      tags_file: tags.md
  - blog:
      enabled: !ENV CI
      blog_dir: news
      post_date_format: short
  - social:
      cards_layout_options:
        background_color: "#000"
  - privacy
  - offline
  - optimize
  - typeset
  - meta
  - info
  - projects
  - group:
      enabled: !ENV [CI, false]
      plugins: [optimize]
  - sumi
"""

EMOJI = """
  - pymdownx.emoji:
      emoji_index: !!python/name:material.extensions.emoji.twemoji
      emoji_generator: !!python/name:material.extensions.emoji.to_svg
"""

EXTENSIONS = """
markdown_extensions:
  - admonition
  - attr_list
  - md_in_html
  - pymdownx.details
  - pymdownx.superfences:
      custom_fences:
        - name: mermaid
          class: mermaid
          format: !!python/name:pymdownx.superfences.fence_code_format
  - pymdownx.tabbed:
      alternate_style: true
"""

THEME = """
site_name: From Material
site_url: https://example.com/
theme:
  name: sumi
  language: en
  custom_dir: overrides
  icon:
    repo: fontawesome/brands/github
  palette:
    - media: "(prefers-color-scheme: light)"
      scheme: default
      primary: teal
    - media: "(prefers-color-scheme: dark)"
      scheme: slate
      primary: teal
  features: [navigation.instant, navigation.tabs, content.code.annotate]
"""

OVERRIDES = {
    'main.html': """
        {% extends "base.html" %}
        {% block announce %}New release {% include ".icons/material/rocket-launch.svg" %}{% endblock %}
        {% block content %}{{ super() }}{% include "partials/source-file.html" %}{% endblock %}
    """,
    'home.html': """
        {% extends "main.html" %}
        {% block tabs %}<section class="mdx-hero">Hero</section>{% endblock %}
    """,
    'partials/comments.html': """
        {% if page.meta.comments %}
          <h2 id="__comments">{{ lang.t("meta.comments") }}</h2>
          <script>var palette = __md_get("__palette")</script>
        {% endif %}
    """,
    'partials/footer.html': """
        {% import "partials/language.html" as lang with context %}
        <footer class="md-footer">{% include "partials/copyright.html" %}{{ lang.t("footer") }}</footer>
    """,
}


def _build(tmp_path: Path, config: str, files: dict[str, str] | None = None, strict: bool = True) -> Path:
    docs = {
        'index.md': PAGE,
        'tags.md': '# Tags\n\n<!-- material/tags -->\n',
        'page.md': '---\ncomments: true\ntags: [Guide]\n---\n\n# A page\n\nText.\n',
        'home.md': '---\ntemplate: home.html\n---\n\n# Home\n',
        'news/index.md': '# News\n',
        'news/.authors.yml': 'authors:\n  someone:\n    name: Some One\n    description: Writer\n'
                             '    avatar: https://example.com/a.png\n',
        'news/posts/hello.md': POST,
        **(files or {}),
    }
    for name, content in docs.items():
        path = tmp_path / 'docs' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(content).lstrip('\n'), encoding='utf-8')
    for name, content in OVERRIDES.items():
        path = tmp_path / 'overrides' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(content).lstrip('\n'), encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text(config, encoding='utf-8')
    cfg = load_config(str(tmp_path / 'mkdocs.yml'), strict=strict)
    build.build(cfg)
    return tmp_path / 'site'


def _messages(caplog) -> str:
    return '\n'.join(r.getMessage() for r in caplog.records if r.levelno >= logging.INFO)


def test_material_site_builds(tmp_path, caplog, monkeypatch):
    monkeypatch.delenv('CI', raising=False)
    # Each plugin's note is logged once a run; another test may have logged it already.
    from mkdocs_sumi import material_plugins

    monkeypatch.setattr(material_plugins, '_noted', set())
    caplog.set_level(logging.INFO)
    site = _build(tmp_path, THEME + PLUGINS + EXTENSIONS)
    log = _messages(caplog)
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING], log

    # One line for each Material plugin that is read or skipped.
    for name in ('tags', 'blog', 'social', 'privacy', 'offline', 'optimize', 'typeset', 'meta', 'info', 'projects'):
        assert f"Material's '{name}' plugin" in log
    assert "Material's 'group' plugin" not in log  # disabled with `enabled: !ENV [CI, false]`
    assert "Sumi has no icon for :material-unicorn-variant:, so it is left out." in log
    assert "'partials/footer.html' in custom_dir is written for Material, so Sumi uses its own." in log
    assert "Material's 'partials/source-file.html' has no Sumi equivalent and is left out." in log
    assert "'home.html' in custom_dir fills Material blocks Sumi doesn't have (tabs)" in log

    index = (site / 'index.html').read_text(encoding='utf-8')
    # Material icon shortcodes become Sumi icons; unknown ones and `{ .lg .middle }` go.
    assert ':material-' not in index and ':octicons-' not in index and ':simple-' not in index
    assert '{ .lg .middle }' not in index
    assert index.count('sumi-icon-inline') >= 4
    # The announce block, with a Material `.icons/` include drawn as a Sumi icon.
    assert 'New release <svg class="sumi-icon"' in index
    # Material's footer partial is set aside for Sumi's.
    assert 'md-footer' not in index

    # `<!-- material/tags -->` lists the tagged pages.
    tags = (site / 'tags' / 'index.html').read_text(encoding='utf-8')
    assert '<h2 id="guide">Guide' in tags
    assert '<a href="../page/">A page</a>' in tags and '<a href="../">Welcome</a>' in tags

    # Material's giscus partial renders with `lang.t()`.
    page = (site / 'page' / 'index.html').read_text(encoding='utf-8')
    assert '<h2 id="__comments">Comments</h2>' in page

    # The blog moved to `blog_dir`, as with Material.
    assert (site / 'news' / 'index.html').is_file()
    assert 'Hello' in (site / 'news' / 'index.html').read_text(encoding='utf-8')


def test_material_blog_disabled(tmp_path, monkeypatch):
    monkeypatch.delenv('CI', raising=False)
    config = THEME + PLUGINS.replace('enabled: !ENV CI', 'enabled: false') + EXTENSIONS
    site = _build(tmp_path, config)
    assert not (site / 'news' / '2026').exists()


def test_tags_marker_text(tmp_path):
    site = _build(tmp_path, THEME + PLUGINS + EXTENSIONS, {'tags.md': '# Tags\n\n[TAGS]\n'})
    tags = (site / 'tags' / 'index.html').read_text(encoding='utf-8')
    assert '[TAGS]' not in tags and '<h2 id="setup">Setup' in tags


def test_sumi_overrides_are_kept(tmp_path):
    # A footer written for Sumi stays.
    site = _build(tmp_path, THEME + PLUGINS + EXTENSIONS)
    (tmp_path / 'overrides' / 'partials' / 'footer.html').write_text('<footer class="mine">Mine</footer>')
    build.build(load_config(str(tmp_path / 'mkdocs.yml')))
    assert '<footer class="mine">Mine</footer>' in (site / 'index.html').read_text(encoding='utf-8')


@needs_ng
@pytest.mark.skipif(HAS_MATERIAL, reason='Material is installed')
def test_material_emoji_without_material(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    site = _build(tmp_path, THEME + PLUGINS + EXTENSIONS + EMOJI + '  - material.extensions.preview\n')
    log = _messages(caplog)
    assert "'material.extensions.emoji' is read as 'pymdownx.emoji'" in log
    assert "skipping Markdown extension 'material.extensions.preview'" in log
    index = (site / 'index.html').read_text(encoding='utf-8')
    assert 'emoji 😄' in index  # a Unicode character, not an image from a CDN
    assert ':material-clock-fast:' not in index


@needs_ng
def test_material_namespaced_plugins(tmp_path, caplog, monkeypatch):
    monkeypatch.delenv('CI', raising=False)
    caplog.set_level(logging.INFO)
    config = THEME + PLUGINS.replace('  - tags:', '  - material/tags:').replace('  - blog:', '  - material/blog:') \
        .replace('  - search:', '  - material/search:') + EXTENSIONS
    site = _build(tmp_path, config)
    log = _messages(caplog)
    assert "Plugin 'material/blog' is read as 'sumi/blog'" in log
    assert (site / 'news' / 'index.html').is_file()
    assert (site / 'search' / 'search_index.json').is_file()
