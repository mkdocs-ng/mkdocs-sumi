"""The Sumi Markdown extension: native-Markdown components.

Every component is written in plain Markdown plus at most one `{…}`
attribute line, so the source stays readable on GitHub and in the Markdown
copy that MkDocs publishes for LLMs:

- `> [!NOTE]` blockquotes become callouts;
- `{.steps}` after an ordered list makes a procedure;
- `{.cards}` after a bullet list makes a card grid;
- `{.fields}` after a table makes a parameter reference;
- `{caption="…"}` after an image or table adds a caption;
- `![Demo](demo.mp4)` (an image link to a video file) is a native video player;
- adjacent fences with `{tab="…"}` become a tab set;
- `title="…"` on a fence adds a file name header;
- `ins="…"`, `del="…"`, `focus="…"` and `mark="…"` on a fence (or `// [!code ++]`
  comments in it) mark added, removed, focused and highlighted lines;
- ```` ```filetree ```` and ```` ```mermaid ```` fences become a file tree and a diagram;
- ```` ```echarts ```` (YAML or JSON) and ```` ```markmap ```` fences become a chart and a mind map;
- `{.gallery}` after a list of images makes an image grid;
- `{.timeline}` after a definition list makes a timeline;
- `{.update date="…" tags="…"}` under a heading makes it a dated changelog entry;
- `**New**{.badge}` is a status badge (plain `attr_list`, styled by the theme);
- `$…$` and `$$…$$` are math, rendered by KaTeX in the browser;
- `++Ctrl+K++` is a key chord and `:lucide-rocket:` an inline icon.
"""

from __future__ import annotations

import datetime
import logging
import re
import xml.etree.ElementTree as etree
from html import escape, unescape
from typing import Any

from markdown import Extension, Markdown
from markdown.inlinepatterns import InlineProcessor
from markdown.postprocessors import Postprocessor
from markdown.preprocessors import Preprocessor
from markdown.treeprocessors import Treeprocessor
from markdown.util import HTML_PLACEHOLDER_RE
from markdown.util import AtomicString

from mkdocs_sumi.i18n import format_date, translator
from mkdocs_sumi.icons import has_icon, icon, material_icon, unknown_material_icons
from mkdocs_sumi.markdown import charts, filetree
from mkdocs_sumi.markdown.attrs import Attrs, match_attr_line, parse_attrs

log = logging.getLogger('mkdocs.plugins.sumi')

# ---------------------------------------------------------------------------
# Callout vocabulary
# ---------------------------------------------------------------------------

CALLOUT_ICONS = {
    'note': 'info',
    'info': 'info',
    'tip': 'lightbulb',
    'hint': 'lightbulb',
    'important': 'message-square-warning',
    'success': 'circle-check',
    'check': 'circle-check',
    'question': 'circle-help',
    'faq': 'circle-help',
    'warning': 'triangle-alert',
    'attention': 'triangle-alert',
    'caution': 'octagon-alert',
    'failure': 'circle-x',
    'danger': 'zap',
    'error': 'circle-x',
    'bug': 'bug',
    'example': 'flask-conical',
    'quote': 'quote',
    'abstract': 'clipboard-list',
    'summary': 'clipboard-list',
    'tldr': 'clipboard-list',
    'todo': 'list-todo',
}

# The colour family each type belongs to.
CALLOUT_FAMILY = {
    'note': 'note', 'info': 'note', 'todo': 'note',
    'tip': 'tip', 'hint': 'tip', 'success': 'tip', 'check': 'tip',
    'important': 'important', 'question': 'important', 'faq': 'important', 'example': 'important',
    'abstract': 'important', 'summary': 'important', 'tldr': 'important',
    'warning': 'warning', 'attention': 'warning',
    'caution': 'caution', 'danger': 'caution', 'failure': 'caution', 'error': 'caution', 'bug': 'caution',
    'quote': 'quote',
}

CALLOUT_LABELS = {
    'en': {
        'note': 'Note', 'info': 'Info', 'tip': 'Tip', 'hint': 'Hint', 'important': 'Important',
        'success': 'Success', 'check': 'Check', 'question': 'Question', 'faq': 'FAQ',
        'warning': 'Warning', 'attention': 'Attention', 'caution': 'Caution', 'failure': 'Failure',
        'danger': 'Danger', 'error': 'Error', 'bug': 'Bug', 'example': 'Example', 'quote': 'Quote',
        'abstract': 'Abstract', 'summary': 'Summary', 'tldr': 'TL;DR', 'todo': 'To do',
    },
    'zh': {
        'note': '注意', 'info': '信息', 'tip': '提示', 'hint': '提示', 'important': '重要',
        'success': '成功', 'check': '检查', 'question': '问题', 'faq': '常见问题',
        'warning': '警告', 'attention': '注意', 'caution': '小心', 'failure': '失败',
        'danger': '危险', 'error': '错误', 'bug': '缺陷', 'example': '示例', 'quote': '引用',
        'abstract': '摘要', 'summary': '摘要', 'tldr': '太长不看', 'todo': '待办',
    },
}

IMAGE_RE = re.compile(r'^!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])$')
CALLOUT_RE = re.compile(r'^\[!(?P<type>[A-Za-z]+)\](?P<fold>[+-]?)[ \t]*(?P<title>[^\n]*)(?:\n|$)')

# ---------------------------------------------------------------------------
# Fences
# ---------------------------------------------------------------------------

FENCE_OPEN_RE = re.compile(r'^(?P<indent>[ \t]*)(?P<fence>`{3,}|~{3,})[ \t]*(?P<info>[^`\n]*?)[ \t]*$')
# A fence inside a blockquote or callout (`> ```text`), perhaps in a list there.
QUOTED_FENCE_RE = re.compile(r'^(?P<indent>[ \t]*>(?:[ \t]*>)*[ \t]*)(?P<fence>`{3,}|~{3,})[ \t]*(?P<info>[^`\n]*?)[ \t]*$')
_KV_RE = r'(?P<key>{key})=(?:"(?P<dq>[^"]*)"|\'(?P<sq>[^\']*)\'|(?P<bare>[^\s}}]+))'


def _take(info: str, key: str) -> tuple[str, str | None]:
    """Remove `key="value"` from a fence info string; return (info, value)."""
    m = re.search(r'(?:^|(?<=[\s{]))' + _KV_RE.format(key=key), info)
    if not m:
        return info, None
    value = m.group('dq') if m.group('dq') is not None else m.group('sq') if m.group('sq') is not None else m.group('bare')
    info = (info[: m.start()] + info[m.end():])
    info = re.sub(r'\{\s*\}', '', info)
    info = re.sub(r'[ \t]{2,}', ' ', info).strip()
    return info, value


def _lang(info: str) -> str:
    m = re.match(r'\{?\s*\.?([\w#.+-]+)', info)
    return m.group(1).lower() if m else ''


# A line-marker comment at the end of a code line, as in Shiki and VitePress:
# `// [!code ++]`, `# [!code --]`, `<!-- [!code focus] -->`, `/* [!code highlight:3] */`.
_CODE_MARK_RE = re.compile(
    r'[ \t]*(?:\/\/|#|--|;|%|<!--|\/\*|\{\/\*)[ \t]*\[!code[ \t]+(?P<kind>\+\+|--|focus|highlight|hl|mark|warning|error)'
    r'(?::(?P<n>\d+))?\][ \t]*(?:-->|\*\/\}?|\*\/)?[ \t]*$')
_MARK_KINDS = {'++': 'ins', '--': 'del', 'focus': 'focus', 'highlight': 'mark', 'hl': 'mark', 'mark': 'mark',
               'warning': 'warning', 'error': 'error'}


def _line_numbers(spec: str | None) -> set[int]:
    """`"3 5-7"` or `"3,5-7"` -> {3, 5, 6, 7}."""
    out: set[int] = set()
    for part in re.split(r'[\s,]+', (spec or '').strip()):
        m = re.fullmatch(r'(\d+)(?:-(\d+))?', part)
        if m:
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            out.update(range(min(a, b), max(a, b) + 1))
    return out


class _Fence:
    __slots__ = ('start', 'end', 'indent', 'info', 'lines', 'tab', 'title', 'lang', 'opener', 'closer', 'raw',
                 'marks')

    def __init__(self, start, end, indent, opener, info, lines, closer, raw):
        self.start, self.end, self.indent, self.raw = start, end, indent, raw
        self.opener, self.closer = opener, closer
        self.info, self.lines = info, lines
        self.info, self.tab = _take(self.info, 'tab')
        self.info, self.title = _take(self.info, 'title')
        self.lang = _lang(self.info)
        # Line markers: fence attributes, then comments at the end of lines (removed from the code).
        self.marks: dict[int, set[str]] = {}
        for kind in ('ins', 'del', 'focus', 'mark'):
            self.info, spec = _take(self.info, kind)
            for n in _line_numbers(spec):
                self.marks.setdefault(n, set()).add(kind)
        # Not in a fence that shows other fences, such as a Markdown example of these comments.
        if '[!code' in ''.join(lines) and not any(FENCE_OPEN_RE.match(ln) for ln in lines):
            kept = []
            for i, ln in enumerate(lines, 1):
                m = _CODE_MARK_RE.search(ln)
                if m:
                    ln = ln[: m.start()]
                    for n in range(i, i + int(m.group('n') or 1)):
                        self.marks.setdefault(n, set()).add(_MARK_KINDS[m.group('kind')])
                kept.append(ln)
            self.lines = kept


class FencePreprocessor(Preprocessor):
    """Group `{tab=…}` fences, add titles, and render filetree / mermaid fences.

    Runs before the fence processor of either `fenced_code` or
    `pymdownx.superfences`, and only rewrites what it recognises.
    """

    def __init__(self, md: Markdown, ext: SumiExtension):
        super().__init__(md)
        self.ext = ext

    def _scan(self, lines: list[str]) -> list[_Fence | str]:
        out: list[_Fence | str] = []
        i = 0
        while i < len(lines):
            m = FENCE_OPEN_RE.match(lines[i])
            quoted = False
            if not m and '>' in lines[i] and self._nested_fences_unsupported():
                m = QUOTED_FENCE_RE.match(lines[i])
                quoted = m is not None
            if not m:
                out.append(lines[i])
                i += 1
                continue
            fence = m.group('fence')
            lead = r'^[ \t>]*' if quoted else r'^[ \t]*'
            close_re = re.compile(lead + re.escape(fence[0]) + '{' + str(len(fence)) + r',}[ \t]*$')
            j = i + 1
            while j < len(lines) and not close_re.match(lines[j]):
                if quoted and not lines[j].lstrip().startswith('>'):  # the quote ended first
                    j = len(lines)
                    break
                j += 1
            if j >= len(lines):  # unclosed: leave it alone
                if quoted:
                    out.append(lines[i])
                    i += 1
                    continue
                out.extend(lines[i:])
                break
            out.append(_Fence(i, j, m.group('indent'), fence, m.group('info'), lines[i + 1: j], lines[j], lines[i]))
            i = j + 1
        return out

    def _stash(self, html: str) -> str:
        return self.md.htmlStash.store(html)

    def _emit_code(self, f: _Fence) -> list[str]:
        ind = f.indent
        if '>' in ind:
            return self._quoted_block(f)
        if f.lang == 'filetree':
            body = [ln[len(ind):] if ln.startswith(ind) else ln for ln in f.lines]
            return ['', ind + self._stash(filetree.render('\n'.join(body), f.title)), '']
        if f.lang == 'mermaid' and self.ext.getConfig('mermaid'):
            body = '\n'.join(ln[len(ind):] if ln.startswith(ind) else ln for ln in f.lines)
            title = f'<figcaption>{escape(f.title)}</figcaption>' if f.title else ''
            html = f'<figure class="sumi-diagram"><pre class="mermaid">{escape(body)}</pre>{title}</figure>'
            return ['', ind + self._stash(html), '']
        if f.lang in ('echarts', 'markmap') and self.ext.getConfig(f.lang):
            _, height = _take(f.info, 'height')
            body = '\n'.join(ln[len(ind):] if ln.startswith(ind) else ln for ln in f.lines)
            html = charts.echarts(body, f.title, height) if f.lang == 'echarts' else charts.markmap(body, f.title, height)
            if html is not None:
                return ['', ind + self._stash(html), '']
        if ind and self._nested_fences_unsupported():
            block = self._indented_block(f)
        elif f.tab is None and f.title is None and not f.marks:
            block = [f.raw, *f.lines, f.closer]
        else:
            block = [f'{ind}{f.opener}{f.info}', *f.lines, f.closer]
        if f.marks:
            block = ['', ind + self._stash(_lines_open(f.marks)), '', *block, '', ind + self._stash('</div>'), '']
        if f.title:
            head = (f'<div class="sumi-code" data-title="{escape(f.title)}">'
                    f'<div class="sumi-code-title">{icon("file-code")}<span>{escape(f.title)}</span></div>')
            return ['', ind + self._stash(head), '', *block, '', ind + self._stash('</div>'), '']
        return block

    def _nested_fences_unsupported(self) -> bool:
        # Python-Markdown's `fenced_code` only sees fences at the start of a
        # line, so a fence inside a list item or callout came out as inline
        # code. `pymdownx.superfences` handles nesting itself.
        names = {type(e).__module__ for e in self.md.registeredExtensions}
        return 'pymdownx.superfences' not in names

    def _quoted_block(self, f: _Fence) -> list[str]:
        """A fence inside a blockquote or callout, as an indented code block inside the quote.

        Only plain code is rewritten; a fence with a tab, a title or a diagram
        is left as it was written.
        """
        if f.tab is not None or f.title is not None or f.lang in ('filetree', 'mermaid', 'echarts', 'markdown'):
            return [f.raw, *f.lines, f.closer]
        quote = f.indent[: f.indent.rindex('>') + 1]
        if f.marks:
            return [quote, f.indent + self._stash(_lines_open(f.marks)), quote,
                    *self._quoted_body(f, quote), quote, f.indent + self._stash('</div>'), quote]
        return self._quoted_body(f, quote)

    def _quoted_body(self, f: _Fence, quote: str) -> list[str]:
        ind = f.indent + '    '
        names = {type(e).__module__ for e in self.md.registeredExtensions}
        head = [f'{ind}:::{f.lang}'] if f.lang and 'markdown.extensions.codehilite' in names else []
        body = []
        for ln in f.lines:
            text = ln[len(f.indent):] if ln.startswith(f.indent) else ln.lstrip(' \t>')
            body.append(ind + text if text.strip() else quote)
        return [quote, *head, *body, quote]

    def _indented_block(self, f: _Fence) -> list[str]:
        """Rewrite an indented fence as an indented code block, which nests."""
        ind = f.indent + '    '
        names = {type(e).__module__ for e in self.md.registeredExtensions}
        body = [ln[len(f.indent):] if ln.startswith(f.indent) else ln.lstrip() for ln in f.lines]
        head = [f'{ind}:::{f.lang}'] if f.lang and 'markdown.extensions.codehilite' in names else []
        return ['', *head, *[(ind + ln) if ln.strip() else '' for ln in body], '']

    def run(self, lines: list[str]) -> list[str]:
        items = self._scan(lines)
        if not any(isinstance(it, _Fence) for it in items):
            return lines
        out: list[str] = []
        k = 0
        while k < len(items):
            it = items[k]
            if isinstance(it, str):
                out.append(it)
                k += 1
                continue
            if it.tab is None:
                out.extend(self._emit_code(it))
                k += 1
                continue
            # Collect adjacent tabbed fences at the same indentation.
            group = [it]
            n = k + 1
            while True:
                m = n
                while m < len(items) and isinstance(items[m], str) and not items[m].strip():
                    m += 1
                if m < len(items) and isinstance(items[m], _Fence) and items[m].tab is not None \
                        and items[m].indent == it.indent:
                    group.append(items[m])
                    n = m + 1
                else:
                    break
            ind = it.indent
            labels = [g.tab or str(i + 1) for i, g in enumerate(group)]
            self.ext.tab_groups += 1
            gid = self.ext.tab_groups
            out += ['', ind + self._stash(f'<div class="sumi-tabs" data-group="{escape("|".join(labels))}">'), '']
            for i, g in enumerate(group):
                out += ['', ind + self._stash(
                    f'<div class="sumi-tab" data-label="{escape(labels[i])}" id="tab-{gid}-{i + 1}">'
                    f'<div class="sumi-tab-label">{escape(labels[i])}</div>'), '']
                out += self._emit_code(g)
                out += ['', ind + self._stash('</div>'), '']
            out += ['', ind + self._stash('</div>'), '']
            k = n
        return out


def _lines_open(marks: dict[int, set[str]]) -> str:
    """The wrapper that LineMarkPostprocessor finds: line number -> classes."""
    data = ';'.join(f'{n}:{" ".join(sorted(k))}' for n, k in sorted(marks.items()))
    focus = ' sumi-lines--focus' if any('focus' in k for k in marks.values()) else ''
    return f'<div class="sumi-lines{focus}" data-lines="{escape(data)}">'


_LINES_RE = re.compile(r'<div class="sumi-lines(?P<focus>[^"]*)" data-lines="(?P<data>[^"]*)">(?P<pre>.*?<code[^>]*>)'
                       r'(?P<code>.*?)</code>', re.S)
_TAG_SPLIT_RE = re.compile(r'(<[^>]+>)')


def _split_lines(code: str) -> list[str]:
    """Highlighted code as one string per line, each with its open spans closed and reopened."""
    lines: list[str] = []
    cur: list[str] = []
    stack: list[str] = []   # tags opened on this line
    carry: list[str] = []   # tags still open from earlier lines, reopened at the first content
    for tok in _TAG_SPLIT_RE.split(code):
        if not tok:
            continue
        if tok.startswith('</'):
            if carry:
                carry.pop()
            elif stack:
                stack.pop()
                cur.append(tok)
            continue
        if tok.startswith('<'):
            cur.extend(carry)
            stack.extend(carry)
            carry = []
            if not tok.endswith('/>'):
                stack.append(tok)
            cur.append(tok)
            continue
        parts = tok.split('\n')
        for i, part in enumerate(parts):
            if part:
                cur.extend(carry)
                stack.extend(carry)
                carry = []
                cur.append(part)
            if i < len(parts) - 1:
                cur.extend('</span>' for _ in stack)
                lines.append(''.join(cur) + '\n')
                cur = []
                carry = stack + carry
                stack = []
    if _TAG_SPLIT_RE.sub('', ''.join(cur)):
        cur.extend('</span>' for _ in stack)
        lines.append(''.join(cur))
    return lines


class LineMarkPostprocessor(Postprocessor):
    """Wrap each line of a marked fence in `<span class="line ins">` and the like."""

    def run(self, text: str) -> str:
        if 'class="sumi-lines' not in text:
            return text

        def sub(m: re.Match[str]) -> str:
            marks: dict[int, str] = {}
            for item in m.group('data').split(';'):
                n, _, kinds = item.partition(':')
                if n.isdigit():
                    marks[int(n)] = kinds
            out = []
            for i, line in enumerate(_split_lines(m.group('code')), 1):
                cls = ' '.join(f'is-{k}' for k in marks.get(i, '').split())
                out.append(f'<span class="line{" " + cls if cls else ""}">{line}</span>')
            return (f'<div class="sumi-lines{m.group("focus")}" data-lines="{m.group("data")}">'
                    f'{m.group("pre")}{"".join(out)}</code>')

        return _LINES_RE.sub(sub, text)


_CALLOUT_LINE_RE = re.compile(r'^(?P<quote>[ \t]*(?:>[ \t]?)+)\[![A-Za-z]+\][+-]?[^\n]*$')
_QUOTED_LIST_RE = re.compile(r'^[ \t]{0,3}(?:[-*+]|\d{1,9}[.)])[ \t]+\S')


class BlockPreprocessor(Preprocessor):
    """Isolate `{…}` attribute lines and stash `$$` math blocks.

    Runs after fences are stashed, so code is never touched.
    """

    def __init__(self, md: Markdown, ext: SumiExtension):
        super().__init__(md)
        self.ext = ext

    def run(self, lines: list[str]) -> list[str]:
        out: list[str] = []
        math = self.ext.getConfig('math')
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            # GitHub lets a list follow the `> [!NOTE]` line directly; Markdown
            # needs a blank quote line between them, or the list runs into the title.
            m = _CALLOUT_LINE_RE.match(line)
            if m and i + 1 < len(lines) and _QUOTED_LIST_RE.match(lines[i + 1][len(m.group('quote')):] if
                                                                   lines[i + 1].startswith(m.group('quote')) else ''):
                out += [line, m.group('quote').rstrip()]
                i += 1
                continue
            if math and stripped.startswith('$$'):
                ind = line[: len(line) - len(line.lstrip())]
                rest = stripped[2:]
                if rest.endswith('$$') and len(rest) > 2:
                    tex = rest[:-2].strip()
                    out += ['', ind + self._math(tex), '']
                    i += 1
                    continue
                j = i + 1
                body = [rest] if rest.strip() else []
                while j < len(lines) and not lines[j].strip().endswith('$$'):
                    body.append(lines[j].strip())
                    j += 1
                if j < len(lines):
                    last = lines[j].strip()[:-2].strip()
                    if last:
                        body.append(last)
                    out += ['', ind + self._math('\n'.join(body)), '']
                    i = j + 1
                    continue
            if line[:1] == '{' and match_attr_line(line):
                if out and out[-1].strip():
                    out.append('')
                out.append(line.strip())
                if i + 1 < len(lines) and lines[i + 1].strip():
                    out.append('')
                i += 1
                continue
            out.append(line)
            i += 1
        return out

    def _math(self, tex: str) -> str:
        self.ext.page_features.add('math')
        return self.md.htmlStash.store(f'<div class="sumi-math math-display">{escape(tex)}</div>')


class MathInline(InlineProcessor):
    def __init__(self, pattern: str, md: Markdown, ext: SumiExtension):
        super().__init__(pattern, md)
        self.ext = ext

    def handleMatch(self, m, data):  # type: ignore[override]
        el = etree.Element('span', {'class': 'sumi-math math-inline'})
        el.text = AtomicString(m.group(1))
        self.ext.page_features.add('math')
        return el, m.start(0), m.end(0)


class KeysInline(InlineProcessor):
    def handleMatch(self, m, data):  # type: ignore[override]
        keys = [k.strip() for k in m.group(1).split('+') if k.strip()]
        el = etree.Element('span', {'class': 'sumi-keys'})
        for n, key in enumerate(keys):
            if n:
                sep = etree.SubElement(el, 'span', {'class': 'sumi-keys-sep'})
                sep.text = '+'
            kbd = etree.SubElement(el, 'kbd')
            kbd.text = AtomicString(key)
        return el, m.start(0), m.end(0)


class IconInline(InlineProcessor):
    def handleMatch(self, m, data):  # type: ignore[override]
        name = m.group(1)
        if not has_icon(name):
            return None, None, None
        return self.md.htmlStash.store(str(icon(name, 'sumi-icon-inline'))), m.start(0), m.end(0)


class MaterialIconInline(InlineProcessor):
    """Material's icon shortcodes, unless the `pymdownx.emoji` index knows them.

    With Material installed its emoji index draws them; otherwise Sumi draws the
    icons it has and leaves the rest out, with one line in the build log. The
    attribute list Material sites add for sizing (`{ .lg .middle }`) goes too.
    """

    def _emoji_knows(self, shortcode: str) -> bool:
        emoji = self.md.inlinePatterns['emoji'] if 'emoji' in self.md.inlinePatterns else None
        index = getattr(emoji, 'emoji_index', None)
        if not isinstance(index, dict):
            return False
        return shortcode in index.get('emoji', {}) or shortcode in index.get('aliases', {})

    def handleMatch(self, m, data):  # type: ignore[override]
        if self._emoji_knows(f':{m.group(1)}:'):
            return None, None, None
        name = material_icon(m.group(1))
        if name is None:
            unknown_material_icons.add(m.group(1))
            return '', m.start(0), m.end(0)
        return self.md.htmlStash.store(str(icon(name, 'sumi-icon-inline'))), m.start(0), m.end(0)


class ComponentTreeprocessor(Treeprocessor):
    """Callouts, attribute lines, fields, captions and table wrappers."""

    def __init__(self, md: Markdown, ext: SumiExtension):
        super().__init__(md)
        self.ext = ext

    def run(self, root: etree.Element) -> None:
        self._walk(root)

    def _walk(self, parent: etree.Element) -> None:
        children = list(parent)
        k = 0
        while k < len(children):
            el = children[k]
            if el.tag == 'p' and len(el) == 0 and el.text and k > 0:
                attrs = match_attr_line(el.text)
                if attrs is not None:
                    prev = children[k - 1]
                    replacement = self._apply(parent, prev, attrs)
                    parent.remove(el)
                    children.pop(k)
                    if replacement is not None:
                        children[k - 1] = replacement
                    continue
            k += 1
        for el in list(parent):
            if el.tag == 'blockquote':
                self._callout(parent, el)
        for el in list(parent):
            if el.tag == 'table':
                self._wrap_table(parent, el)
        for el in parent:
            if el.tag not in ('pre', 'code'):
                self._walk(el)

    # -- attribute lines ---------------------------------------------------

    def _apply(self, parent: etree.Element, el: etree.Element, attrs: Attrs) -> etree.Element | None:
        classes = list(attrs.classes)
        values = dict(attrs.values)
        new = None
        if el.tag == 'ol' and 'steps' in classes:
            classes[classes.index('steps')] = 'sumi-steps'
        if el.tag == 'ul' and 'cards' in classes:
            classes[classes.index('cards')] = 'sumi-cards'
            cols = values.pop('cols', None)
            if cols:
                el.set('style', f'--cols:{int(cols) if cols.isdigit() else 2}')
        if el.tag == 'ul' and 'gallery' in classes:
            classes[classes.index('gallery')] = 'sumi-gallery'
            cols = values.pop('cols', None)
            if cols:
                el.set('style', f'--cols:{int(cols) if cols.isdigit() else 3}')
        if el.tag == 'dl' and 'timeline' in classes:
            classes[classes.index('timeline')] = 'sumi-timeline'
        if el.tag == 'ul' and 'checklist' in classes:
            classes[classes.index('checklist')] = 'sumi-checklist'
        if el.tag == 'table':
            caption = values.pop('caption', None)
            if caption:
                cap = etree.Element('caption')
                cap.text = caption
                el.insert(0, cap)
            if 'fields' in classes:
                classes.remove('fields')
                new = self._fields(parent, el, values.pop('meta', None))
            for flag in ('wide', 'compact', 'striped', 'center', 'expand'):
                if flag in classes:
                    classes.remove(flag)
                    el.set('data-' + flag, '')
        if el.tag == 'p' and 'caption' in values and self._is_image_para(el):
            new = self._figure(parent, el, values.pop('caption'))
        target = new if new is not None else el
        if attrs.id:
            target.set('id', attrs.id)
        if classes:
            target.set('class', ' '.join(filter(None, [target.get('class', ''), *classes])))
        for key, value in values.items():
            if key == 'style' and target.get('style'):
                # Keep the --cols that `cols` set next to the author's own style.
                value = target.get('style') + ';' + value
            target.set(key, value)
        return new

    @staticmethod
    def _is_image_para(el: etree.Element) -> bool:
        return len(el) == 0 and bool(IMAGE_RE.match((el.text or '').strip()))

    def _figure(self, parent: etree.Element, p: etree.Element, caption: str) -> etree.Element:
        fig = etree.Element('figure', {'class': 'sumi-figure'})
        fig.text = p.text.strip()
        cap = etree.SubElement(fig, 'figcaption')
        cap.text = caption
        idx = list(parent).index(p)
        parent.remove(p)
        parent.insert(idx, fig)
        return fig

    def _fields(self, parent: etree.Element, table: etree.Element, meta: str | None) -> etree.Element:
        head = table.find('thead')
        body = table.find('tbody')
        names = [(th.text or '').strip() for th in head.iter('th')] if head is not None else []
        lower = [n.lower() for n in names]
        if meta:
            meta_cols = {i for i, n in enumerate(lower) if n in meta.lower().split()}
        else:
            meta_cols = {i for i, n in enumerate(lower) if n in ('type', 'default', 'required', '类型', '默认值', '必填')}
        meta_cols.discard(0)
        box = etree.Element('div', {'class': 'sumi-fields'})
        for tr in (body if body is not None else []):
            cells = list(tr)
            if not cells:
                continue
            item = etree.SubElement(box, 'div', {'class': 'sumi-field'})
            top = etree.SubElement(item, 'div', {'class': 'sumi-field-head'})
            name = etree.SubElement(top, 'span', {'class': 'sumi-field-name'})
            self._move(cells[0], name)
            desc = etree.Element('div', {'class': 'sumi-field-body'})
            for i, cell in enumerate(cells[1:], start=1):
                label = lower[i] if i < len(lower) else ''
                text = (cell.text or '').strip()
                if i in meta_cols:
                    if not text and len(cell) == 0:
                        continue
                    if label in ('required', '必填'):
                        if text.lower() in ('yes', 'true', 'y', '✓', '✔', '是', 'required'):
                            chip = etree.SubElement(top, 'span', {'class': 'sumi-chip sumi-chip--required'})
                            chip.text = names[i] if label != 'required' else 'required'
                        continue
                    chip = etree.SubElement(top, 'span', {'class': 'sumi-chip', 'data-key': label})
                    if label not in ('type', '类型'):
                        k = etree.SubElement(chip, 'span', {'class': 'sumi-chip-key'})
                        k.text = names[i] + ' '
                    holder = etree.SubElement(chip, 'span')
                    self._move(cell, holder)
                else:
                    holder = etree.SubElement(desc, 'div')
                    self._move(cell, holder)
            if len(desc):
                item.append(desc)
        idx = list(parent).index(table)
        parent.remove(table)
        parent.insert(idx, box)
        return box

    @staticmethod
    def _move(src: etree.Element, dst: etree.Element) -> None:
        dst.text = src.text
        for child in list(src):
            dst.append(child)

    def _wrap_table(self, parent: etree.Element, table: etree.Element) -> None:
        if parent.get('class', '').startswith('sumi-table'):
            return
        wrapper = etree.Element('div', {'class': 'sumi-table'})
        for flag in ('wide', 'compact', 'striped', 'center', 'expand'):
            if table.get('data-' + flag) is not None:
                wrapper.set('class', wrapper.get('class') + ' sumi-table--' + flag)
        idx = list(parent).index(table)
        parent.remove(table)
        wrapper.tail, table.tail = table.tail, None
        wrapper.append(table)
        parent.insert(idx, wrapper)

    # -- callouts ----------------------------------------------------------

    def _callout(self, parent: etree.Element, quote: etree.Element) -> None:
        if not len(quote) or quote[0].tag != 'p' or not quote[0].text or not self._marker(quote[0]):
            return
        # Python-Markdown merges blockquotes separated by a blank line: split
        # them again at every marker paragraph.
        segments: list[list[etree.Element]] = []
        for child in list(quote):
            if child.tag == 'p' and child.text and self._marker(child):
                segments.append([])
            segments[-1].append(child)
        idx = list(parent).index(quote)
        tail = quote.tail
        parent.remove(quote)
        boxes = [self._build_callout(seg) for seg in segments]
        for n, box in enumerate(boxes):
            parent.insert(idx + n, box)
        boxes[-1].tail = tail

    @staticmethod
    def _marker(p: etree.Element) -> re.Match[str] | None:
        m = CALLOUT_RE.match(p.text or '')
        return m if m and m.group('type').lower() in CALLOUT_ICONS else None

    def _build_callout(self, seg: list[etree.Element]) -> etree.Element:
        first = seg[0]
        m = self._marker(first)
        assert m is not None
        kind = m.group('type').lower()
        fold = m.group('fold')
        title = m.group('title').strip()
        labels = CALLOUT_LABELS.get(self.ext.getConfig('language')[:2], CALLOUT_LABELS['en'])
        family = CALLOUT_FAMILY.get(kind, 'note')
        cls = f'sumi-callout sumi-callout--{family}'
        if family != kind:
            cls += f' sumi-callout--{kind}'
        first.text = first.text[m.end():]
        if not first.text.strip() and len(first) == 0:
            seg = seg[1:]
        if fold:
            box = etree.Element('details', {'class': cls})
            if fold == '+':
                box.set('open', '')
            head = etree.SubElement(box, 'summary', {'class': 'sumi-callout-title'})
        else:
            box = etree.Element('div', {'class': cls, 'role': 'note'})
            head = etree.SubElement(box, 'p', {'class': 'sumi-callout-title'})
        head.text = self.md.htmlStash.store(str(icon(CALLOUT_ICONS[kind])))
        label = etree.SubElement(head, 'span')
        label.text = title or labels.get(kind, kind.title())
        content = etree.SubElement(box, 'div', {'class': 'sumi-callout-body'})
        for child in seg:
            content.append(child)
        return box


_HEADINGS = ('h1', 'h2', 'h3', 'h4', 'h5', 'h6')
_DATE_RE = re.compile(r'^(\d{4})-(\d{2})-(\d{2})$')


def _update_date(text: str, language: str) -> str | None:
    m = _DATE_RE.match(text)
    if not m:
        return None
    try:
        d = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None
    return format_date(d.year, d.month, d.day, language)


class UpdateTreeprocessor(Treeprocessor):
    """`{.update date="…" tags="…"}` headings: a date and tag line under the heading.

    Runs after `attr_list`, so the attributes may sit on a line of their own
    under the heading or at the end of the heading itself. The heading keeps
    its text and anchor, so the table of contents and search are unchanged.
    """

    def __init__(self, md: Markdown, ext: SumiExtension):
        super().__init__(md)
        self.ext = ext

    def run(self, root: etree.Element) -> None:
        for parent in root.iter():
            for k, el in reversed(list(enumerate(parent))):
                if el.tag in _HEADINGS and 'update' in (el.get('class') or '').split():
                    meta = self._meta(el)
                    if meta is not None:
                        parent.insert(k + 1, meta)

    def _meta(self, h: etree.Element) -> etree.Element | None:
        classes = ['sumi-update' if c == 'update' else c for c in h.get('class', '').split()]
        h.set('class', ' '.join(classes))
        date, tags = h.attrib.pop('date', None), h.attrib.pop('tags', None)
        meta = etree.Element('p', {'class': 'sumi-update-meta'})
        last = None
        if date:
            label = _update_date(date.strip(), self.ext.getConfig('language'))
            if label:
                last = etree.SubElement(meta, 'time', {'datetime': date.strip()})
                last.text = label
            else:
                log.warning("Sumi: update date '%s' under '%s' is not a YYYY-MM-DD date; it is left out.",
                            date, ''.join(h.itertext()).strip())
        for tag in (t.strip() for t in (tags or '').split(',')):
            if not tag:
                continue
            if last is not None:
                last.tail = ' '
            last = etree.SubElement(meta, 'span', {'class': 'sumi-update-tag'})
            last.text = tag
        meta.tail = '\n'
        return meta if len(meta) else None


_TAG_RE = re.compile(r'<[^>]*>')
_SLUG_DROP_RE = re.compile(r'[^\w\s.-]', re.UNICODE)
_SLUG_SPACE_RE = re.compile(r'[\s-]+', re.UNICODE)


def field_slug(text: str) -> str:
    """`site_url` → `site_url`, `--dev-addr` → `dev-addr`, `theme.palette` → `theme.palette`.

    Underscores and dots stay, so the anchor reads like the option it names."""
    slug = _SLUG_DROP_RE.sub('', text.strip().lower())
    return _SLUG_SPACE_RE.sub('-', slug).strip('-._')


class FieldAnchorTreeprocessor(Treeprocessor):
    """Give every `{.fields}` entry an anchor and a permalink.

    Runs after `toc`, so headings keep the ids they always had and a field
    whose name repeats a heading's gets a suffix instead. An id written on
    the name cell (`` `strict`{#strict} ``) moves to the entry and wins.
    """

    def __init__(self, md: Markdown, ext: SumiExtension):
        super().__init__(md)
        self.ext = ext

    def run(self, root: etree.Element) -> None:
        fields = [el for el in root.iter('div') if el.get('class') == 'sumi-field']
        if not fields:
            return
        used = {el.get('id') for el in root.iter() if el.get('id')}
        label = translator(self.ext.getConfig('language'))('field_link')
        for item in fields:
            if item.get('id'):
                continue
            head = item.find('div[@class="sumi-field-head"]')
            name = head.find('span[@class="sumi-field-name"]') if head is not None else None
            if name is None:
                continue
            own = next((el for el in name.iter() if el is not name and el.get('id')), None)
            if own is not None:
                fid = own.attrib.pop('id')
            else:
                base = field_slug(self.name_text(name)) or 'field'
                fid, n = base, 1
                while fid in used:
                    n += 1
                    fid = f'{base}-{n}'
            used.add(fid)
            item.set('id', fid)
            # Drawn by CSS, so the page text (and search) gains no stray "#".
            link = etree.Element('a', {'class': 'sumi-field-link', 'href': '#' + fid, 'aria-label': label})
            head.append(link)

    def name_text(self, name: etree.Element) -> str:
        """The option itself, not the words around it: `site_url` *(deprecated)*.

        Extensions such as `pymdownx.inlinehilite` stash inline code as raw
        HTML, so the cell holds a placeholder (`wzxhzdk:0`) until the page is
        serialised: read the stashed HTML instead, or the anchor would be built
        from a counter that shifts whenever the page changes."""
        first = name[0] if len(name) and name[0].tag == 'code' and not (name.text or '').strip() else name
        return self.unstash(''.join(first.itertext()))

    def stashed(self, m: re.Match[str]) -> str:
        blocks = self.md.htmlStash.rawHtmlBlocks
        i = int(m.group(1))
        if i >= len(blocks):
            return ''
        block = blocks[i]
        return block if isinstance(block, str) else etree.tostring(block, encoding='unicode')

    def unstash(self, text: str) -> str:
        # Inline code holds its text escaped (`a&amp;b`), stashed or not.
        return unescape(HTML_PLACEHOLDER_RE.sub(lambda m: _TAG_RE.sub('', self.stashed(m)), text))


VIDEO_RE = re.compile(r'\.(mp4|m4v|webm|ogv|mov)$', re.I)
_VIDEO_FLAGS = ('autoplay', 'loop', 'muted', 'controls')


class ImageTreeprocessor(Treeprocessor):
    """Lazy-load content images once inline images exist."""

    def run(self, root: etree.Element) -> None:
        for img in list(root.iter('img')):
            img.set('loading', img.get('loading', 'lazy'))
            img.set('decoding', img.get('decoding', 'async'))
            poster = img.get('poster')
            if poster and VIDEO_RE.search(img.get('src', '').split('#', 1)[0].split('?', 1)[0]):
                # A video's poster is a path in docs/ too: let MkDocs resolve
                # it like an image, then VideoTreeprocessor takes it back.
                etree.SubElement(img, 'img', {'src': poster, 'class': 'sumi-poster'})


class VideoTreeprocessor(Treeprocessor):
    """`![Demo](demo.mp4)` becomes a native, lazily loaded video player.

    Runs after MkDocs has rewritten the image's path for the page, so the
    file resolves exactly as an image would. The alt text names the video
    and is the link shown where video can't play; `{.autoplay}` makes a
    silent loop, like an animated GIF; `{poster="…"}` sets the still frame.
    """

    def run(self, root: etree.Element) -> None:
        for parent in list(root.iter()):
            if parent.tag == 'img':
                continue
            for k, img in enumerate(list(parent)):
                if img.tag != 'img':
                    continue
                src = img.get('src', '')
                path = src.split('#', 1)[0].split('?', 1)[0]
                m = VIDEO_RE.search(path)
                if not m:
                    continue
                parent.remove(img)
                parent.insert(k, self._video(img, src))

    @staticmethod
    def _video(img: etree.Element, src: str) -> etree.Element:
        classes = (img.get('class') or '').split()
        flags = {f for f in _VIDEO_FLAGS if f in classes or img.get(f) is not None}
        classes = [c for c in classes if c not in _VIDEO_FLAGS]
        alt = img.get('alt') or ''
        # `src` on the element itself, not a <source>: older Markdown serializers
        # don't know <source> is a void element and would write `</source>`.
        attrs = {'class': ' '.join(['sumi-video', *classes]), 'src': src, 'preload': 'none', 'playsinline': ''}
        if 'autoplay' in flags:
            # Like an animated GIF: silent, looping, started when it scrolls into view.
            attrs.update({'muted': '', 'loop': '', 'data-autoplay': ''})
            if 'controls' in flags:
                attrs['controls'] = ''
        else:
            attrs['controls'] = ''
            if 'loop' in flags:
                attrs['loop'] = ''
            if 'muted' in flags:
                attrs['muted'] = ''
        if alt:
            attrs['aria-label'] = alt
        if img.get('title'):
            attrs['title'] = img.get('title')
        for key in ('id', 'width', 'height', 'poster', 'style'):
            if img.get(key):
                attrs[key] = img.get(key)
        resolved = img.find("img[@class='sumi-poster']")
        if resolved is not None:
            attrs['poster'] = resolved.get('src', attrs.get('poster', ''))
        video = etree.Element('video', attrs)
        video.tail = img.tail
        fallback = etree.SubElement(video, 'a', {'href': src})
        fallback.text = alt or src.rsplit('/', 1)[-1]
        return video


class SumiExtension(Extension):
    def __init__(self, **kwargs: Any):
        self.config = {
            'language': ['en', 'Language used for default callout titles.'],
            'math': [True, 'Enable `$…$` and `$$…$$` math.'],
            'mermaid': [True, 'Render ```mermaid fences as diagrams.'],
            'echarts': [True, 'Render ```echarts fences (YAML or JSON options) as charts.'],
            'markmap': [True, 'Render ```markmap fences (Markdown outlines) as mind maps.'],
            'keys': [True, 'Enable `++Ctrl+K++` key chords.'],
            'icons': [True, 'Enable `:lucide-name:` inline icons.'],
        }
        super().__init__(**kwargs)
        self.tab_groups = 0
        self.page_features: set[str] = set()

    def reset(self) -> None:
        self.tab_groups = 0
        self.page_features = set()

    def extendMarkdown(self, md: Markdown) -> None:
        md.registerExtension(self)
        self.reset()
        md.preprocessors.register(FencePreprocessor(md, self), 'sumi_fences', 26)
        md.preprocessors.register(BlockPreprocessor(md, self), 'sumi_blocks', 24)
        # After the raw HTML (30) is back in place, so the highlighted code is there to split.
        md.postprocessors.register(LineMarkPostprocessor(md), 'sumi_line_marks', 5)
        names = {type(e).__module__ for e in md.registeredExtensions}
        if self.getConfig('math') and 'pymdownx.arithmatex' not in names:
            md.inlinePatterns.register(
                MathInline(r'(?<![\\$\w])\$(?![\s$])((?:\\\$|[^$\n])+?)(?<![\s\\])\$(?![\w$])', md, self),
                'sumi_math', 185)
        if self.getConfig('keys') and 'pymdownx.keys' not in names:
            md.inlinePatterns.register(KeysInline(r'\+\+([^+\s][^\n]*?[^+\s]|[^+\s])\+\+', md), 'sumi_keys', 186)
        if self.getConfig('icons'):
            md.inlinePatterns.register(IconInline(r':((?:lucide|brand)-[a-z0-9-]+):', md), 'sumi_icons', 184)
            md.inlinePatterns.register(MaterialIconInline(
                r':((?:material|octicons|fontawesome-(?:brands|solid|regular)|simple)-[a-z0-9-]+):'
                r'(?:\{[^}\n]*\})?', md), 'sumi_material_icons', 76)
        md.treeprocessors.register(ComponentTreeprocessor(md, self), 'sumi_components', 25)
        # After attr_list (8), before toc (5).
        md.treeprocessors.register(UpdateTreeprocessor(md, self), 'sumi_updates', 7)
        # After toc (5): headings keep their ids.
        md.treeprocessors.register(FieldAnchorTreeprocessor(md, self), 'sumi_field_anchors', 4)
        md.treeprocessors.register(ImageTreeprocessor(md), 'sumi_images', 1)
        # After MkDocs rewrites image paths for the page (0).
        md.treeprocessors.register(VideoTreeprocessor(md), 'sumi_videos', -1)


def makeExtension(**kwargs: Any) -> SumiExtension:
    return SumiExtension(**kwargs)
