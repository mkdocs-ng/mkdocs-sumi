---
description: 带文件名、行号和复制按钮的语法高亮代码块。
---

# 代码块

围栏代码块在构建时由 Pygments 高亮。每个代码块都有复制按钮，页面上不附带任何 JavaScript 高亮库。

```python
def greet(name: str) -> str:
    return f"Hello, {name}!"
```

## 文件名 {#file-names}

在语言后面加 `title="…"`，就会在代码上方显示文件名：

````markdown
```toml title="pyproject.toml"
[project]
name = "my-docs"
dependencies = ["mkdocs-sumi"]
```
````

```toml title="pyproject.toml"
[project]
name = "my-docs"
dependencies = ["mkdocs-sumi"]
```

## 行号与高亮行 {#line-numbers-and-highlighted-lines}

这些选项来自 Python-Markdown 的 `codehilite`，如果你用的是 `pymdownx.highlight`，则来自它：

````markdown
```python hl_lines="2 3"
def total(items):
    subtotal = sum(i.price for i in items)
    return subtotal * 1.2
```
````

```python hl_lines="2 3"
def total(items):
    subtotal = sum(i.price for i in items)
    return subtotal * 1.2
```

要让每个代码块都显示行号，请配置扩展：

```yaml title="mkdocs.yml"
markdown_extensions:
  - codehilite:
      linenums: true
```

## 新增、删除和重点行 {#added-removed-and-focused-lines}

用 `ins`、`del`、`focus` 和 `mark` 标记代码行，写法和 `hl_lines` 一样：行号和范围，比如 `"2 4-5"`。新增的行是绿色底和 `+`，删除的行是红色底和 `−`。用了 `focus` 时，其他行会变淡，鼠标移到代码块上才恢复。

````markdown
```python title="app.py" del="3" ins="4"
def total(items):
    subtotal = sum(i.price for i in items)
    return subtotal * 1.2
    return round(subtotal * 1.2, 2)
```
````

```python title="app.py" del="3" ins="4"
def total(items):
    subtotal = sum(i.price for i in items)
    return subtotal * 1.2
    return round(subtotal * 1.2, 2)
```

改代码时行号会跟着变，所以也可以直接在那一行末尾写注释来标记。Sumi 会把注释从代码里去掉，复制按钮复制的内容里也没有：

````markdown
```yaml title="mkdocs.yml"
theme:
  name: mkdocs # [!code --]
  name: sumi # [!code ++]
plugins:
  - search
  - sumi # [!code focus]
```
````

```yaml title="mkdocs.yml"
theme:
  name: mkdocs # [!code --]
  name: sumi # [!code ++]
plugins:
  - search
  - sumi # [!code focus]
```

注释可以用 `//`、`#`、`--`、`;`、`<!-- -->` 或 `/* */`，里面写 `++`、`--`、`focus`、`highlight`、`warning` 或 `error`；`[!code focus:3]` 会从这一行起标记三行。这和 VitePress、Shiki 用的注释一样，同一份 Markdown 在那边也能用。

## 终端会话 {#shell-sessions}

带提示符和输出的终端记录请用 `console`。这样复制按钮只会复制命令，不带 `$` 提示符，也不带输出。

```console
$ mkdocs build
INFO    -  Building documentation to directory: site
INFO    -  Documentation built in 0.42 seconds
```

## 差异 {#diffs}

```diff
 theme:
-  name: mkdocs
+  name: sumi
```

## 行内代码 {#inline-code}

用单个反引号写行内代码：`mkdocs serve`。在正文中，Sumi 会给行内代码加一层浅色背景，浅色和深色模式下都清晰可读。

> [!TIP]
> 如果要按操作系统或语言分别展示多个版本，请看[标签页](tabs.md)。

## 参考 {#reference}

| 项目 | 说明 |
| --- | --- |
| 输出 | `<div class="sumi-code">` 中的 Pygments HTML，设置 `title` 时带标题栏。标记过的行是 `<div class="sumi-lines">` 里的 `<span class="line is-ins">`（还有 `is-del`、`is-focus`、`is-mark`、`is-warning`、`is-error`）。 |
| 没有 Sumi 时 | 普通的代码块。 |
| JavaScript | 只有复制按钮需要。高亮在构建时完成。 |
| 限制 | 支持的语言就是 Pygments 支持的语言。很长的行会横向滚动，不会自动换行。 |
{.compact}
