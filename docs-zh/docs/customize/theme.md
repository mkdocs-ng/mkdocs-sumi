---
description: 所有主题选项：颜色、标志、页眉、公告栏、页面元素和页脚。
---

# 主题选项

主题选项写在 `mkdocs.yml` 的 `theme:` 下，全部都是可选的。

```yaml title="mkdocs.yml"
theme:
  name: sumi
  palette: auto
  accent: indigo
  logo: assets/logo.svg
  announcement: 'Sumi 0.1 发布了，[阅读文章](blog/)'
```

## 选项 {#options}

| 选项 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `palette` | string | `auto` | `light`、`dark` 或 `auto`（跟随操作系统）。读者可以随时切换，选择会被记住。 |
| `accent` | string | `vermilion` | 链接、高亮和当前标签的颜色：`vermilion`、`indigo`、`moss`、`plum`、`ochre`、`teal`、`ink`，或者任意 CSS 颜色。 |
| `style` | string | `sumi` | 风格预设：`sumi`、`paper`（衬线，适合博客、长文和书）或 `github`（README 的样子）。见[风格预设](styles.md)。 |
| `locale` | string | `en` | 界面语言，如 `en`、`zh`、`zh_TW`、`ja`、`de`；也认 Material 的 `language`。见[语言](i18n.md)。 |
| `logo` | string | | `docs/` 中用于页眉的图片。不设置时使用 Sumi 标志。 |
| `logo_dark` | string | | 深色配色下的页眉图片。不设置时两种配色都用 `logo`。 |
| `favicon` | string | | `docs/` 中用于浏览器标签页的图片。 |
| `social_image` | string | | 页面分享到 X、Slack、Mastodon 等平台时显示的预览图：`docs/` 中的一张图片（约 1200×630，需要 `site_url`），或者一个完整 URL。页面可以在 front matter 中用 `image:` 指定自己的预览图。 |
| `brand` | string | `site_name` | 页眉品牌名的 HTML，例如 `"MkDocs<b>ng</b>"`。 |
| `announcement` | string 或 mapping | | 页眉上方的公告栏，用 Markdown 或 HTML 写。读者关闭旧公告后，新的公告仍会显示。见[公告栏](#announcement)。 |
| `header_links` | list | | 页眉中品牌名旁边的链接，例如文档、价格、博客。见[页眉链接与按钮](#header-links-and-button)。 |
| `header_button` | mapping | | 页眉末尾的按钮，例如“开始使用”：`text` 和 `link`。见[页眉链接与按钮](#header-links-and-button)。 |
| `navigation_tabs` | boolean 或 `always` | `true` | 在页眉中把顶层章节显示为标签。设为 `false` 时，整个导航都放在侧边栏中。设为 `always` 时，即使导航没有章节，也把顶层页面和链接显示为标签，适合只有几个页面的站点。 |
| `toc_depth` | integer | `3` | 页面目录中最深的标题级别。 |
| `hide` | list | `[]` | 在每个页面上隐藏的部分：`toc`、`sidebar`、`breadcrumbs`、`actions`、`pager`、`footer`、`feedback`、`comments`、`share`。 |
| `version_provider` | string | | 设为 `mike` 显示版本菜单。见[导航](navigation.md#versions)。 |
| `versions` | list | | 放在站点文件夹里的各个版本，最新的在前：`title` 和 `path`。见[导航](navigation.md#versions-in-folders)。 |
| `version_banner` | boolean | `true` | 在旧版本上提示读者有更新的版本。见[导航](navigation.md#old-version-notice)。 |
| `bilingual_view` | boolean | `true` | 多语言站点上，提供页面与译文并排阅读的双语对照视图。见[语言](i18n.md#bilingual-view)。 |
| `language_suggest` | boolean 或 `home` | `true` | 多语言站点上，向读者推荐其浏览器首选语言的译文。`home` 只在首页推荐。见[语言](i18n.md#language-suggestion)。 |
| `noindex` | boolean | `false` | 让搜索引擎不收录所有页面，适合预览站或内部站点。见[搜索引擎](#search-engines)。 |
| `comments` | mapping | | 文档页和博客文章下方的 Giscus 评论。见[评论](../run/comments.md)。 |
| `share` | list | `[]` | 博客文章下方的分享按钮：`x`、`bluesky`、`mastodon`、`linkedin`、`hackernews`、`reddit`、`wechat`（二维码）、`copy` 等。见[博客](../pages/blog.md#share-links)。 |
| `feedback` | boolean 或 mapping | | “这页内容对你有帮助吗？”反馈组件。Material 的 `extra.analytics.feedback` 同样有效。见[访问统计与反馈](../run/analytics.md)。 |
| `repo_icon` | string | | 覆盖仓库图标，例如 `brand-gitlab`。默认根据 `repo_url` 识别。 |
| `repo_stars` | boolean | `false` | 在 GitHub `repo_url` 的图标旁显示 star 数。构建站点时从 GitHub API 读取（设置了 `GITHUB_TOKEN` 时会使用它）；连不上 GitHub 时只显示图标。 |
| `keyboard` | boolean | `true` | 启用单键快捷键。<kbd>⌘</kbd> <kbd>K</kbd> 始终可用。 |
| `prefetch` | boolean | `true` | 读者指向或按住链接时就开始取回页面，点下去立刻打开。浏览器支持 speculation rules 时用它，其他浏览器用普通的预取；读者开启省流量时不预取。给链接加 `data-no-prefetch` 可以排除它。 |
| `view_transitions` | boolean | `true` | 在支持跨文档视图过渡的浏览器里，页面之间淡入淡出，页头和侧栏保持不动。读者要求减少动画时关闭。 |
| `credit` | boolean | `true` | 在页脚显示“由 MkDocs NG 与 Sumi 构建”。 |
| `footer_links` | list | | 页脚上方的多栏链接，适合产品网站。见[页脚与社交链接](#footer-and-social-links)。 |
{.fields}

## 强调色 {#accent-colours}

| 名称 | 浅色 | 深色 |
| --- | --- | --- |
| `vermilion` | `#c4432b` | `#ef7258` |
| `indigo` | `#2f5d93` | `#86b4ea` |
| `moss` | `#4b6b2f` | `#9ccc6e` |
| `plum` | `#7a3b74` | `#dc93d4` |
| `ochre` | `#9a6512` | `#e7b45a` |
| `teal` | `#1f6f6a` | `#6fd0c6` |
| `ink` | `#2a2926` | `#e8e4dc` |
{.compact}

具名强调色在深色模式下有专门调过的版本。自定义的 CSS 颜色在两种模式下都一样，除非分别给出：

```yaml title="mkdocs.yml"
theme:
  name: sumi
  accent: {light: "#283593", dark: "#7986cb"}
```

从 Material 迁移过来、保留了 `palette` 列表的站点，会用它的 `primary` 颜色作为强调色。

## 单页选项 {#per-page-options}

页面的 front matter 可以改变它的布局：

| 键 | 说明 |
| --- | --- |
| `hide` | 和主题选项相同，但只作用于一个页面：`hide: [toc, pager]`。`navigation` 可以作为 `sidebar` 的别名。 |
| `layout` | `wide` 会去掉两侧边栏，内容占满 1200px 的页面宽度，和页眉对齐，适合大表格或卡片网格。 |
| `comments` | `false` 关闭本页的评论；设置了 `comments.opt_in` 时，`true` 为本页打开评论。 |
| `share` | 本页的分享链接列表；不是博客文章的页面写 `true` 用站点的 `share` 列表；`false` 不显示。 |
| `template` | `landing.html`、`blog.html` 或 `releases.html`。见[页面类型](../pages/landing.md)。 |
| `description` | 用于 `<meta name="description">`、链接预览、卡片和博客首页。 |
| `noindex` | `true` 让搜索引擎不收录本页；主题选项打开时，`false` 让本页仍被收录。 |
| `language_suggest` | `false` 关闭本页的[语言推荐](i18n.md#language-suggestion)；站点设为只在首页推荐时，`true` 让本页也推荐。 |
| `announcement` | 本页自己的[公告](#announcement)，代替站点的公告；`false` 表示不显示。 |
| `version_banner` | `false` 不在本页显示[旧版本提示](navigation.md#old-version-notice)。 |
| `subtitle` | 页面标题下方的一行副标题，例如“首次答复免费 · 书面答复”。支持行内 Markdown。 |
| `style` | 本页的[风格预设](styles.md)，比如在文档站里给一篇长文用 `paper`。 |
| `status` | 显示在侧栏页面名旁边和标题上方的标签：`new`、`updated`、`beta`、`experimental`、`deprecated`，或你自己起的名字。见[页面状态](navigation.md#page-status)。 |
{.fields}

## 公告栏 {#announcement}

`announcement` 在页眉上方放一行字：新版本、活动、维护窗口。用 Markdown 或 HTML 写。链接相对站点根目录，和 `nav` 条目一样。

```yaml title="mkdocs.yml"
theme:
  announcement: '**Sumi 1.0** 发布了，[查看更新说明](releases/)'
```

读者可以关掉公告栏，之后每个页面都不再显示，直到公告内容变了。需要更多控制时，写成映射：

```yaml title="mkdocs.yml"
theme:
  announcement:
    text: '**周六** 02:00 UTC 停机维护。[查看状态](https://status.example.com)'
    tone: warning
    icon: triangle-alert
    dismissible: false
```

| 键 | 说明 |
| --- | --- |
| `text` | 公告内容，Markdown 或 HTML。 |
| `tone` | `accent` 用强调色给公告栏上一层淡色，`warning` 用琥珀色。不写时是本站这样的墨色条。 |
| `icon` | 文字前的[图标](../write/keys-icons.md#icons)，比如 `megaphone`。 |
| `id` | 这条公告的名字。关掉公告的读者，在 `id` 变了之后会再次看到；没有 `id` 时，以文字是否变化为准。改个错别字又不想让公告重新出现，就用它。 |
| `dismissible` | `false` 去掉关闭按钮，用于每位读者都必须看到的通知。 |
{.fields}

页面可以在 front matter 里用 `announcement:` 显示自己的公告，写字符串或同样的映射；`announcement: false` 表示本页不显示。在[多语言站点](i18n.md#multilingual-sites)上，在每种语言下分别设置 `theme.announcement`。

公告、[旧版本提示](navigation.md#old-version-notice)和[语言推荐](i18n.md#language-suggestion)按这个顺序叠放在页眉上方，随页面滚走，页眉留在原处。显示哪几条在页面第一次绘制之前就定好了，所以关掉的公告不会闪一下。

## 搜索引擎 {#search-engines}

每个页面都会告诉搜索引擎和 AI 爬虫它是什么，除了 `site_url` 不需要任何设置：

- 一段 `<script type="application/ld+json">`：站点、页面本身（`TechArticle`；博客文章是 `BlogPosting`，带日期和作者）和面包屑路径。
- `<link rel="canonical">`、Open Graph 和 Twitter 标签、多语言站点的 `hreflang`、`sitemap.xml` 和 [`robots.txt`](plugin.md)。
- [`versions`](navigation.md#versions-in-folders) 里的旧版本页面，canonical 地址指向最新版本的同一页，旧页面也不进 `sitemap.xml`，搜索结果会把读者带到当前文档。

不想让某个页面出现在搜索结果里，在它的 front matter 写 `noindex: true`。Sumi 会加上 `<meta name="robots" content="noindex, follow">`，并把它从 `sitemap.xml` 里去掉；页面上的链接仍会被跟踪。`theme.noindex: true` 对整个站点生效，单个页面可以用 `noindex: false` 重新加入。

## 页眉链接与按钮 {#header-links-and-button}

产品网站常在页眉的品牌名旁边放几个链接，末尾再放一个按钮。每个链接写成 `text` 加 `link`。`link` 可以是从站点根开始的路径，例如 `guide/`；可以是 Markdown 文件，例如 `index.md#pricing`（同样从 docs 根目录算起）；也可以是完整 URL：

```yaml title="mkdocs.yml"
repo_url: https://github.com/me/project
theme:
  name: sumi
  navigation_tabs: false
  header_links:
    - {text: 文档, link: guide/, match: [reference/, api/]}
    - {text: 价格, link: "index.md#pricing"}
    - {text: 博客, link: blog/}
  header_button: {text: 开始使用, link: guide/start.md}
  repo_stars: true
```

当前页面所属的链接会高亮：页面 URL 以该链接的路径开头，或者以它 `match` 里的某个前缀开头。多个都符合时取最长的那个。指向首页的链接只在首页高亮；指向别的页面里某个锚点的链接（例如价格）永远不高亮。

按钮用正文颜色作为底色：浅色配色下是深色，深色配色下是浅色。想换颜色，在[自定义 CSS](#custom-css) 中设置 `.sumi-header-button` 的样式。

窗口变窄时，搜索框先缩成图标。在手机上，链接、star 数和按钮都不在页眉里显示，菜单会在导航上方列出这些链接和按钮。

## 页脚与社交链接 {#footer-and-social-links}

```yaml title="mkdocs.yml"
copyright: © 2026 The MkDocs NG project
extra:
  social:
    - icon: brand-github
      link: https://github.com/mkdocs-ng
      name: GitHub
    - icon: fontawesome/brands/x-twitter   # Material 的图标名也可以用
      link: https://x.com/mkdocs
```

产品网站常在页脚放几栏链接。每栏有 `title` 和 `links`；链接写成 `text` 加 `link`，普通字符串显示为文字：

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

## 自定义 CSS {#custom-css}

所有颜色、字体和尺寸都是 CSS 变量。用 `extra_css` 添加样式表：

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
