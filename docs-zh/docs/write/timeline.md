---
description: 把定义列表画成时间线，给标题加上日期，变成更新条目。
---

# 时间线与更新条目

两个与时间有关的组件。`{.timeline}` 把定义列表画成一条带日期的时间轴；`{.update}` 把一个标题变成带日期和标签的更新条目。

## 时间线 {#timeline}

在定义列表下面加一行 `{.timeline}`。每个术语是日期或标签，每条定义是这时发生的事。

```markdown
2026-04
:   MkDocs NG 从 MkDocs 1.6 分叉，发布第一个版本。

2026-11
:   Sumi 0.1 发布，带有提示框、标签页、步骤和本地搜索。

    第二天发布 Sumi 0.2，加入图表和中文文档。

2027
:   MkDocs NG 2.0。
{.timeline}
```

2026-04
:   MkDocs NG 从 MkDocs 1.6 分叉，发布第一个版本。

2026-11
:   Sumi 0.1 发布，带有提示框、标签页、步骤和本地搜索。

    第二天发布 Sumi 0.2，加入图表和中文文档。

2027
:   MkDocs NG 2.0。
{.timeline}

一条定义里可以放段落、列表、代码和图片，和普通定义列表一样缩进四个空格即可。在手机上，日期显示在条目上方。

## 更新条目 {#update-entries}

在标题下面加一行 `{.update}`，它就成了一条更新记录。`date` 按页面语言显示，`tags` 是用逗号分隔的标签。

```markdown
### 搜索按整词匹配
{.update date="2026-11-29" tags="搜索, 不兼容"}

搜 `port` 不再找到 *support*。

### 时间线
{.update date="2026-11-29" tags="组件"}

定义列表可以画成时间线了。
```

### 搜索按整词匹配 {#search-matches-whole-words}
{.update date="2026-11-29" tags="搜索, 不兼容"}

搜 `port` 不再找到 *support*。

### 时间线 {#timelines}
{.update date="2026-11-29" tags="组件"}

定义列表可以画成时间线了。

标题的文字和锚点保持不变，所以目录、搜索和指向它的链接都不受影响。属性也可以按 `attr_list` 的写法放在标题末尾：`### 时间线 {.update date="2026-11-29"}`。

日期必须写成 `YYYY-MM-DD`。其他写法的日期会被省略，构建时会打印一条警告。

> [!TIP]
> 整个项目的发布说明请看[发布与下载](../pages/releases.md)：它直接读取 GitHub Releases 和 PyPI。

## 参考 {#reference}

| 项目 | 说明 |
| --- | --- |
| 输出 | `<dl class="sumi-timeline">`；更新条目的标题带 `class="sumi-update"`，后面跟一个 `<p class="sumi-update-meta">`，里面是一个 `<time>` 和每个标签一个 `<span class="sumi-update-tag">`。 |
| 没有 Sumi 时 | 一个定义列表；一个标题，下面跟着花括号里的属性行。 |
| JavaScript | 不需要。 |
| 限制 | 时间线需要 `def_list`，`sumi` 插件会自动启用。日期必须是 `YYYY-MM-DD`。 |
{.compact}
