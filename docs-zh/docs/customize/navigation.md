---
description: 标签、侧边栏、章节首页、面包屑、版本和语言是如何生成的。
---

# 导航

Sumi 根据 MkDocs 的 `nav` 生成导航；没有 `nav` 时，根据文件夹结构生成。

```yaml title="mkdocs.yml"
nav:
  - 首页: index.md
  - 指南:
      - guide/index.md          # 章节首页
      - 安装: guide/install.md
      - 配置: guide/configure.md
  - 参考:
      - reference/index.md
      - 命令行: reference/cli.md
  - 博客: blog/index.md
```

## 标签与侧边栏 {#tabs-and-sidebar}

- 每个**顶层章节**都是页眉中的一个标签。侧边栏只显示当前标签下的页面。
- **顶层页面**，例如上面的“首页”和“博客”，也是标签。
- 如果一个章节的第一项是没有标题的 `index.md`，这个页面就是该章节的首页：标签、侧边栏标题和章节名都链接到它。
- 嵌套章节可以折叠。当前页面所在的章节是展开的。

在小屏幕上，标签和侧边栏会移进一个由菜单按钮打开的抽屉。没有侧边栏的页面（如落地页，或 `wide`、`blog` 布局的页面）也会在抽屉里列出导航。

设置 `navigation_tabs: false` 后，整个导航都显示在侧边栏中。

## 页面目录 {#table-of-contents}

不超过 `toc_depth`（默认第 3 级）的标题会列在右侧，滚动时当前小节会高亮。在窄屏上，目录折叠在页面顶部。

## 上一页与下一页 {#previous-and-next}

上一页和下一页的链接按导航顺序排列。<kbd>[</kbd> 和 <kbd>]</kbd> 在页面间跳转；<kbd>j</kbd> 和 <kbd>k</kbd> 在标题间跳转。

## 版本 {#versions}

Sumi 读取 [mike](https://github.com/jimporter/mike) 写出的 `versions.json` 文件，在页眉中显示版本菜单，并在旧版本上显示提示。

```yaml title="mkdocs.yml"
theme:
  name: sumi
  version_provider: mike
```

```sh
mike deploy --push --update-aliases 0.2 latest
mike set-default --push latest
```

### 放在文件夹里的版本 {#versions-in-folders}

如果旧版本就是同一站点里的普通页面，比如 `v1.0/`，把它们列在 `theme.versions` 下，最新的放在第一个。Sumi 会显示版本菜单，并在旧版本上显示提示，不需要 `versions.json`，也不需要 JavaScript。`path` 是该版本在 `docs/` 中的文件夹，最新版本通常留空。

```yaml title="mkdocs.yml"
theme:
  name: sumi
  versions:
    - {title: "1.1", path: ""}
    - {title: "1.0", path: v1.0/}
```

旧版本的页面会把最新版本的同一页作为 canonical 地址，也不会进 `sitemap.xml`，搜索引擎会把读者带到当前文档。用 mike 时，它自己的 `canonical_version` 设置有同样的效果。

### 旧版本提示 {#old-version-notice}

除最新版本外，每个版本的页眉上方都有一行提示，说明有更新的版本并给出链接。仍在维护的版本，比如长期支持版，不该带这条提示：在它的条目里加 `banner: false`。

```yaml title="mkdocs.yml"
theme:
  name: sumi
  versions:
    - {title: "3.0", path: ""}
    - {title: "2.0 LTS", path: v2.0/, banner: false}
    - {title: "1.0", path: v1.0/}
```

在页面的 front matter 里写 `version_banner: false`，这一页不显示提示；`theme.version_banner: false` 让整个站点都不显示，用 mike 时也一样。想改提示的文字，填写 [`outdated` 块](overrides.md#extending-blocks)。

## 语言 {#languages}

在多语言站点上，页眉会显示语言菜单，命令面板也会为每种语言加一条“切换语言：……”命令。使用 MkDocs NG 1.11 或更高版本时，把各语言列在 `languages` 下，菜单就会把每个页面链接到其他语言中的同一页面；见[语言](i18n.md#multilingual-sites)。

使用较旧的 MkDocs，或者要链接到其他站点时，自己把它们列在 `extra.alternate` 下：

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

## 页面状态 {#page-status}

在页面的 front matter 里写上 `status`，侧栏里这个页面旁边和标题上方就会出现一个小标签，读者一眼就能看出哪些是新内容、哪些快要淘汰。

```yaml
---
status: new
---
```

| 状态 | 标签 |
| --- | --- |
| `new` | 新 |
| `updated` | 已更新 |
| `beta` | 测试版 |
| `experimental` | 实验性 |
| `deprecated` | 已弃用 |

标签文字跟随界面语言。其他名字按原样显示，或者显示你在 `extra.status` 下给它起的标题，这和 Material 用的是同一个键：

```yaml title="mkdocs.yml"
extra:
  status:
    new: 最近新增          # 读者指向标签时显示
    preview: 预览          # 你自己的状态
```

写在某个栏目的 `index.md` 上时，标签显示在侧栏的栏目标题旁边。Material 站点的 `status:` front matter 换到 Sumi 后照样有效。

## 编辑链接 {#edit-links}

设置了 `repo_url` 和 `edit_uri` 后，每个页面底部和页面菜单中都会显示 **编辑此页**。

```yaml title="mkdocs.yml"
repo_url: https://github.com/me/project
edit_uri: edit/main/docs/
```
