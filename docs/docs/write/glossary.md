---
description: Explain abbreviations and terms in place, with one glossary file for the whole site.
status: new
---

# Abbreviations and glossary

Define an abbreviation once and every use of it on the page is underlined. Readers point at it, tab to it or tap it to see what it means, so the text stays short and nobody has to look the term up.

## Abbreviations

Write `*[term]: meaning` on a line of its own, anywhere on the page. The line itself is not shown.

```markdown
The site is plain HTML that CI rebuilds on every push.

*[HTML]: HyperText Markup Language
*[CI]: Continuous integration: every change is built and tested before it is merged.
```

The site is plain HTML that CI rebuilds on every push.

*[HTML]: HyperText Markup Language
*[CI]: Continuous integration: every change is built and tested before it is merged.

The meaning opens in a small card above the word: on hover with a mouse, on keyboard focus, and on a tap on a phone, where a browser's own tooltip never appears. A tap anywhere else or <kbd>Esc</kbd> closes it. Terms are matched as whole words and are case sensitive.

## A glossary for the whole site {#glossary}

Keep the terms your docs use everywhere in one file, and give its path, relative to `mkdocs.yml`, as the plugin's `glossary` option:

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      glossary: includes/glossary.md
```

```markdown title="includes/glossary.md"
*[API]: Application programming interface
*[CLI]: Command-line interface
*[SSO]: Single sign-on
```

Every page then knows these terms, and a page can still define its own or give a term a different meaning. Keep the file outside `docs/`, or Sumi leaves it out of the site if it is inside. `mkdocs serve` rebuilds when it changes.

> [!NOTE] Coming from Material
> Material sites add a glossary with `pymdownx.snippets` and `auto_append`. That keeps working; the `glossary` option does the same without the extra extension, and leaves the page's **Copy as Markdown** text free of the glossary lines.

## Reference

| Syntax | Output |
| --- | --- |
| `*[term]: meaning` | `<abbr title="meaning">term</abbr>` around each use of the term on the page |
| `glossary:` plugin option | The terms of one file on every page |

The `abbr` extension is turned on by the Sumi plugin; nothing goes under `markdown_extensions`.
