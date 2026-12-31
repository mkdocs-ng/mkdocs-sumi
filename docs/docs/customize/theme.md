---
description: Every theme option — colours, logo, header, announcement bar, page chrome and footer.
---

# Theme options

Theme options are set under `theme:` in `mkdocs.yml`. All of them are optional.

```yaml title="mkdocs.yml"
theme:
  name: sumi
  palette: auto
  accent: indigo
  logo: assets/logo.svg
  announcement: 'Sumi 0.1 is out: [read the post](blog/)'
```

## Options

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `palette` | string | `auto` | `light`, `dark` or `auto` (follow the operating system). Readers can switch at any time; their choice is remembered. |
| `accent` | string | `vermilion` | The colour of links, highlights and the active tab: `vermilion`, `indigo`, `moss`, `plum`, `ochre`, `teal`, `ink`, or any CSS colour. |
| `style` | string | `sumi` | A style preset: `sumi`, `paper` (serif, for blogs, essays and books) or `github` (the README look). See [Style presets](styles.md). |
| `locale` | string | `en` | The interface language, such as `en`, `zh`, `zh_TW`, `ja` or `de`; Material's `language` works too. See [Languages](i18n.md). |
| `logo` | string | | An image in `docs/` for the header. The Sumi mark is used if unset. |
| `logo_dark` | string | | A second header image for the dark palette. `logo` is used in both if unset. |
| `favicon` | string | | An image in `docs/` for the browser tab. |
| `social_image` | string | | The preview image shown when a page is shared on X, Slack, Mastodon and the like: an image in `docs/` (about 1200×630, needs `site_url`) or a full URL. A page can use its own with `image:` in its front matter. |
| `brand` | string | `site_name` | HTML for the header brand, e.g. `"MkDocs<b>ng</b>"`. |
| `announcement` | string or mapping | | A bar above the header, in Markdown or HTML. A new message reappears for readers who closed an older one. See [Announcement](#announcement). |
| `header_links` | list | | Links in the header beside the brand, such as Docs, Pricing and Blog. See [Header links and button](#header-links-and-button). |
| `header_button` | mapping | | A button at the end of the header, such as "Get started": `text` and `link`. See [Header links and button](#header-links-and-button). |
| `navigation_tabs` | boolean or `always` | `true` | Show top-level sections as tabs in the header. When `false`, the whole navigation is in the sidebar. `always` shows the top-level pages and links as tabs even when the navigation has no sections, for a site of a few pages. |
| `toc_depth` | integer | `3` | The deepest heading level in the page table of contents. |
| `hide` | list | `[]` | Parts to hide on every page: `toc`, `sidebar`, `breadcrumbs`, `actions`, `pager`, `footer`, `feedback`, `comments`, `share`. |
| `version_provider` | string | | `mike` to show a version menu. See [Navigation](navigation.md#versions). |
| `versions` | list | | Versions kept in folders of the site, the latest first: `title` and `path`. See [Navigation](navigation.md#versions-in-folders). |
| `version_banner` | boolean | `true` | Tell the reader of an old version that a newer one exists. See [Navigation](navigation.md#old-version-notice). |
| `bilingual_view` | boolean | `true` | On a multi-language site, offer a side-by-side view of a page and its translation. See [Languages](i18n.md#bilingual-view). |
| `language_suggest` | boolean or `home` | `true` | On a multi-language site, offer a reader the page in the language their browser prefers. `home` offers it on the home page only. See [Languages](i18n.md#language-suggestion). |
| `noindex` | boolean | `false` | Ask search engines to leave every page out, for a preview or an internal site. See [Search engines](#search-engines). |
| `comments` | mapping | | Giscus comments under docs pages and blog posts. See [Comments](../run/comments.md). |
| `share` | list | `[]` | Share buttons under blog posts: `x`, `bluesky`, `mastodon`, `linkedin`, `hackernews`, `reddit`, `wechat` (a QR code), `copy` and more. See [Blog](../pages/blog.md#share-links). |
| `feedback` | boolean or mapping | | A "Was this page helpful?" widget. Material's `extra.analytics.feedback` works too. See [Analytics and feedback](../run/analytics.md). |
| `repo_icon` | string | | Override the repository icon, e.g. `brand-gitlab`. Detected from `repo_url` by default. |
| `repo_stars` | boolean | `false` | Show the star count of a GitHub `repo_url` beside its icon. It is read from the GitHub API when the site is built (with `GITHUB_TOKEN` when set); if GitHub can't be reached, the plain icon is shown. |
| `keyboard` | boolean | `true` | Enable single-key shortcuts. <kbd>⌘</kbd> <kbd>K</kbd> always works. |
| `prefetch` | boolean | `true` | Fetch a page as soon as the reader points at or touches its link, so it opens at once. Uses the browser's speculation rules where it has them, and a plain prefetch elsewhere; skipped when the reader has asked to save data. Add `data-no-prefetch` to a link to leave it out. |
| `view_transitions` | boolean | `true` | Cross-fade from one page to the next while the header and sidebar stay still, in browsers with cross-document view transitions. Off for readers who ask for reduced motion. |
| `credit` | boolean | `true` | Show "Built with MkDocs NG and Sumi" in the footer. |
| `footer_links` | list | | Columns of links above the footer, as on a product site. See [Footer and social links](#footer-and-social-links). |
{.fields}

## Accent colours

| Name | Light | Dark |
| --- | --- | --- |
| `vermilion` | `#c4432b` | `#ef7258` |
| `indigo` | `#2f5d93` | `#86b4ea` |
| `moss` | `#4b6b2f` | `#9ccc6e` |
| `plum` | `#7a3b74` | `#dc93d4` |
| `ochre` | `#9a6512` | `#e7b45a` |
| `teal` | `#1f6f6a` | `#6fd0c6` |
| `ink` | `#2a2926` | `#e8e4dc` |
{.compact}

A named accent has a tuned variant for dark mode. A custom CSS colour is used in both modes, unless you give one for each:

```yaml title="mkdocs.yml"
theme:
  name: sumi
  accent: {light: "#283593", dark: "#7986cb"}
```

A site that comes from Material and keeps its `palette` list gets the accent of its `primary` colour.

## Per-page options

Front matter on a page can change its layout:

| Key | Description |
| --- | --- |
| `hide` | Like the theme option, for one page: `hide: [toc, pager]`. `navigation` is accepted as an alias for `sidebar`. |
| `layout` | `wide` removes both sidebars: the content takes the whole 1200px shell, lined up with the header, for a big table or a grid of cards. |
| `comments` | `false` turns comments off on the page; `true` turns them on when `comments.opt_in` is set. |
| `share` | A list of share links for the page, `true` for the site's `share` list on a page that is not a post, or `false` for none. |
| `template` | `landing.html`, `blog.html` or `releases.html`. See [Pages](../pages/landing.md). |
| `description` | Used for the `<meta name="description">`, link previews, cards and the blog index. |
| `noindex` | `true` asks search engines to leave the page out; `false` keeps it in when the theme option is on. |
| `language_suggest` | `false` turns off the [language suggestion](i18n.md#language-suggestion) on the page; `true` turns it on when the site offers it on the home page only. |
| `announcement` | The page's own [announcement](#announcement), in place of the site's, or `false` for none. |
| `version_banner` | `false` leaves out the [old-version notice](navigation.md#old-version-notice) on the page. |
| `subtitle` | A line under the page title, such as "First answer free · in writing". Inline Markdown works. |
| `style` | The [style preset](styles.md) of this page, such as `paper` for an essay on a docs site. |
| `status` | A label beside the page in the sidebar and above its title: `new`, `updated`, `beta`, `experimental`, `deprecated` or a name of your own. See [Page status](navigation.md#page-status). |
{.fields}

## Announcement

`announcement` puts one line above the header: a release, an event, a maintenance window. Write it in Markdown or HTML. A link is relative to the site root, like a `nav` entry.

```yaml title="mkdocs.yml"
theme:
  announcement: '**Sumi 1.0** is out: [read the notes](releases/)'
```

A reader can close the bar, and it stays closed on every page until the message changes. For more control, give a mapping:

```yaml title="mkdocs.yml"
theme:
  announcement:
    text: 'Maintenance on **Saturday**, 02:00 UTC. [Status](https://status.example.com)'
    tone: warning
    icon: triangle-alert
    dismissible: false
```

| Key | Description |
| --- | --- |
| `text` | The message, in Markdown or HTML. |
| `tone` | `accent` tints the bar with the accent colour and `warning` with amber. Without it, the bar is the ink bar shown on this site. |
| `icon` | An [icon](../write/keys-icons.md#icons) before the text, such as `megaphone`. |
| `id` | A name for this message. A reader who closed the bar sees it again when the `id` changes; without one, when the text changes. Use it to fix a typo without bringing the bar back. |
| `dismissible` | `false` removes the close button, for a notice every reader must see. |
{.fields}

A page can show its own with `announcement:` in its front matter, a string or the same mapping, or none with `announcement: false`. On a [multi-language site](i18n.md#multilingual-sites), set `theme.announcement` under each language.

The announcement, the [old-version notice](navigation.md#old-version-notice) and the [language suggestion](i18n.md#language-suggestion) share one stack above the header, in that order, and scroll away with the page while the header stays. The page decides which of them to show before it is first painted, so a closed bar never flashes.

## Search engines

Every page tells search engines and AI crawlers what it is, without any setup beyond `site_url`:

- A `<script type="application/ld+json">` block: the site, the page (`TechArticle`, or `BlogPosting` with its date and authors) and its breadcrumb trail.
- `<link rel="canonical">`, Open Graph and Twitter tags, `hreflang` on a multi-language site, `sitemap.xml` and [`robots.txt`](plugin.md).
- On an old version under [`versions`](navigation.md#versions-in-folders), the canonical address is the same page of the latest version, and the old pages are left out of `sitemap.xml`, so search results lead to the current docs.

To keep a page out of search results, set `noindex: true` in its front matter. Sumi adds `<meta name="robots" content="noindex, follow">` and leaves it out of `sitemap.xml`; its links are still followed. `theme.noindex: true` does this for the whole site, and a page can opt back in with `noindex: false`.

## Header links and button

A product site often wants a few links in the header, beside the brand, and a button at the end. Each link is `text` and `link`. The link is a path from the site root such as `guide/`, a Markdown file such as `index.md#pricing` (also from the docs root), or a full URL:

```yaml title="mkdocs.yml"
repo_url: https://github.com/me/project
theme:
  name: sumi
  navigation_tabs: false
  header_links:
    - {text: Docs, link: guide/, match: [reference/, api/]}
    - {text: Pricing, link: "index.md#pricing"}
    - {text: Blog, link: blog/}
  header_button: {text: Get started, link: guide/start.md}
  repo_stars: true
```

The link for the page being read is highlighted: the one whose path the page's URL starts with, or one of its `match` prefixes. The longest wins, a link to the homepage counts only on the homepage, and a link to an anchor on another page, such as Pricing, never does.

The button takes the text colour as its fill: dark on the light palette, light on the dark one. To give it another colour, style `.sumi-header-button` in [custom CSS](#custom-css).

When the window narrows, the search box shrinks to its icon first. On phones the links, the star count and the button leave the header, and the menu lists the links and the button above the navigation.

## Footer and social links

```yaml title="mkdocs.yml"
copyright: © 2026 The MkDocs NG project
extra:
  social:
    - icon: brand-github
      link: https://github.com/mkdocs-ng
      name: GitHub
    - icon: fontawesome/brands/x-twitter   # Material names work too
      link: https://x.com/mkdocs
```

A product site often wants columns of links in the footer. Each column has a `title` and `links`; a link is `text` and `link`, and a plain string is shown as text:

```yaml title="mkdocs.yml"
theme:
  name: sumi
  footer_links:
    - title: Product
      links:
        - {text: Pricing, link: pricing/}
        - {text: Source, link: "https://github.com/me/project"}
    - title: Contact
      links:
        - {text: hello@example.com, link: "mailto:hello@example.com"}
        - Based in the EU
```

## Custom CSS

Every colour, font and size is a CSS variable. Add a stylesheet with `extra_css`:

```css title="docs/assets/extra.css"
:root {
  --sumi-font: "IBM Plex Sans", system-ui, sans-serif;
  --sumi-content-w: 820px;
}
[data-theme="dark"] {
  --sumi-bg: #0f1115;
}
```

```yaml title="mkdocs.yml"
extra_css:
  - assets/extra.css
```
