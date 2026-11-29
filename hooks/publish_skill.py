"""Publish skill/SKILL.md unchanged at the site root as skill.md.

A `.md` file in docs/ would be built as a page, and its Markdown copy drops the
front matter that coding agents read, so the skill is copied as it is instead.
"""

from __future__ import annotations

import os
import shutil

SOURCE = os.path.join(os.path.dirname(__file__), '..', 'skill', 'SKILL.md')


def on_post_build(config, **kwargs):
    try:
        from mkdocs import languages
    except ImportError:  # MkDocs NG before 1.11
        languages = None
    lang = languages.current(config) if languages else None
    if lang is None or lang.default:
        shutil.copyfile(SOURCE, os.path.join(config.site_dir, 'skill.md'))
