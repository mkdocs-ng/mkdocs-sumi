<p align="center">
  <a href="https://sumi.mkdocs-ng.org/">
    <img src="https://raw.githubusercontent.com/mkdocs-ng/mkdocs-sumi/main/docs/assets/sumi-mark.svg" width="72" alt="Sumi">
  </a>
</p>

<h1 align="center">Sumi</h1>

<p align="center">
  <strong>Markdown in. Beautiful docs out.</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/mkdocs-sumi/"><img src="https://img.shields.io/pypi/v/mkdocs-sumi.svg" alt="PyPI version"></a>
  <a href="https://pypi.org/project/mkdocs-sumi/"><img src="https://img.shields.io/pypi/pyversions/mkdocs-sumi.svg" alt="Python versions"></a>
  <a href="https://github.com/mkdocs-ng/mkdocs-sumi/actions/workflows/ci.yml"><img src="https://github.com/mkdocs-ng/mkdocs-sumi/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/mkdocs-ng/mkdocs-sumi/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/mkdocs-sumi.svg" alt="License"></a>
  <a href="https://catalog.mkdocs-ng.org/plugins/mkdocs-sumi/"><img src="https://catalog.mkdocs-ng.org/badge/mkdocs-sumi.svg" alt="MkDocs Catalog rank"></a>
</p>

<p align="center">
  <a href="https://sumi.mkdocs-ng.org/">Documentation</a> ·
  <a href="https://sumi.mkdocs-ng.org/zh/">中文文档</a> ·
  <a href="https://sumi.mkdocs-ng.org/docs/write/">Components</a> ·
  <a href="https://sumi.mkdocs-ng.org/docs/start/compare/">Sumi vs Material</a> ·
  <a href="https://sumi.mkdocs-ng.org/releases/">Releases</a>
</p>

Sumi is a documentation theme for [MkDocs NG](https://github.com/mkdocs-ng/mkdocs). It turns a folder of plain Markdown into a complete project site — docs, landing page, blog, release downloads and a print edition — without Node.js, a CDN or a hosted service.

Coming from Material for MkDocs, now in maintenance mode? Sumi reads the content and most of the configuration written for Material, and switching starts with a [two-line change](https://sumi.mkdocs-ng.org/docs/start/migrate/).

## Quick start

```sh
pip install mkdocs-sumi
```

```yaml
# mkdocs.yml
theme:
  name: sumi

plugins:
  - search
  - llms_txt   # optional: llms.txt and a Markdown copy of every page
  - sumi
```

```sh
mkdocs serve
```

### With a coding agent

Give Claude Code, Codex or any agent that runs shell commands the [Sumi site skill](https://sumi.mkdocs-ng.org/skill.md) and describe your site:

```text
Build a documentation site with MkDocs NG and the Sumi theme, following https://sumi.mkdocs-ng.org/skill.md
Site: [name, audience, sections, languages, where it is hosted]
```

To keep it for every session, save it as a skill:

```sh
mkdir -p ~/.claude/skills/sumi-site && curl -fsSL https://sumi.mkdocs-ng.org/skill.md -o ~/.claude/skills/sumi-site/SKILL.md
```

## Highlights

- **Components in native Markdown.** Callouts are `> [!NOTE]`, steps are a numbered list with `{.steps}`, tabs are fences with `{tab="…"}`. Your source still reads well on GitHub.
- **Local-first.** Fonts, 2 000 icons, search, Mermaid and KaTeX ship with the theme. Mermaid and KaTeX load only on pages that use them.
- **Search as a command palette.** <kbd>⌘</kbd> <kbd>K</kbd> searches every heading and every option of a reference table, including Chinese and Japanese, and runs commands.
- **Three looks, one line.** `style: paper` sets a serif page for blogs, essays and books; `style: github` the README look. The default stays Sumi.
- **15 interface languages.** Arabic and Hebrew lay out right to left. With MkDocs NG, one `mkdocs.yml` builds every language, with a language menu and a side-by-side bilingual view.
- **Written for agents too.** Every page has a Markdown twin announced in `<head>`, plus `llms.txt` and *Copy as Markdown*.
- **One design for the whole project site.** Data-driven landing pages, a blog with tags, an Atom feed and *Copy with formatting* for pasting posts into WeChat and other editors, a releases page with checksums, and a whole-site print edition.
- **Keeps your MkDocs content.** Admonitions, `pymdownx` tabs and details, `mike` versions and Material's `extra` keys keep working.

Coming from Material for MkDocs? [Sumi and Material compared](https://sumi.mkdocs-ng.org/docs/start/compare/) shows what Sumi adds and where Material is still ahead, and [Migrate from Material](https://sumi.mkdocs-ng.org/docs/start/migrate/) how to switch.

## Showcase

<table>
  <tr>
    <td width="33%"><a href="https://sumi.mkdocs-ng.org/"><img src="https://raw.githubusercontent.com/mkdocs-ng/mkdocs-sumi/main/docs/assets/showcase/sumi.jpg" alt="Sumi"></a><br><sub>Sumi</sub></td>
    <td width="33%"><a href="https://mkdocs-ng.org/"><img src="https://raw.githubusercontent.com/mkdocs-ng/mkdocs-sumi/main/docs/assets/showcase/mkdocs-ng.jpg" alt="MkDocs NG"></a><br><sub>MkDocs NG</sub></td>
    <td width="33%"><a href="https://catalog.mkdocs-ng.org/"><img src="https://raw.githubusercontent.com/mkdocs-ng/mkdocs-sumi/main/docs/assets/showcase/catalog.jpg" alt="MkDocs Catalog"></a><br><sub>MkDocs Catalog</sub></td>
  </tr>
  <tr>
    <td width="33%"><a href="https://mkdocs-ng.github.io/sumi-starter/"><img src="https://raw.githubusercontent.com/mkdocs-ng/mkdocs-sumi/main/docs/assets/showcase/sumi-starter.jpg" alt="Sumi starter"></a><br><sub>Sumi starter</sub></td>
    <td width="33%"><a href="https://shenxianpeng.dev/agentbox/"><img src="https://raw.githubusercontent.com/mkdocs-ng/mkdocs-sumi/main/docs/assets/showcase/agentbox.jpg" alt="AgentBox"></a><br><sub>AgentBox</sub></td>
    <td width="33%"><a href="https://lt.shenxianpeng.dev/"><img src="https://raw.githubusercontent.com/mkdocs-ng/mkdocs-sumi/main/docs/assets/showcase/lithuania-guide.jpg" alt="立陶宛生活指南"></a><br><sub>立陶宛生活指南</sub></td>
  </tr>
  <tr>
    <td width="33%"><a href="https://commit-check.com/"><img src="https://raw.githubusercontent.com/mkdocs-ng/mkdocs-sumi/main/docs/assets/showcase/commit-check.jpg" alt="Commit Check"></a><br><sub>Commit Check</sub></td>
  </tr>
</table>

More on the [showcase page](https://sumi.mkdocs-ng.org/showcase/). Built something with Sumi? [Tell us](https://github.com/mkdocs-ng/mkdocs-sumi/issues/new?title=Showcase:+).

## Development

```sh
pip install -e ".[test]"
pytest                       # unit and build tests
pip install playwright && playwright install chromium
pytest tests/test_browser.py # browser tests against the docs site
mkdocs serve                 # the docs site is the visual regression suite
```

## License

Sumi is part of the [MkDocs NG](https://github.com/mkdocs-ng) project.

Apache 2.0. See [NOTICE](https://github.com/mkdocs-ng/mkdocs-sumi/blob/main/NOTICE) for the licenses of bundled fonts, icons and libraries.
