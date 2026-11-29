---
description: Reference tables for options, parameters and API fields.
---

# Fields

Configuration options and API parameters are usually written as a table, and tables become hard to read once descriptions grow. Add `{.fields}` and Sumi turns each row into a reference entry: the name and its type, default and *required* flag on one line, the description underneath.

```markdown
| Name | Type | Default | Required | Description |
| --- | --- | --- | --- | --- |
| `site_name` | string | | yes | The title of the site, used in the header and in every page title. |
| `site_url` | string | `null` | | The canonical address of the built site. Required for the sitemap, the feed and `llms.txt`. |
| `strict` | boolean | `false` | | Stop the build on any warning, such as a broken link. |
{.fields}
```

| Name | Type | Default | Required | Description |
| --- | --- | --- | --- | --- |
| `site_name` | string | | yes | The title of the site, used in the header and in every page title. |
| `site_url` | string | `null` | | The canonical address of the built site. Required for the sitemap, the feed and `llms.txt`. |
| `strict` | boolean | `false` | | Stop the build on any warning, such as a broken link. |
{.fields}

## Which columns are metadata

The first column is always the name. Columns headed **Type**, **Default** and **Required** (or **类型**, **默认值**, **必填**) become chips next to it. Every other column becomes part of the description.

To choose the metadata columns yourself, list their headings in `meta`:

```markdown
{.fields meta="type since"}
```

| Field | Type | Since | Description |
| --- | --- | --- | --- |
| `id` | integer | 1.0 | Unique identifier of the release. |
| `assets` | list | 1.2 | Files attached to the release, with their size and SHA-256 checksum. |
{.fields meta="type since"}

## Linking to a field

Every entry has its own anchor, taken from its name: `site_url` is [`#site_url`](#site_url), so a page, an issue or a chat message can point at one option. Hover an entry to see its <kbd>#</kbd> link; following it highlights the entry.

Search knows the entries too. Searching for `site_url` lists the option itself, and choosing it scrolls straight to its row instead of to the top of the page.

The anchor keeps underscores and dots (`theme.palette` stays `#theme.palette`). If a heading on the page already uses the same anchor, the heading keeps it and the entry gets `-2`. To choose the anchor yourself, add one to the name cell with `attr_list`:

```markdown
| `strict`{#strict-mode} | boolean | `false` | Stop on warnings. |
```

The Markdown copy of the page keeps the original table.

## Reference

| What | Details |
| --- | --- |
| Output | `<div class="sumi-fields">`, one `<div class="sumi-field" id="…">` per row, with chips for the metadata columns. |
| Search | One result per entry, linked to its anchor. |
| Without Sumi | The original table. |
| JavaScript | None. |
| Limits | The first column is always the name. Cells hold inline Markdown only. |
{.compact}
