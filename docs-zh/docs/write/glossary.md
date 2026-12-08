---
description: 在原地解释缩写和术语，整个站点共用一个术语表文件。
status: new
---

# 缩写与术语表 {#abbreviations-and-glossary}

缩写只需定义一次，页面上每一处用到它的地方都会加上下划线。读者用鼠标指向、用键盘切到或在手机上轻点，就能看到它的意思。正文可以写得简短，也没人需要另外去查这个词。

## 缩写 {#abbreviations}

在页面任意位置单独写一行 `*[术语]: 含义`。这一行本身不会显示出来。

```markdown
这个站点是纯 HTML，每次推送后由 CI 重新构建。

*[HTML]: 超文本标记语言（HyperText Markup Language）
*[CI]: 持续集成：每次改动在合并前都会自动构建和测试。
```

这个站点是纯 HTML，每次推送后由 CI 重新构建。

*[HTML]: 超文本标记语言（HyperText Markup Language）
*[CI]: 持续集成：每次改动在合并前都会自动构建和测试。

含义显示在词语上方的一张小卡片里：鼠标悬停、键盘聚焦时会出现，手机上轻点也会出现，而浏览器自带的提示在手机上从来不会显示。点别处或按 <kbd>Esc</kbd> 即可关闭。术语按整词匹配，区分大小写。

## 全站术语表 {#glossary}

把整个文档都会用到的术语放进一个文件，再把它相对于 `mkdocs.yml` 的路径写进插件的 `glossary` 选项：

```yaml title="mkdocs.yml"
plugins:
  - sumi:
      glossary: includes/glossary.md
```

```markdown title="includes/glossary.md"
*[API]: 应用程序编程接口
*[CLI]: 命令行界面
*[SSO]: 单点登录
```

这样每个页面都认识这些术语。页面仍然可以定义自己的术语，或给某个术语换一个含义。这个文件最好放在 `docs/` 之外；如果放在里面，Sumi 也不会把它当成一个页面发布。文件改动后 `mkdocs serve` 会自动重新构建。

> [!NOTE] 从 Material 迁移
> Material 站点通常用 `pymdownx.snippets` 的 `auto_append` 来添加术语表，这种写法照样可用。`glossary` 选项做的是同一件事，不需要额外的扩展，而且页面的 **复制为 Markdown** 内容里不会混进术语表的那些行。

## 参考 {#reference}

| 写法 | 输出 |
| --- | --- |
| `*[术语]: 含义` | 页面上每一处该术语都包上 `<abbr title="含义">术语</abbr>` |
| 插件选项 `glossary:` | 一个文件里的术语在每个页面都生效 |

`abbr` 扩展由 Sumi 插件自动启用，不需要写进 `markdown_extensions`。
