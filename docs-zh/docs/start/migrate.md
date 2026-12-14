---
description: 把现有站点从 Material for MkDocs（关键修复只到 2027-05-05）或其他主题迁移到 Sumi。
---

# 从 Material for MkDocs 迁移

Sumi 能读取为 Material for MkDocs 编写的内容和大部分配置。先改下面两行，再对照[需要调整的部分](#what-changes)看看你的站点用到了哪些。还在犹豫？看看 [Sumi 与 Material for MkDocs 对比](compare.md)。

```diff title="mkdocs.yml"
 theme:
-  name: material
+  name: sumi
 plugins:
   - search
+  - sumi
```

在 `requirements.txt` 里把 `mkdocs-material` 换成 `mkdocs-sumi`。它会一并安装 MkDocs NG 和 Material 站点常用的 `pymdownx` 扩展。

切换之后站点就能构建。Sumi 换了读法或略过的内容，会在构建日志里各占一行 INFO，`--strict` 构建照样通过。剩下的迁移工作，照着日志做，或者[交给 AI 编码代理](#finish-with-an-ai-agent)。

## 继续可用的部分 {#what-keeps-working}

| 你在用的 | 在 Sumi 中 |
| --- | --- |
| `admonition`、`!!! note` 和 `??? note` | 渲染为提示框，颜色与 `> [!NOTE]` 一致 |
| `pymdownx.details`、`pymdownx.tabbed`（alternate 样式） | 原生样式 |
| `pymdownx.superfences`、`pymdownx.highlight` | 支持；此时 Sumi 把代码高亮交给它们 |
| `pymdownx.arithmatex` | 用内置的 KaTeX 渲染 |
| `pymdownx.keys` | 保留；Sumi 自带的 `++Ctrl+K++` 让位 |
| 网格卡片（`<div class="grid cards" markdown>`）和 `{ .md-button }` 链接 | 显示为 Sumi 的卡片和按钮 |
| `theme.palette` | 按原设置使用浅色、深色或跟随系统；`primary` 颜色成为 Sumi 的[强调色](../customize/theme.md#accent-colours) |
| 不含 `navigation.tabs` 的 `theme.features` | 和 Material 一样，整个导航留在侧边栏 |
| `extra.social`、`extra.alternate`、`extra.analytics` | 原样读取，包括 `fontawesome/brands/…` 图标名 |
| `mkdocstrings` API 页面 | 有样式：签名、符号徽章（`show_symbol_type_heading`）、标签、嵌套成员、反向链接和源码面板。[推荐配置](../customize/plugin-authors.md#mkdocstrings) |
| 使用 Material `--md-*` 颜色或 `[data-md-color-scheme]` 的插件 CSS | 跟随 Sumi 的配色和深色模式。插件作者请看：[面向插件作者](../customize/plugin-authors.md) |
| `print-site` 插件 | 可以正常构建；Sumi 也自带[打印版](../pages/print.md) |
| `mike` 多版本（`extra.version.provider: mike`） | 原样读取；与 `theme.version_provider: mike` 相同 |
| `overrides/main.html` 中的 `announce` 和 `outdated` 块 | 显示在 Sumi 的公告栏和旧版本提示中 |
| 调用 `document$.subscribe(…)` 的脚本 | 在页面加载完成后执行 |
| 博客：`blog/posts/`、`.authors.yml`、`date`、`authors`、`tags`、`<!-- more -->` | 原样读取 |
| `blog` 插件（`material/blog`） | 由 Sumi 的[博客](../pages/blog.md)读取，包括 `blog_dir`、`enabled`、`pagination_per_page`、`categories` 和 `archive`；分页、分类页和归档保留原来的地址 |
| `tags` 插件和 front matter 中的 `tags` | 页面里的 `<!-- material/tags -->` 或 `[TAGS]` 会列出带标签的页面 |
| `social`、`privacy`、`offline`、`optimize`、`typeset`、`meta`、`info`、`projects` 和 `group` 插件 | 略过，每个在构建日志里留一行 |
| 用 `material.extensions.emoji` 配置的 `pymdownx.emoji` | 装着 Material 时不变；没装时 emoji 显示为 Unicode 字符（MkDocs NG 1.11.4+） |
| `:material-…:`、`:octicons-…:`、`:fontawesome-…:` 和 `:simple-…:` 图标 | Sumi 图标集里有同一个图标的就画出来；没有的会被略去，构建日志里会列出 |
| `material.extensions.preview` | 没装 Material 时略过（MkDocs NG 1.11.4+） |
| `custom_dir` 模板里的 `lang.t()`、`.icons/…` 和 Material partial | 照常渲染：`lang.t()` 给出 Sumi 的文案，`.icons/…` 给出对应的 Sumi 图标，Material 独有的 partial 输出为空 |
| front matter 中的 `hide: [toc, navigation]` | 改为 `hide: [toc, sidebar]` |
{.wide}

## 需要调整的部分 {#what-changes}

- `theme.features` 的其他条目会被忽略，Sumi 的[主题选项](../customize/theme.md)提供了对应的设置。
- Sumi 不生成社交卡片：分享链接的图片用 `theme.social_image` 统一设置。`meta` 插件的 `.meta.yml` 默认值不会生效，请把这些键写进每个页面的 front matter。
- 不支持代码注释（`# (1)!`）：注释会显示为代码里的普通注释，后面跟着它的列表。
- Sumi 找不到对应图标的会被略去。请改写成 `:lucide-name:` 或 `:brand-name:`（见[按键与图标](../write/keys-icons.md)）。
- `custom_dir` 里为 Material 写的、会替换 Sumi 同名 partial 的文件（比如 `partials/footer.html`）会被搁置，改用 Sumi 自己的，因为它的标记在这里没有样式。Sumi 没有的块（比如自定义首页里的 `tabs` 和 `hero`）不会显示：请把那一页改写成[落地页](../pages/landing.md)。Sumi 的 partial 和块见[覆盖模板](../customize/overrides.md)。
- 不模拟 Material Insiders 的功能。

## 交给 AI 编码代理收尾 {#finish-with-an-ai-agent}

Sumi 保证切换后的站点能构建；剩下的迁移工作很机械，Claude Code 这类编码代理做得很好。把 [Sumi 技能文件](https://sumi.mkdocs-ng.org/skill.md)交给它（里面有一节专讲从 Material 迁移），然后说：

```text
按照 https://sumi.mkdocs-ng.org/skill.md，把这个站点从 Material for MkDocs 迁移到 Sumi。
```

代理以构建日志为依据：每一行提到 Material 的日志，就是一处要改写的地方。

> [!NOTE]
> 如果切换后某个页面显示不对，请[提交 issue](https://github.com/mkdocs-ng/mkdocs-sumi/issues)，附上导致问题的 Markdown。
