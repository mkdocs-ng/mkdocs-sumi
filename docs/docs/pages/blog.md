---
description: A blog with authors, tags, reading time and an Atom feed — from a folder of Markdown files.
---

# Blog

Every Markdown file under `docs/blog/` is a post. Sumi generates the blog index, keeps posts out of the sidebar, and writes an Atom feed. You don't need another plugin.

```filetree
docs/
└── blog/
    ├── .authors.yml          # optional: author names and avatars
    ├── index.md              # optional: the blog's title and intro
    └── posts/
        ├── 2026-11-01-introducing-sumi.md
        └── 2026-11-15-search.md
```

See it on [this site's blog](../../blog/index.md).

## Writing a post

```markdown title="docs/blog/posts/2026-11-01-introducing-sumi.md"
---
date: 2026-11-01
authors: [xianpeng]
tags: [release, design]
description: Sumi 0.1 is out.
---

# Introducing Sumi

The first paragraph is the excerpt shown on the index.

<!-- more -->

The rest of the post.
```

| Key | Type | Description |
| --- | --- | --- |
| `date` | date | Publication date. Defaults to the date of the last Git commit, or the file's modification time. |
| `updated` | date | Shown as "Updated" on the post. |
| `authors` | list | Author ids from `.authors.yml`, or plain names. |
| `tags` | list | Shown on the post and as filters on the index. `categories` is accepted too. |
| `description` | string | The excerpt on the index and the summary in the feed. Without it, the text before `<!-- more -->` is used. |
| `image` | string | A cover image, as a path from `docs/`. Shown at the top of the post, on its card in the card view, and as the preview when the post is shared. Set `hide_cover: true` to keep it off the post itself. |
| `draft` | boolean | Build the page but leave it out of the index and the feed. |
| `share` | list or boolean | The [share links](#share-links) of this post: a list of its own, or `false` for none. |
{.fields}

## Authors

```yaml title="docs/blog/.authors.yml"
authors:
  xianpeng:
    name: Xianpeng Shen
    description: Maintainer
    avatar: https://github.com/shenxianpeng.png
    url: https://github.com/shenxianpeng
```

The format is the same as the Material blog plugin's, so an existing file can be reused.

## The index page

Without `docs/blog/index.md`, Sumi creates one titled "Blog". To add an introduction, create the file; any Markdown in it is shown above the list of posts. When posts have tags, a row of tags above the list leads to each tag's page.

## Pages, tags, authors and archive

Sumi builds the pages a reader expects beside the index, each with its own address, so search engines and links can reach them:

| Page | Address | Shows |
| --- | --- | --- |
| More of the index | `blog/page/2/`, `blog/page/3/` … | When you turn on `pagination`: that many posts a page, with links to newer and older posts. |
| A tag | `blog/tags/release/` | Every post with that tag. |
| All tags | `blog/tags/` | Every tag, with its number of posts. |
| An author | `blog/author/xianpeng/` | The author's name, avatar and description from `.authors.yml`, then their posts. |
| The archive | `blog/archive/` | Every post by year, one line each. |
| A year | `blog/archive/2026/` | That year's posts. |
{.compact}

The index shows every post on one page until you set `pagination`. Posts link their tags and their authors to these pages, and the index links to the archive beside the feed. None of them is added to the sidebar. Draft posts are on none of them. A tag's address is its name in lower case, words joined by dashes; Chinese and other scripts are kept.

To change them:

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      blog:
        pagination: 12       # posts a page; 0 (the default) keeps every post on the index
        tag_pages: true      # false: tags filter the index in place instead
        tags_path: tags      # blog/tags/<tag>/
        author_pages: true
        archive: true
```

A site that comes from Material's blog plugin keeps its addresses: `pagination_per_page` sets the page size (10 by default there), tags are at `blog/category/<tag>/`, and `pagination: false`, `categories: false` or `archive: false` turn the pages off. An old `blog/#tag=release` link opens the tag's page.

## List and card views

The index shows posts as a list, or as a grid of cards with cover images. Readers can switch with the buttons next to the tag filters; their choice is remembered. Pick the default with `blog.layout`:

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      blog:
        layout: cards    # or list (the default)
```

A post without an `image` gets a cover drawn from the accent colour and its first tag.

## Copy to WeChat and other editors

**Copy with formatting** in the page menu copies the article with its layout written into each element, so a paste into an editor that ignores style sheets keeps it: WeChat Official Accounts, Zhihu, Feishu, Notion, Word or a mail client. Write the post once in Markdown, publish it here, and paste it there.

The copy keeps headings, lists, links, tables, quotes, callouts, images and code blocks with their colours. It always uses the light palette, also when you read the page in dark mode, and leaves out the page title, the copy buttons and the heading anchors. Diagrams and charts are redrawn as images; formulas are copied as TeX.

> [!NOTE]
> Images are copied by address, and the editor downloads them, so they must be reachable on the web: publish the post before you paste it. WeChat keeps links only to other WeChat articles; the text of any other link stays, without the link.

To remove the menu item:

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      copy_formatted: false
```

## Share links

List the places a reader can share a post to, and Sumi puts them under every post as a row of round icon buttons, in your order:

```yaml title="mkdocs.yml"
theme:
  name: sumi
  share: [x, bluesky, mastodon, linkedin, hackernews, reddit, wechat, copy]
```

| Name | Opens |
| --- | --- |
| `x` | A new post on X with the title and the link. |
| `bluesky` | A new Bluesky post. |
| `mastodon` | Mastodon's own share page, which asks the reader for their server and remembers it. |
| `threads` | A new Threads post. |
| `linkedin` | LinkedIn's share box. |
| `facebook` | Facebook's share box. |
| `reddit` | Reddit's submit form, with the link and the title. |
| `hackernews` | Hacker News' submit form. |
| `telegram` | Telegram's share dialog. |
| `whatsapp` | A WhatsApp message. |
| `weibo` | Weibo's share page. |
| `email` | A new mail with the title as subject. |
| `wechat` | A QR code of the page, for a reader to scan with WeChat and share it there. |
| `qr` | The same QR code with a plain QR icon, to open the page on a phone. |
| `copy` | Copies the page's address, for Slack, Discord or anywhere else. |
| `native` | The phone's or browser's own share sheet. Shown only where the browser has one. |
{.fields}

They are plain links to each site's share page: nothing from those sites loads until a reader clicks. Each button shows its name on hover and to screen readers. The QR code is drawn when the site is built, opens above its button without JavaScript, and stays dark on white in dark mode so phones can read it. The links and the QR code need the page's full address, so set `site_url`.

Set `share: false` in a post's front matter to leave them off that post, or a list of its own to change them. Other pages get them with `share: true`, or with a list.

## Feed

An Atom feed is written to `blog/feed.xml` and linked from every page's `<head>`, so feed readers find it from any URL. It needs `site_url` to produce absolute links.

## Options

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      blog:
        dir: blog        # folder under docs/ that contains posts
        feed: true
        feed_items: 20
        layout: list     # or cards
        pagination: 0    # posts a page of the index, such as 12; 0 for one page
        tag_pages: true
        tags_path: tags
        author_pages: true
        archive: true
```
