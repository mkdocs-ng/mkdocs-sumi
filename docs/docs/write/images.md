---
description: Images, figures with captions, zoom, images for light and dark mode, and video.
---

# Images and video

Images use standard Markdown. Paths are relative to the page, so the image works in your editor, on GitHub and on the site.

```markdown
![The Sumi mark](../../assets/sumi-mark.svg)
```

## Figures

Add `{caption="…"}` on the line after an image to turn it into a figure:

```markdown
![The Sumi mark](../../assets/sumi-mark.svg)
{caption="The Sumi mark: an ink stroke and a vermilion seal."}
```

![The Sumi mark](../../assets/sumi-mark.svg)
{caption="The Sumi mark: an ink stroke and a vermilion seal."}

## Zoom

Click an image in the content to view it full-screen; press <kbd>Esc</kbd> or click again to close. Images inside links and cards are not zoomable. To opt an image out, give it the `no-zoom` class:

```markdown
![Diagram](flow.png){.no-zoom}
```

## Light and dark variants

Append `#only-light` or `#only-dark` to an image URL to show it in one colour scheme only:

```markdown
![Architecture](arch-light.png#only-light)
![Architecture](arch-dark.png#only-dark)
```

## Size and placement

With `attr_list`, set the width or float an image:

```markdown
![Logo](logo.png){width="120"}
![Screenshot](shot.png){.left width="320"}
```

> [!NOTE]
> Images are lazy-loaded. Give large images explicit `width` and `height` attributes to avoid layout shift.

## Video

Point the image syntax at a video file (`.mp4`, `.webm`, `.m4v`, `.ogv` or `.mov`) and it becomes the browser's own video player. No HTML, no plugin:

```markdown
![Searching for site_url lands on the option](../../assets/video/field-search.mp4){poster="../../assets/video/field-search.jpg"}
{caption="Search lands on the option itself."}
```

![Searching for site_url lands on the option](../../assets/video/field-search.mp4){poster="../../assets/video/field-search.jpg"}
{caption="Search lands on the option itself."}

Nothing is downloaded until the video comes near the screen, and then only enough to show its first frame. The alt text names the video for screen readers and becomes a download link where video can't play. `caption`, `width` and `.left`/`.right` work as they do for images.

For a short, silent demo that plays like an animated GIF, add `.autoplay`: it loops without sound while it is on screen and pauses when it scrolls away. Readers who ask their system for reduced motion get a paused video with controls instead.

```markdown
![Opening the command palette](palette.mp4){.autoplay}
![Release walkthrough](walkthrough.mp4){poster="walkthrough.jpg"}
```

| Attribute | Effect |
| --- | --- |
| `.autoplay` | Silent loop while on screen, no controls. Add `.controls` to keep them. |
| `.loop`, `.muted` | Loop, or start without sound. |
| `poster="…"` | The image shown before the video plays. |
| `width="…"`, `height="…"` | The player's size. |
{.compact}

## Reference

| What | Details |
| --- | --- |
| Output | `<img loading="lazy">`, or `<figure class="sumi-figure">` with a `<figcaption>` when `caption` is set. A video file becomes `<video preload="none">` with a `<source>`. |
| Without Sumi | A normal image. `#only-light` and `#only-dark` images both show. A video shows as a broken image. |
| JavaScript | Only for zoom, and to load videos as they come near the screen. |
| Limits | Zoom shows the image at its own size; it does not load a larger file. |
{.compact}
