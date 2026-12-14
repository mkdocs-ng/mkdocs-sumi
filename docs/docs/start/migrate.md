---
description: Move an existing site from Material for MkDocs, whose critical fixes end on 2027-05-05, or from another theme to Sumi.
---

# Migrate from Material for MkDocs

Sumi reads the content and most of the configuration written for Material for MkDocs. Start with a two-line change, then check [what changes](#what-changes) for anything your site uses. Still deciding? See [Sumi and Material for MkDocs](compare.md) for how the two differ.

```diff title="mkdocs.yml"
 theme:
-  name: material
+  name: sumi
 plugins:
   - search
+  - sumi
```

In `requirements.txt`, replace `mkdocs-material` with `mkdocs-sumi`. It installs MkDocs NG and the `pymdownx` extensions Material sites use.

After the switch the site builds. What Sumi reads differently or leaves out is listed in the build log, one INFO line each, and the build still passes `--strict`. To finish the move, follow the log or [hand it to an AI agent](#finish-with-an-ai-agent).

## What keeps working

| You use | In Sumi |
| --- | --- |
| `admonition`, `!!! note` and `??? note` | Styled as callouts, same colours as `> [!NOTE]` |
| `pymdownx.details`, `pymdownx.tabbed` (alternate style) | Styled natively |
| `pymdownx.superfences`, `pymdownx.highlight` | Supported; Sumi then leaves highlighting to them |
| `pymdownx.arithmatex` | Rendered with the bundled KaTeX |
| `pymdownx.keys` | Kept; Sumi's own `++Ctrl+K++` steps aside |
| Grid cards (`<div class="grid cards" markdown>`) and `{ .md-button }` links | Drawn as Sumi cards and buttons |
| `theme.palette` | Light, dark or following the system, as set; the `primary` colour becomes Sumi's [accent](../customize/theme.md#accent-colours) |
| `theme.features` without `navigation.tabs` | The whole nav stays in the sidebar, as in Material |
| `extra.social`, `extra.alternate`, `extra.analytics` | Read as-is, including `fontawesome/brands/…` icon names |
| `mkdocstrings` API pages | Styled: signatures, symbol badges (`show_symbol_type_heading`), labels, nested members, backlinks and source panels. [Recommended options](../customize/plugin-authors.md#mkdocstrings) |
| Plugin CSS that uses Material's `--md-*` colours or `[data-md-color-scheme]` | Follows Sumi's palette and dark mode. Authors: [make your plugin work with Sumi](../customize/plugin-authors.md) |
| `print-site` plugin | Builds; Sumi also has its own [print edition](../pages/print.md) |
| `mike` versions (`extra.version.provider: mike`) | Read as-is; `theme.version_provider: mike` is the same |
| `announce` and `outdated` blocks in `overrides/main.html` | Shown in Sumi's announcement bar and old-version banner |
| Scripts that call `document$.subscribe(…)` | Run once the page has loaded |
| Blog: `blog/posts/`, `.authors.yml`, `date`, `authors`, `tags`, `<!-- more -->` | Read as-is |
| The `blog` plugin (`material/blog`) | Read by Sumi's [blog](../pages/blog.md), including `blog_dir`, `enabled`, `pagination_per_page`, `categories` and `archive`; index pages, category pages and the archive keep their addresses |
| The `tags` plugin and `tags` front matter | `<!-- material/tags -->` or `[TAGS]` on a page lists the tagged pages |
| The `social`, `privacy`, `offline`, `optimize`, `typeset`, `meta`, `info`, `projects` and `group` plugins | Skipped, with one line in the build log each |
| `pymdownx.emoji` with `material.extensions.emoji` | Unchanged while Material is installed. Without it, emoji are Unicode characters (MkDocs NG 1.11.4+) |
| `:material-…:`, `:octicons-…:`, `:fontawesome-…:` and `:simple-…:` icons | Drawn with the same icon from Sumi's set where it has one; the build log names those it leaves out |
| `material.extensions.preview` | Skipped when Material isn't installed (MkDocs NG 1.11.4+) |
| `lang.t()`, `.icons/…` and Material partials in `custom_dir` templates | Render: `lang.t()` gives Sumi's strings, `.icons/…` the matching Sumi icon, a Material-only partial nothing |
| `hide: [toc, navigation]` front matter | `hide: [toc, sidebar]` |
{.wide}

## What changes

- Other `theme.features` entries are ignored. Sumi's [theme options](../customize/theme.md) cover the same ground.
- Sumi doesn't draw social cards: `theme.social_image` sets one image for shared links. The `meta` plugin's `.meta.yml` defaults aren't applied: put those keys in each page's front matter.
- Code annotations (`# (1)!`) are not supported: an annotation shows as a code comment followed by its list.
- Icons Sumi has no match for are left out. Write them as `:lucide-name:` or `:brand-name:` ([keys and icons](../write/keys-icons.md)).
- A `custom_dir` partial written for Material that replaces one of Sumi's, such as `partials/footer.html`, is set aside for Sumi's own, since its markup has no styles here. Blocks Sumi doesn't have, such as `tabs` and `hero` in a custom home page, aren't shown: rebuild that page as a [landing page](../pages/landing.md). See [overriding templates](../customize/overrides.md) for Sumi's partials and blocks.
- Material Insiders features are not emulated.

## Finish with an AI agent

Sumi promises that the switched site builds; the rest of the move is mechanical, and a coding agent such as Claude Code does it well. Give the agent the [Sumi skill](https://sumi.mkdocs-ng.org/skill.md), which has a section on moving from Material, and ask:

```text
Move this site from Material for MkDocs to Sumi, following https://sumi.mkdocs-ng.org/skill.md.
```

The agent works from the build log: each line that names Material is one thing to rewrite.

> [!NOTE]
> If a page looks wrong after switching, [open an issue](https://github.com/mkdocs-ng/mkdocs-sumi/issues) with the Markdown that causes it.
