---
description: How tabs, the sidebar, section index pages, breadcrumbs, versions and languages are built.
---

# Navigation

Sumi builds its navigation from MkDocs' `nav`, or from your folders when there is no `nav`.

```yaml title="mkdocs.yml"
nav:
  - Home: index.md
  - Guide:
      - guide/index.md          # section landing page
      - Install: guide/install.md
      - Configure: guide/configure.md
  - Reference:
      - reference/index.md
      - CLI: reference/cli.md
  - Blog: blog/index.md
```

## Tabs and sidebar

- Each **top-level section** is a tab in the header. The sidebar shows the pages of the active tab only.
- **Top-level pages**, such as *Home* and *Blog* above, are tabs as well.
- A section whose first entry is an `index.md` without a title uses that page as its landing: the tab, the sidebar heading and the section name all link to it.
- Nested sections are collapsible. The section containing the current page is open.

On small screens, the tabs and the sidebar move into a drawer opened from the menu button. Pages without a sidebar, such as a landing page or a `wide` or `blog` page, still list the navigation in the drawer.

With `navigation_tabs: false`, the whole navigation is shown in the sidebar.

## Table of contents

Headings up to `toc_depth` (level 3 by default) are listed on the right, with the current section highlighted as you scroll. On narrow screens the list is folded at the top of the page.

## Previous and next

Links to the previous and next page follow the navigation order. <kbd>[</kbd> and <kbd>]</kbd> move between pages; <kbd>j</kbd> and <kbd>k</kbd> move between headings.

## Versions

Sumi reads the `versions.json` file that [mike](https://github.com/jimporter/mike) writes, shows a version menu in the header and a notice on old versions.

```yaml title="mkdocs.yml"
theme:
  name: sumi
  version_provider: mike
```

```sh
mike deploy --push --update-aliases 0.2 latest
mike set-default --push latest
```

### Versions in folders

When old versions are ordinary pages of the same site, such as `v1.0/`, list them under `theme.versions`, the latest first. Sumi shows the menu and, on the older ones, the notice, without `versions.json` or JavaScript. `path` is the folder of the version in `docs/`; the latest one usually has none.

```yaml title="mkdocs.yml"
theme:
  name: sumi
  versions:
    - {title: "1.1", path: ""}
    - {title: "1.0", path: v1.0/}
```

Pages of the older versions name the same page of the latest version as their canonical address and are left out of `sitemap.xml`, so search engines send readers to the current docs. With mike, its own `canonical_version` setting does the same.

### Old-version notice

On every version but the latest, a line above the header says that a newer one exists and links to it. A version that is still supported, such as a long-term support release, should not carry it: add `banner: false` to its entry.

```yaml title="mkdocs.yml"
theme:
  name: sumi
  versions:
    - {title: "3.0", path: ""}
    - {title: "2.0 LTS", path: v2.0/, banner: false}
    - {title: "1.0", path: v1.0/}
```

`version_banner: false` in a page's front matter leaves the notice out on that page, and `theme.version_banner: false` on the whole site, with mike too. To change the words, fill the [`outdated` block](overrides.md#extending-blocks).

## Languages

On a site with several languages, the header shows a language menu, and the command palette gets a *Switch to …* command for each language. With MkDocs NG 1.11 or later, list the languages under `languages` and the menu links each page to the same page in the other languages; see [Languages](i18n.md#multilingual-sites).

With an older MkDocs, or to link to other sites, list them under `extra.alternate` yourself:

```yaml title="mkdocs.yml"
extra:
  alternate:
    - name: English
      link: /en/
      lang: en
    - name: 简体中文
      link: /zh/
      lang: zh
```

## Page status

Give a page a `status` in its front matter, and a small label marks it in the sidebar and above its title, so readers see at a glance what is new and what is on its way out.

```yaml
---
status: new
---
```

| Status | Label |
| --- | --- |
| `new` | New |
| `updated` | Updated |
| `beta` | Beta |
| `experimental` | Experimental |
| `deprecated` | Deprecated |

The labels follow the interface language. Any other name is shown as written, or with the title you give it under `extra.status`, the same key Material uses:

```yaml title="mkdocs.yml"
extra:
  status:
    new: Recently added      # shown when the reader points at the label
    preview: Preview         # a status of your own
```

On a section's `index.md`, the label sits beside the section heading in the sidebar. A Material site's `status:` front matter keeps working when it moves to Sumi.

## Edit links

With `repo_url` and `edit_uri`, each page shows **Edit this page** at the bottom and in the page menu.

```yaml title="mkdocs.yml"
repo_url: https://github.com/me/project
edit_uri: edit/main/docs/
```
