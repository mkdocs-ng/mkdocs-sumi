---
description: 用一个装满 Markdown 文件的文件夹生成博客，带作者、标签、阅读时长和 Atom 订阅源。
---

# 博客

`docs/blog/` 下的每个 Markdown 文件都是一篇文章。Sumi 会生成博客首页，让文章不出现在侧边栏中，并输出一个 Atom 订阅源。不需要再装别的插件。

```filetree
docs/
└── blog/
    ├── .authors.yml          # 可选：作者姓名和头像
    ├── index.md              # 可选：博客标题和简介
    └── posts/
        ├── 2026-11-01-introducing-sumi.md
        └── 2026-11-15-search.md
```

可以看看[本站的博客](../../blog/index.md)。

## 写一篇文章 {#writing-a-post}

```markdown title="docs/blog/posts/2026-11-01-introducing-sumi.md"
---
date: 2026-11-01
authors: [xianpeng]
tags: [release, design]
description: Sumi 0.1 发布了。
---

# Sumi 来了

第一段是显示在博客首页上的摘要。

<!-- more -->

文章的其余部分。
```

| 键 | 类型 | 说明 |
| --- | --- | --- |
| `date` | date | 发布日期。默认为最后一次 Git 提交的日期，或者文件的修改时间。 |
| `updated` | date | 在文章中显示为“更新于”。 |
| `authors` | list | `.authors.yml` 中的作者 id，或者直接写姓名。 |
| `tags` | list | 显示在文章中，并作为博客首页的筛选条件。也可以写 `categories`。 |
| `description` | string | 博客首页上的摘要，也是订阅源中的概要。不写的话，使用 `<!-- more -->` 之前的文字。 |
| `image` | string | 封面图片，路径相对于 `docs/`。显示在文章顶部、卡片视图中的文章卡片上，也作为分享文章时的预览图。设置 `hide_cover: true` 可以不在文章本身显示封面。 |
| `draft` | boolean | 生成页面，但不放进博客首页和订阅源。 |
| `share` | list 或 boolean | 这篇文章的[分享链接](#share-links)：单独的列表，或 `false` 不显示。 |
{.fields}

## 作者 {#authors}

```yaml title="docs/blog/.authors.yml"
authors:
  xianpeng:
    name: Xianpeng Shen
    description: Maintainer
    avatar: https://github.com/shenxianpeng.png
    url: https://github.com/shenxianpeng
```

格式和 Material 博客插件的相同，现有的文件可以直接沿用。

## 博客首页 {#the-index-page}

没有 `docs/blog/index.md` 时，Sumi 会创建一个标题为“博客”的首页。要加一段介绍，就创建这个文件，其中的 Markdown 会显示在文章列表上方。文章带标签时会出现标签筛选，筛选可以用 `blog/#tag=release` 这样的地址直接链接。

## 列表视图与卡片视图 {#list-and-card-views}

博客首页可以把文章显示为列表，或者显示为带封面图的卡片网格。读者可以用标签筛选旁边的按钮切换，选择会被记住。用 `blog.layout` 设置默认视图：

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      blog:
        layout: cards    # 或 list（默认）
```

没有 `image` 的文章会得到一张用强调色和第一个标签画出的封面。

## 复制到公众号等编辑器 {#copy-to-wechat-and-other-editors}

页面菜单中的 **复制排版** 会把文章连同排版一起复制，样式写在每个元素上。即使粘贴到不认样式表的编辑器里，排版也会保留，比如微信公众号、知乎、飞书、Notion、Word 和邮件客户端。文章用 Markdown 写一次，发布到这里，再粘贴到那里。

复制的内容保留标题、列表、链接、表格、引用、提示框、图片和带配色的代码块。无论你是否在深色模式下阅读，复制出来的都是浅色配色；页面标题、复制按钮和标题锚点不会复制进去。图表会重新画成图片，公式以 TeX 源码复制。

> [!NOTE]
> 图片按地址复制，由编辑器自己去下载，所以图片必须能在网上访问：先发布文章，再复制粘贴。公众号只保留指向公众号文章的链接；其他链接的文字会保留，但不再是链接。

如果不需要这个菜单项：

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      copy_formatted: false
```

## 分享链接 {#share-links}

列出读者可以把文章分享到哪里，Sumi 就在每篇文章下面放一排圆形图标按钮，顺序和你写的一样：

```yaml title="mkdocs.yml"
theme:
  name: sumi
  share: [x, bluesky, mastodon, linkedin, hackernews, reddit, wechat, copy]
```

| 名称 | 打开 |
| --- | --- |
| `x` | X 上的新帖子，带标题和链接。 |
| `bluesky` | Bluesky 上的新帖子。 |
| `mastodon` | Mastodon 官方的分享页，它会问读者用的是哪个服务器，并记住。 |
| `threads` | Threads 上的新帖子。 |
| `linkedin` | LinkedIn 的分享框。 |
| `facebook` | Facebook 的分享框。 |
| `reddit` | Reddit 的投稿页，带链接和标题。 |
| `hackernews` | Hacker News 的投稿页。 |
| `telegram` | Telegram 的分享对话框。 |
| `whatsapp` | 一条 WhatsApp 消息。 |
| `weibo` | 微博的分享页。 |
| `email` | 一封新邮件，标题作主题。 |
| `wechat` | 本页的二维码，读者用微信扫一扫，就能在手机上阅读或转发。 |
| `qr` | 同样的二维码，用普通二维码图标，方便在手机上打开本页。 |
| `copy` | 复制本页地址，用于 Slack、Discord 或其他地方。 |
| `native` | 手机或浏览器自带的分享面板。只在浏览器支持时显示。 |
{.fields}

这些都是指向各网站分享页的普通链接：读者点击之前，不会加载这些网站的任何东西。每个按钮在鼠标悬停时和读屏软件里都会显示名称。二维码在构建时生成，不需要 JavaScript 就能在按钮上方弹出；深色模式下也保持白底黑码，手机能正常识别。链接和二维码都要用页面的完整地址，所以需要设置 `site_url`。

在文章的 front matter 里写 `share: false` 可以去掉这篇的分享链接，写一个列表可以换成别的。其他页面写 `share: true` 或一个列表也会显示。

## 订阅源 {#feed}

Atom 订阅源写到 `blog/feed.xml`，并在每个页面的 `<head>` 中声明，所以订阅阅读器从任何地址都能找到它。它需要 `site_url` 才能生成绝对链接。

## 选项 {#options}

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      blog:
        dir: blog        # docs/ 下存放文章的文件夹
        feed: true
        feed_items: 20
        layout: list     # 或 cards
```
