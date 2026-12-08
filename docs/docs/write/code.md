---
description: Syntax-highlighted code blocks with file names, line numbers and a copy button.
---

# Code blocks

Fenced code blocks are highlighted at build time by Pygments. Every block gets a copy button; no JavaScript highlighter is shipped.

```python
def greet(name: str) -> str:
    return f"Hello, {name}!"
```

## File names

Add `title="…"` after the language to show a file name above the code:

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

## Line numbers and highlighted lines

These options come from Python-Markdown's `codehilite`, or from `pymdownx.highlight` if you use it:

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

To show line numbers on every block, configure the extension:

```yaml title="mkdocs.yml"
markdown_extensions:
  - codehilite:
      linenums: true
```

## Added, removed and focused lines

Mark lines with `ins`, `del`, `focus` and `mark`, written like `hl_lines`: line numbers and ranges such as `"2 4-5"`. Added lines get a green band and a `+`, removed ones a red band and a `−`. With `focus`, the other lines fade until the reader points at the block.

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

Line numbers shift when you edit a block, so you can mark a line where it is instead, with a comment at its end. Sumi removes the comment from the code, and from what the copy button copies:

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

The comment can be `//`, `#`, `--`, `;`, `<!-- -->` or `/* */`, and holds `++`, `--`, `focus`, `highlight`, `warning` or `error`; `[!code focus:3]` marks three lines from there. These are the comments that VitePress and Shiki use, so the same Markdown works there too.

## Shell sessions

Use `console` for transcripts with prompts and output. The copy button then copies only the commands — without the `$` prompts and without the output.

```console
$ mkdocs build
INFO    -  Building documentation to directory: site
INFO    -  Documentation built in 0.42 seconds
```

## Diffs

```diff
 theme:
-  name: mkdocs
+  name: sumi
```

## Inline code

Write inline code with single backticks: `mkdocs serve`. In prose, Sumi gives inline code a quiet background that works in light and dark mode.

> [!TIP]
> To show tabs with one variant per operating system or language, see [Tabs](tabs.md).

## Reference

| What | Details |
| --- | --- |
| Output | Pygments HTML in `<div class="sumi-code">`, with a title bar when `title` is set. Marked lines are `<span class="line is-ins">` (and `is-del`, `is-focus`, `is-mark`, `is-warning`, `is-error`) inside `<div class="sumi-lines">`. |
| Without Sumi | A plain fenced code block. |
| JavaScript | Only for the copy button. Highlighting happens at build time. |
| Limits | Languages are the ones Pygments knows. Very long lines scroll sideways rather than wrap. |
{.compact}
