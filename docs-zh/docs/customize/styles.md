---
description: 在 mkdocs.yml 里用一行选定整体风格：Sumi、适合博客和书的衬线“纸张”风格，或 GitHub README 的样子。
---

# 风格预设

风格预设用一行配置改变整个站点的样子：字体、颜色、标题、代码、表格和提示框。它由作者在 `mkdocs.yml` 里选定，读者没有切换按钮，站点始终是你想要的样子。

```yaml title="mkdocs.yml"
theme:
  name: sumi
  style: paper
```

| 风格 | 适合 | 样子 |
| --- | --- | --- |
| `sumi` | 文档和产品站点 | 默认风格：Inter 字体、暖白底色、朱红强调色。 |
| `paper` | 博客、长文、书，需要从头读到尾的内容 | 米色纸张上的衬线正文，行距更宽，链接是墨色加强调色下划线。 |
| `github` | 希望和代码仓库一个感觉的项目文档 | README 的样子：系统字体、白色页面、标题下有分隔线、GitHub 式的提示框和表格。 |
{.compact}

每种预设都有浅色和深色两个版本，支持 Sumi 的所有界面语言，除此之外什么都不改：Markdown、组件、布局和脚本都一样。不写 `style`，或者写 `sumi`，站点和原来完全一样。

## Sumi {#sumi}

![Sumi 风格的文档页](../../assets/styles/sumi.jpg)

## Paper（纸张） {#paper}

适合从头读到尾的文字。正文和标题用衬线字体，字号略大、行距更宽；正文栏稍窄一些，一行的字数和印刷书籍差不多。表格、字段参考、标签和图注仍用无衬线字体，小字号下更好读。

![Paper 风格的博客文章](../../assets/styles/paper.jpg)

不下载任何字体。Paper 使用读者系统里自带的衬线字体：苹果设备上是 Iowan Old Style 或 Charter，Windows 上是 Cambria 或 Georgia，Linux 和安卓上是 Noto Serif，中文是宋体或思源宋体。

## GitHub {#github}

适合读者常在 GitHub 上的项目。站点看起来就像渲染后的 README：系统自带字体、白色页面（或 GitHub 的深色页面）、标题下有分隔线、灰底代码块、带边框的表格、左侧一道彩色竖线的提示框。强调色是 GitHub 的蓝色。

![GitHub 风格的文档页](../../assets/styles/github.jpg)

## 强调色 {#accent-colour}

每种预设自带强调色：`paper` 保留朱红，`github` 用蓝色。在 `mkdocs.yml` 里设置的 [`accent`](theme.md#accent-colours) 优先于预设：

```yaml title="mkdocs.yml"
theme:
  name: sumi
  style: paper
  accent: indigo
```

## 单个页面用别的风格 {#one-page-in-another-style}

页面可以在 front matter 里选择自己的预设，比如文档站里的一篇长文或发布故事：

```yaml title="docs/blog/posts/why-we-rewrote-it.md"
---
style: paper
---
```

## 自己微调 {#your-own-adjustments}

预设就是 `<html data-style="…">` 上的一组 CSS 变量。想调整哪一项，在[自定义 CSS](theme.md#custom-css) 里覆盖对应的变量：

```css title="docs/stylesheets/extra.css"
[data-style="paper"] {
  --sumi-content-w: 40rem;   /* 行更短 */
  --sumi-bg: #fbf9f3;        /* 纸色更浅 */
}
```

读者在宽屏上仍然可以用页面菜单或 <kbd>=</kbd> 键加宽正文，见[阅读宽度](search.md#reading-width-and-collapsing)。

## 参考 {#reference}

| 项目 | 说明 |
| --- | --- |
| 选项 | `theme.style`：`sumi`（默认）、`paper` 或 `github`。单个页面在 front matter 里写 `style:`。 |
| 输出 | `<html>` 上的 `data-style="paper"` 或 `data-style="github"`，以及该预设的样式表（压缩后约 1.5 KB），只在用到它的页面加载。`sumi` 什么都不加。 |
| JavaScript | 不需要。 |
| 限制 | 一个页面只能用一种预设。预设不加载网络字体，使用读者系统里已安装的字体。 |
{.compact}
