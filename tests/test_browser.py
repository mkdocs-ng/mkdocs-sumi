"""Browser tests against the built documentation site.

Run with `pytest tests/test_browser.py` after `pip install playwright` and
`playwright install chromium`. Skipped when Playwright is not installed.
Set SUMI_CHROMIUM to use an existing Chromium binary.
"""

from __future__ import annotations

import functools
import http.server
import os
import re
import threading
from pathlib import Path

import pytest

sync_api = pytest.importorskip('playwright.sync_api')

from mkdocs.commands import build  # noqa: E402
from mkdocs.config import load_config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
pytest.importorskip('mkdocs.contrib.llms_txt', reason='the docs site needs MkDocs NG 1.9')
pytest.importorskip('mkdocs.languages', reason='the docs site needs MkDocs NG 1.11')


@pytest.fixture(scope='module')
def base_url(tmp_path_factory):
    site = tmp_path_factory.mktemp('site')
    cfg = load_config(str(ROOT / 'mkdocs.yml'), site_dir=str(site))
    build.build(cfg)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_address[1]}/', site
    server.shutdown()


@pytest.fixture(scope='module')
def browser():
    with sync_api.sync_playwright() as p:
        exe = os.environ.get('SUMI_CHROMIUM')
        b = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser):
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
    pg = ctx.new_page()
    pg.errors = []
    pg.on('pageerror', lambda e: pg.errors.append(str(e)))
    pg.on('console', lambda m: m.type == 'error' and pg.errors.append(m.text))
    yield pg
    ctx.close()


def test_every_page_loads_without_errors(base_url, page):
    url, site = base_url
    pages = sorted(p.relative_to(site).parent.as_posix() for p in site.rglob('index.html'))
    assert len(pages) > 30
    for rel in pages:
        page.goto(url + ('' if rel == '.' else rel + '/'), wait_until='networkidle')
        assert page.errors == [], f'{rel}: {page.errors}'


def test_palette_searches_cjk_and_runs_commands(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/', wait_until='networkidle')
    page.keyboard.press('Control+k')
    dialog = page.locator('.sumi-palette')
    sync_api.expect(dialog).to_be_visible()
    page.keyboard.type('安装')
    sync_api.expect(page.locator('.sumi-palette-item').first).to_contain_text('Search')
    page.keyboard.press('Escape')
    sync_api.expect(dialog).to_be_hidden()
    theme = page.evaluate('document.documentElement.dataset.theme')
    page.keyboard.press('Control+k')
    sync_api.expect(dialog).to_be_visible()
    page.keyboard.type('>dark')
    sync_api.expect(page.locator('.sumi-palette-item')).to_have_count(1)
    page.evaluate("document.addEventListener('sumi:theme', e => { window.sumiTheme = e.detail.theme; })")
    page.keyboard.press('Enter')
    new = page.evaluate('document.documentElement.dataset.theme')
    assert new != theme
    # Plugins can follow the switch through the event or Material's attribute.
    assert page.evaluate('window.sumiTheme') == new
    scheme = page.evaluate('document.documentElement.dataset.mdColorScheme')
    assert scheme == ('slate' if new == 'dark' else 'default')


def test_palette_highlights_without_breaking_the_markup(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/', wait_until='networkidle')
    page.keyboard.press('Control+k')
    # "t" and "q" sit inside "&quot;", and "mark" inside the <mark> of an earlier term.
    page.keyboard.type('a t q mark')
    results = page.locator('.sumi-palette-results')
    sync_api.expect(page.locator('.sumi-palette-item').first).to_be_visible()
    text = results.inner_text()
    for broken in ('&quot;', '&amp;', '&lt;', 'mark>'):
        assert broken not in text
    assert page.locator('.sumi-palette-results mark mark').count() == 0


def test_palette_matches_words_and_fixes_typos(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/', wait_until='networkidle')
    page.keyboard.press('Control+k')
    page.keyboard.type('port')
    sync_api.expect(page.locator('.sumi-palette-item').first).to_be_visible()
    # A short word matches at the start of a word only: never the "port" of "support".
    before = page.eval_on_selector_all(
        '.sumi-palette-results mark',
        "els => els.map(m => (m.previousSibling && m.previousSibling.textContent || ' ').slice(-1))")
    assert before and all(not c.isalnum() for c in before)
    page.keyboard.press('Escape')
    page.keyboard.press('Control+k')
    page.keyboard.type('mermiad')
    sync_api.expect(page.locator('.sumi-palette-results mark').first).to_have_text(re.compile('^mermaid$', re.I))


def test_search_lands_on_a_field(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/start/install/')
    page.keyboard.press('/')
    page.keyboard.type('site_url')
    first = page.locator('.sumi-palette-item').first
    first.wait_for()
    assert 'site_url' in first.inner_text() and 'Fields' in first.inner_text()
    with page.expect_navigation():
        page.keyboard.press('Enter')
    assert page.url.endswith('docs/write/fields/#site_url')
    assert page.evaluate("document.querySelector(':target').classList.contains('sumi-field')")
    assert not page.errors


def test_search_runs_in_a_worker(base_url, page):
    """The index is read and searched off the page's own thread, and Enter waits for the answer."""
    url, _ = base_url
    page.goto(url + 'docs/start/install/', wait_until='networkidle')
    assert page.workers == []
    page.keyboard.press('/')
    page.keyboard.type('callout')
    sync_api.expect(page.locator('.sumi-palette-snippet').first).to_be_visible()
    assert len(page.workers) == 1 and page.workers[0].url.endswith('assets/js/sumi.js')
    # Typed and entered in one go: the result opened is the one for what was typed.
    with page.expect_navigation():
        page.evaluate("""() => {
            const input = document.querySelector('.sumi-palette input');
            input.value = 'site_url';
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
        }""")
    assert page.url.endswith('docs/write/fields/#site_url')
    assert not page.errors


def test_keys_pressed_before_the_answer_act_on_it(base_url, page):
    """Type, arrow down and Enter in one go: the second result for what was typed opens, as when done slowly."""
    url, _ = base_url
    page.goto(url + 'docs/start/install/', wait_until='networkidle')
    page.keyboard.press('/')
    page.keyboard.type('callout')
    sync_api.expect(page.locator('.sumi-palette-snippet').first).to_be_visible()
    page.locator('.sumi-palette input').fill('site_url')
    sync_api.expect(page.locator('.sumi-palette-item').first).to_contain_text('site_url')
    page.keyboard.press('ArrowDown')
    with page.expect_navigation():
        page.keyboard.press('Enter')
    second = page.url
    assert not second.endswith('docs/write/fields/#site_url')

    page.goto(url + 'docs/start/install/', wait_until='networkidle')
    page.keyboard.press('/')
    page.keyboard.type('callout')
    sync_api.expect(page.locator('.sumi-palette-snippet').first).to_be_visible()
    with page.expect_navigation():
        page.evaluate("""() => {
            const input = document.querySelector('.sumi-palette input');
            const key = k => input.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true }));
            input.value = 'site_url';
            input.dispatchEvent(new Event('input', { bubbles: true }));
            key('ArrowDown'); key('ArrowDown'); key('ArrowUp'); key('Enter');
        }""")
    assert page.url == second
    assert not page.errors


@pytest.mark.parametrize('blocked', ['no Worker', 'Content-Security-Policy'])
def test_search_works_where_a_worker_cannot_start(base_url, page, blocked):
    url, _ = base_url
    if blocked == 'no Worker':
        page.add_init_script('delete window.Worker')
    else:
        def with_policy(route):
            response = route.fetch()
            route.fulfill(response=response, headers={**response.headers, 'content-security-policy': "worker-src 'none'"})

        page.route('**/docs/', with_policy)
    page.goto(url + 'docs/', wait_until='networkidle')
    page.keyboard.press('Control+k')
    page.keyboard.type('mermiad')
    sync_api.expect(page.locator('.sumi-palette-results mark').first).to_have_text(re.compile('^mermaid$', re.I))
    sync_api.expect(page.locator('.sumi-palette-snippet').first).to_be_visible()
    assert page.workers == []


@pytest.mark.parametrize('path, lang', [('docs/', 'en'), ('zh/docs/', 'zh')])
def test_search_word_list_never_changes_the_results(base_url, page, path, lang):
    """A search looks up which entries can match before it reads them; reading every entry gives the same answer."""
    url, _ = base_url
    page.goto(url + path)
    got = page.evaluate(r"""async lang => {
        const worker = new Worker(document.querySelector('script[src$="sumi.js"]').src);
        const index = new URL(window.sumi.search, location.href).href;
        let answer = null;
        worker.onmessage = e => answer(e.data);
        const say = m => new Promise(resolve => { answer = resolve; worker.postMessage(m); });
        const ready = await say({ type: 'load', url: index, lang });
        const docs = (await (await fetch(index)).json()).docs;
        const text = docs.map(d => d.title + ' ' + d.text.replace(/<[^>]*>/g, ' ')).join(' ').toLowerCase();
        const words = [...new Set(text.split(/\s+/))].filter(Boolean);
        const han = text.match(/[\u4e00-\u9fff]{2,}/g) || [];
        const queries = ['how to install', 'the', 'site_url', 'c++', '--strict', 'mkdocs.yml', '"', '->', '10', 'é'];
        for (let i = 0; i < words.length; i += 5) {
            const w = words[i], other = words[(i * 31 + 7) % words.length];
            queries.push(w, w.slice(0, 1 + i % 6), w.slice(1, 3 + i % 5) || w, w + ' ' + other, w.slice(0, 2) + w.slice(3));
        }
        for (let i = 0; i < han.length; i += 9) {
            const w = han[i], other = han[(i * 13 + 5) % han.length];
            queries.push(w.slice(0, 6), w.slice(i % 3, i % 3 + 2), w.slice(0, 3) + other.slice(0, 3), 'mkdocs ' + w.slice(0, 2));
        }
        // A word that matches nothing is looked up for its spelling, which finishes the word list first.
        await say({ type: 'query', id: 0, q: 'qqqqzzzz' });
        const different = [];
        let found = 0;
        for (const q of queries) {
            const a = await say({ type: 'query', id: 1, q });
            const b = await say({ type: 'query', id: 2, q, all: true });
            if (a.items.length) found++;
            if (JSON.stringify(a.items) !== JSON.stringify(b.items)) different.push(q);
        }
        worker.terminate();
        return { entries: ready.count, queries: queries.length, found, different };
    }""", lang)
    assert got['entries'] > 300 and got['queries'] > 1000 and got['found'] > got['queries'] / 2
    assert got['different'] == []


def test_search_ranks_words_found_together_first(tmp_path, page):
    """Among more matches than the palette shows, the page with the words side by side is still the first."""
    docs = tmp_path / 'docs'
    docs.mkdir()
    (docs / 'index.md').write_text('# Home\n', encoding='utf-8')
    for i in range(60):
        (docs / f'p{i:02}.md').write_text(
            f'# Topic {i}\n\nThe cache is warm. Nothing else here is about a timeout.\n\n连接很多。这里没有超时。\n', encoding='utf-8')
    (docs / 'p45.md').write_text('# Topic 45\n\nSet the cache timeout here.\n\n这里说连接池超时。\n', encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text('site_name: Test\ntheme: sumi\nplugins: [search, sumi]\n', encoding='utf-8')
    site = tmp_path / 'site'
    build.build(load_config(str(tmp_path / 'mkdocs.yml'), site_dir=str(site)))
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        page.goto(f'http://127.0.0.1:{server.server_address[1]}/', wait_until='networkidle')
        page.keyboard.press('Control+k')
        for query in ('cache timeout', '连接池超时'):
            page.locator('.sumi-palette input').fill(query)
            sync_api.expect(page.locator('.sumi-palette-snippet mark').first).to_be_visible()
            sync_api.expect(page.locator('.sumi-palette-item').first).to_contain_text('Topic 45')
            assert page.locator('.sumi-palette-item .sumi-palette-snippet').count() == 40
        assert page.errors == []
    finally:
        server.shutdown()


def test_reading_width_and_collapse_all(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(viewport={'width': 1680, 'height': 1000})
    pg = ctx.new_page()
    pg.goto(url + 'docs/write/callouts/')
    width = "Math.round(document.querySelector('.sumi-article').getBoundingClientRect().width)"
    standard = pg.evaluate(width)
    pg.keyboard.press('=')
    assert pg.evaluate('document.documentElement.dataset.width') == 'wide'
    assert pg.evaluate(width) > standard
    pg.reload()
    assert pg.evaluate('document.documentElement.dataset.width') == 'wide'
    pg.keyboard.press('-')
    assert pg.evaluate(width) == standard
    opened = "[...document.querySelectorAll('.sumi-prose details')].filter(d => d.open).length"
    pg.keyboard.press('o')
    assert pg.evaluate(opened) == pg.evaluate("document.querySelectorAll('.sumi-prose details').length") > 0
    pg.keyboard.press('o')
    assert pg.evaluate(opened) == 0
    # From the page menu: one click moves to the next width and closes the
    # menu, so the reflowed page does not leave the menu under the pointer.
    menu = pg.locator('.sumi-actions-menu').first
    menu.locator('> button').click()
    menu.locator('[data-sumi-width]').click()
    assert pg.evaluate('document.documentElement.dataset.width') == 'wide'
    assert 'is-open' not in (menu.get_attribute('class') or '')
    assert pg.evaluate(width) > standard
    ctx.close()


def test_video_loads_only_near_the_screen(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/images/')
    video = page.locator('video.sumi-video').first
    assert video.get_attribute('preload') == 'none'
    video.scroll_into_view_if_needed()
    page.wait_for_function("document.querySelector('video.sumi-video').preload === 'metadata'")
    assert not page.errors


def test_tabs_sync_and_persist(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/tabs/', wait_until='networkidle')
    page.locator('.sumi-tablist [role=tab]', has_text='Windows').first.click()
    active = page.locator('.sumi-tabs .sumi-tab.is-active .sumi-tab-label').all_inner_texts()
    assert active[:2] == ['Windows', 'Windows']
    page.goto(url + 'docs/start/install/', wait_until='networkidle')
    page.goto(url + 'docs/write/tabs/', wait_until='networkidle')
    assert page.locator('.sumi-tabs .sumi-tab.is-active').first.get_attribute('data-label') == 'Windows'


def test_mermaid_and_math_render(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/diagrams/', wait_until='networkidle')
    sync_api.expect(page.locator('.sumi-diagram svg').first).to_be_visible()
    page.goto(url + 'docs/write/math/', wait_until='networkidle')
    sync_api.expect(page.locator('.katex').first).to_be_visible()


def test_charts_and_mind_maps_render(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/charts/', wait_until='networkidle')
    chart = page.locator('.sumi-chart').first
    chart.scroll_into_view_if_needed()
    sync_api.expect(chart.locator('.sumi-chart-canvas svg')).to_be_visible()
    mm = page.locator('.sumi-markmap').first
    mm.scroll_into_view_if_needed()
    sync_api.expect(mm.locator('svg.sumi-markmap-svg g.markmap-node').first).to_be_attached()
    sync_api.expect(mm.locator('.sumi-markmap-outline')).to_be_hidden()


def test_copy_as_markdown(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(permissions=['clipboard-read', 'clipboard-write'])
    page = ctx.new_page()
    page.goto(url + 'docs/write/steps/', wait_until='networkidle')
    page.get_by_role('button', name='Copy as Markdown').click()
    page.wait_for_timeout(500)
    assert '{.steps}' in page.evaluate('navigator.clipboard.readText()')
    ctx.close()


def test_copy_with_formatting(base_url, browser):
    """Inline-styled HTML in the light palette, even in dark mode: no classes, code layout kept, diagrams as images."""
    url, _ = base_url
    ctx = browser.new_context(color_scheme='dark', permissions=['clipboard-read', 'clipboard-write'])
    page = ctx.new_page()
    page.goto(url + 'docs/write/diagrams/', wait_until='networkidle')
    page.locator('.sumi-actions-menu > button').click()
    page.get_by_role('menuitem', name='Copy with formatting').click()
    sync_api.expect(page.locator('.sumi-toast')).to_have_text('Copied')
    html, text = page.evaluate("""async () => {
      const [item] = await navigator.clipboard.read();
      return [await (await item.getType('text/html')).text(), await (await item.getType('text/plain')).text()];
    }""")
    assert not re.search(r'<[^>]+\sclass=', html)
    assert 'style="' in html and '#1d1c1a' in html
    assert '#10100f' not in html and '#141413' not in html
    assert '&nbsp;' in html and '<br>' in html
    assert 'src="data:image/png' in html
    assert '>Diagrams<' not in html and 'Permanent link' not in html
    assert 'flowchart LR' in text
    ctx.close()


def test_mobile_drawer(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    page = ctx.new_page()
    page.goto(url + 'docs/write/callouts/', wait_until='networkidle')
    sidebar = page.locator('#sumi-sidebar')
    assert not sidebar.is_visible() or sidebar.bounding_box()['x'] < 0
    page.locator('.sumi-menu-btn, [aria-controls="sumi-sidebar"]').first.click()
    page.wait_for_timeout(400)
    assert sidebar.bounding_box()['x'] >= 0
    ctx.close()


def test_mobile_drawer_fits_the_screen_and_lists_the_tabs(base_url, browser):
    url, _ = base_url
    # A short screen, so the docs nav is taller than the drawer.
    ctx = browser.new_context(viewport={'width': 320, 'height': 500})
    page = ctx.new_page()
    page.goto(url + 'docs/write/callouts/', wait_until='networkidle')
    page.locator('.sumi-menu-btn').click()
    page.wait_for_timeout(400)
    header = page.locator('.sumi-header').bounding_box()
    box = page.locator('#sumi-sidebar').bounding_box()
    # The drawer starts below the header and ends at the bottom of the screen.
    assert abs(box['y'] - (header['y'] + header['height'])) < 2
    assert abs(box['y'] + box['height'] - 500) < 2
    inner = page.locator('.sumi-sidebar-inner')
    assert inner.evaluate('e => e.scrollHeight > e.clientHeight')
    # The header tabs are hidden on small screens, so the drawer lists them.
    tabs = page.locator('.sumi-sidebar-tabs')
    assert tabs.is_visible()
    assert tabs.locator('a.is-active').inner_text() == 'Docs'
    # The menu button keeps its size next to a long site name.
    assert page.locator('.sumi-menu-btn').bounding_box()['width'] >= 35
    ctx.close()


def test_mobile_drawer_on_a_page_outside_the_tabs(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    page = ctx.new_page()
    page.goto(url + 'releases/', wait_until='networkidle')
    page.locator('.sumi-menu-btn').click()
    page.wait_for_timeout(400)
    assert page.locator('.sumi-sidebar-tabs').is_visible()
    ctx.close()


def test_bilingual_view_scrolls_both_languages_together(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/code/', wait_until='networkidle')
    page.get_by_role('button', name='Open bilingual view').click()
    dialog = page.locator('.sumi-compare')
    sync_api.expect(dialog).to_be_visible()
    left, right = page.frame_locator('.sumi-compare iframe').nth(0), page.frame_locator('.sumi-compare iframe').nth(1)
    sync_api.expect(right.locator('html.sumi-pane')).to_be_attached()
    sync_api.expect(right.locator('html')).to_have_attribute('lang', 'zh')
    # The pane shows the content only.
    sync_api.expect(left.locator('.sumi-header')).to_be_hidden()
    left.locator('#diffs').evaluate('h => h.scrollIntoView()')
    page.wait_for_timeout(400)
    top = right.locator('#diffs').evaluate('h => h.getBoundingClientRect().top')
    assert 0 <= top < 80
    page.keyboard.press('Escape')
    sync_api.expect(dialog).to_be_hidden()
    assert page.url.endswith('/docs/write/code/')
    assert not page.errors


def test_bilingual_view_lines_up_blocks_and_follows_either_side(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/tables/', wait_until='networkidle')
    page.keyboard.press('b')
    sync_api.expect(page.locator('.sumi-compare')).to_be_visible()
    frames = page.locator('.sumi-compare iframe')
    right = page.frame_locator('.sumi-compare iframe').nth(1)
    sync_api.expect(right.locator('html.sumi-pane')).to_be_attached()
    page.wait_for_timeout(500)
    # Headings and blocks match, so no "approximate" note.
    sync_api.expect(page.locator('.sumi-compare-approx')).to_be_hidden()

    def blocks(n):
        return frames.nth(n).evaluate(
            """f => [...f.contentDocument.querySelectorAll('.sumi-content > *')]
                 .filter(e => e.offsetHeight).map(e => [e.getBoundingClientRect().top, e.offsetHeight])"""
        )

    # Scroll the right side with the wheel: the left side follows it, and the
    # block at the reading line (a third of the way down) is the same block.
    box = frames.nth(1).bounding_box()
    page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
    for _ in range(12):
        page.mouse.wheel(0, 120)
        page.wait_for_timeout(50)
    page.wait_for_timeout(300)
    line = box['height'] / 3
    left, right = blocks(0), blocks(1)
    assert len(left) == len(right)
    # The two sides wrap differently, so compare how far into that block the line is.
    k = next(i for i, (top, height) in enumerate(right) if top <= line < top + height)
    assert abs((line - left[k][0]) / left[k][1] - (line - right[k][0]) / right[k][1]) < 0.1
    # Both sides reach the end together.
    for _ in range(80):
        page.mouse.wheel(0, 400)
    page.wait_for_timeout(500)
    ends = [
        frames.nth(n).evaluate(
            'f => f.contentDocument.documentElement.scrollHeight - f.contentWindow.innerHeight - f.contentWindow.scrollY'
        )
        for n in (0, 1)
    ]
    assert ends[0] < 2 and ends[1] < 2
    # Turning sync off is remembered.
    page.locator('.sumi-compare-sync input').uncheck()
    assert page.evaluate("localStorage.getItem('sumi.compare-sync')") == '0'
    assert not page.errors


def test_bilingual_view_notes_sections_that_differ(base_url, page):
    url, _ = base_url
    # The Chinese page has a section the English one lacks.
    page.goto(url + 'docs/customize/i18n/', wait_until='networkidle')
    page.keyboard.press('b')
    sync_api.expect(page.locator('.sumi-compare-approx')).to_be_visible()
    assert not page.errors


def test_wide_table_opens_full_screen(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/tables/', wait_until='networkidle')
    # The table marked {.expand} gets the button; tables that fit do not.
    buttons = page.get_by_role('button', name='Expand table')
    sync_api.expect(buttons).to_have_count(1)
    buttons.click()
    view = page.locator('.sumi-table-view')
    sync_api.expect(view).to_be_visible()
    sync_api.expect(view.locator('table th').first).to_have_text('Option')
    page.keyboard.press('Escape')
    sync_api.expect(view).to_be_hidden()
    assert not page.errors


def test_wide_table_moves_the_toc_aside(base_url, page):
    url, _ = base_url
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.goto(url + 'docs/start/migrate/', wait_until='networkidle')
    rail = page.locator('.sumi-rail')
    sync_api.expect(rail).to_be_visible()
    # The {.wide} table reaches into the table-of-contents column, so the
    # table of contents steps aside while the table is beside it.
    page.locator('.sumi-table--wide').evaluate(
        'el => window.scrollTo(0, el.getBoundingClientRect().top + scrollY - 100)'
    )
    sync_api.expect(rail).to_be_hidden()
    page.evaluate('window.scrollTo(0, 0)')
    sync_api.expect(rail).to_be_visible()
    assert not page.errors


def test_diagram_view_pans_and_zooms(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/diagrams/', wait_until='networkidle')
    fig = page.locator('.sumi-diagram').first
    sync_api.expect(fig.locator('svg').first).to_be_visible()
    fig.hover()
    fig.get_by_role('button', name='Expand diagram').click()
    view = page.locator('.sumi-diagram-view')
    sync_api.expect(view).to_be_visible()
    canvas = view.locator('.sumi-diagram-view-canvas')

    def scale():
        return canvas.evaluate('c => new DOMMatrix(getComputedStyle(c).transform).a')

    view.get_by_role('button', name='Zoom in').click()
    assert abs(scale() - 1.5) < 0.01
    page.keyboard.press('-')
    assert abs(scale() - 1) < 0.01
    box = view.locator('.sumi-diagram-view-body').bounding_box()
    page.mouse.move(box['x'] + 200, box['y'] + 200)
    page.mouse.wheel(0, -300)
    assert scale() > 1.2
    before = canvas.evaluate('c => new DOMMatrix(getComputedStyle(c).transform).e')
    page.mouse.down()
    page.mouse.move(box['x'] + 260, box['y'] + 200, steps=4)
    page.mouse.up()
    after = canvas.evaluate('c => new DOMMatrix(getComputedStyle(c).transform).e')
    assert abs(after - before - 60) < 2
    page.keyboard.press('0')
    assert abs(scale() - 1) < 0.01
    assert not page.errors


def test_feedback_widget_sends_the_rating(tmp_path, page):
    docs = tmp_path / 'docs'
    docs.mkdir()
    (docs / 'index.md').write_text('# Home\n\nText.\n', encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text(
        'site_name: Test\ntheme:\n  name: sumi\nplugins: [sumi]\nextra:\n  analytics:\n    feedback:\n'
        '      title: Useful?\n      ratings:\n        - {icon: thumbs-up, name: "Yes", data: 1, note: "Thanks, <b>{title}</b>"}\n'
        '        - {icon: thumbs-down, name: "No", data: 0, note: Sorry}\n', encoding='utf-8')
    build.build(load_config(str(tmp_path / 'mkdocs.yml')))
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path / 'site'))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page.goto(f'http://127.0.0.1:{server.server_address[1]}/', wait_until='networkidle')
    page.evaluate("document.addEventListener('sumi:feedback', e => { window.rated = e.detail.value; })")
    form = page.locator('.sumi-feedback')
    sync_api.expect(form).to_be_visible()
    form.get_by_role('button', name='Yes').click()
    assert page.evaluate('window.rated') == 1
    sync_api.expect(form.locator('.sumi-feedback-note b')).to_have_text('Test')
    sync_api.expect(form.get_by_role('button', name='No')).to_be_disabled()
    assert not page.errors
    server.shutdown()


def test_material_site_scripts_and_dark_mode(tmp_path, browser):
    """A Material palette toggle follows the OS, and `document$.subscribe` scripts run."""
    docs = tmp_path / 'docs'
    (docs / 'js').mkdir(parents=True)
    (docs / 'index.md').write_text('# Home\n\nText.\n', encoding='utf-8')
    (docs / 'js' / 'extra.js').write_text(
        'document$.subscribe(function (doc) { doc.body.dataset.ran = "yes"; });\n', encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text(
        'site_name: Test\ntheme:\n  name: sumi\n  palette:\n'
        '    - {media: "(prefers-color-scheme: light)", scheme: default, primary: indigo}\n'
        '    - {media: "(prefers-color-scheme: dark)", scheme: slate, primary: indigo}\n'
        'plugins: [sumi]\nextra_javascript: [js/extra.js]\n', encoding='utf-8')
    build.build(load_config(str(tmp_path / 'mkdocs.yml')))
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path / 'site'))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    ctx = browser.new_context(color_scheme='dark')
    pg = ctx.new_page()
    errors = []
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(f'http://127.0.0.1:{server.server_address[1]}/', wait_until='networkidle')
    assert pg.evaluate('document.documentElement.dataset.theme') == 'dark'
    assert pg.evaluate('document.body.dataset.ran') == 'yes'
    assert not errors
    ctx.close()
    server.shutdown()


def _serve(tmp_path, files, config='site_name: Test\ntheme:\n  name: sumi\nplugins: [sumi]\n'):
    """Build a small site from `files` and serve it; returns its URL and the server."""
    for name, text in files.items():
        path = tmp_path / 'docs' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text(config, encoding='utf-8')
    build.build(load_config(str(tmp_path / 'mkdocs.yml')))
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path / 'site'))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{server.server_address[1]}/', server


CODE_PAGE = """# Inputs

| Input | Default | What it does |
|---|---|---|
| `message` | `true` | Check every commit message of the pull request, plus a long description that makes this column wide |
| `branch` | `false` | Another long description so the table has to share its width between columns |

```bash
test "$X" != "true" || exit 1
```
"""


@pytest.mark.parametrize('width', [1280, 390])
def test_inline_code_in_a_table_keeps_its_words_whole(tmp_path, browser, width):
    url, server = _serve(tmp_path, {'index.md': CODE_PAGE})
    ctx = browser.new_context(viewport={'width': width, 'height': 900})
    page = ctx.new_page()
    page.goto(url, wait_until='networkidle')
    # One line box per code value: the column is not squeezed to break `message` into `messag` / `e`.
    lines = page.evaluate("[...document.querySelectorAll('.sumi-prose td code')].map(c => c.getClientRects().length)")
    assert lines == [1, 1, 1, 1]
    ctx.close()
    server.shutdown()


def test_code_has_no_ligatures(tmp_path, page):
    url, server = _serve(tmp_path, {'index.md': CODE_PAGE})
    page.goto(url, wait_until='networkidle')
    # The `font` shorthand of code blocks and inline code would turn ligatures back on, so `!=` read as ≠.
    for selector in ('.sumi-prose pre', '.sumi-prose pre code', '.sumi-prose td code'):
        style = page.locator(selector).first.evaluate('e => getComputedStyle(e).fontVariantLigatures')
        assert style == 'none', selector
    server.shutdown()


def test_mobile_drawer_on_a_landing_page_without_tabs(tmp_path, browser):
    url, server = _serve(tmp_path, {
        'index.md': '---\ntemplate: landing.html\nhero: {title: Hi}\n---\n',
        'guide.md': '# Guide\n',
    }, 'site_name: Test\ntheme:\n  name: sumi\n  navigation_tabs: false\nplugins: [sumi]\n')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    page = ctx.new_page()
    page.goto(url, wait_until='networkidle')
    page.locator('.sumi-menu-btn').click()
    page.wait_for_timeout(400)
    sync_api.expect(page.locator('#sumi-sidebar .sumi-nav a', has_text='Guide')).to_be_visible()
    ctx.close()
    # On a wide screen the landing page still has no sidebar.
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
    page = ctx.new_page()
    page.goto(url, wait_until='networkidle')
    assert not page.locator('#sumi-sidebar').is_visible()
    assert not page.locator('.sumi-menu-btn').is_visible()
    ctx.close()
    server.shutdown()


def test_language_suggestion_follows_the_browser(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900}, locale='zh-CN')
    pg = ctx.new_page()
    pg.goto(url + 'docs/')
    bar = pg.locator('.sumi-lang-suggest[data-lang="zh"]')
    sync_api.expect(bar).to_be_visible()
    assert '简体中文' in bar.inner_text()
    # Closing it keeps it away on the next page too.
    bar.locator('.sumi-lang-suggest-close').click()
    sync_api.expect(bar).to_be_hidden()
    pg.goto(url + 'docs/write/callouts/')
    assert pg.locator('.sumi-lang-suggest:visible').count() == 0
    ctx.close()
    # A reader whose browser prefers English sees nothing on the English page.
    ctx = browser.new_context(locale='en-US')
    pg = ctx.new_page()
    pg.goto(url + 'docs/')
    assert pg.locator('.sumi-lang-suggest:visible').count() == 0
    # On the Chinese page, the English one is offered; picking a language from the menu ends that.
    pg.goto(url + 'zh/docs/')
    sync_api.expect(pg.locator('.sumi-lang-suggest[data-lang="en"]')).to_be_visible()
    pg.evaluate("localStorage.setItem('sumi.lang', 'zh')")
    pg.reload()
    assert pg.locator('.sumi-lang-suggest:visible').count() == 0
    ctx.close()


def test_share_qr_code_opens_and_closes(base_url, page):
    url, _ = base_url
    page.goto(url + 'blog/2026/11/01/introducing-sumi/')
    qr = page.locator('.sumi-share-qr')
    qr.locator('summary').click()
    sync_api.expect(qr.locator('.sumi-qr')).to_be_visible()
    page.keyboard.press('Escape')
    sync_api.expect(qr.locator('.sumi-qr')).to_be_hidden()
    qr.locator('summary').click()
    page.mouse.click(5, 300)
    sync_api.expect(qr.locator('.sumi-qr')).to_be_hidden()
    assert not page.errors


def test_back_to_top_button_on_phones(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(viewport={'width': 390, 'height': 800})
    pg = ctx.new_page()
    pg.goto(url + 'docs/write/callouts/')
    button = pg.locator('.sumi-to-top')
    sync_api.expect(button).to_be_hidden()
    pg.mouse.wheel(0, 3000)
    sync_api.expect(button).to_be_visible()
    button.click()
    pg.wait_for_function('window.scrollY === 0')
    sync_api.expect(button).to_be_hidden()
    ctx.close()
    # Beside the rail on a wide screen, the rail's own link is enough.
    ctx = browser.new_context(viewport={'width': 1440, 'height': 900})
    pg = ctx.new_page()
    pg.goto(url + 'docs/write/callouts/')
    pg.mouse.wheel(0, 3000)
    pg.wait_for_timeout(300)
    assert pg.locator('.sumi-to-top').is_hidden()
    ctx.close()


def test_404_page_guesses_the_page(base_url, page):
    url, site = base_url

    class NotFound(http.server.SimpleHTTPRequestHandler):
        def send_error(self, code, message=None, explain=None):
            if code != 404:
                return super().send_error(code, message, explain)
            body = (site / '404.html').read_bytes()
            self.send_response(404)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(NotFound, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        root = f'http://127.0.0.1:{server.server_address[1]}/'
        page.goto(root + 'docs/write/callout/')
        guess = page.locator('.sumi-404-guess a').first
        sync_api.expect(guess).to_have_attribute('href', root + 'docs/write/callouts/')
        # The palette's links work from the 404 page too.
        page.keyboard.press('Control+k')
        page.keyboard.type('callouts')
        page.keyboard.press('Enter')
        page.wait_for_url(root + 'docs/write/callouts/**')
    finally:
        server.shutdown()


def test_links_are_prefetched_on_hover(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/', wait_until='networkidle')
    assert page.evaluate("HTMLScriptElement.supports && HTMLScriptElement.supports('speculationrules')")
    assert page.locator('script[type="speculationrules"]').count() == 1


def test_prefetch_fallback_without_speculation_rules(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
    ctx.add_init_script("HTMLScriptElement.supports = function () { return false; };")
    pg = ctx.new_page()
    try:
        pg.goto(url + 'docs/write/', wait_until='networkidle')
        link = pg.locator('.sumi-nav a[href$="callouts/"]').first
        link.hover()
        pg.wait_for_timeout(300)
        hrefs = pg.eval_on_selector_all('link[rel="prefetch"]', 'ls => ls.map(l => l.href)')
        assert any(h.endswith('/docs/write/callouts/') for h in hrefs), hrefs
        link.hover()
        pg.mouse.move(0, 0)
        link.hover()
        pg.wait_for_timeout(300)
        assert len(pg.eval_on_selector_all('link[rel="prefetch"]', 'ls => ls.map(l => l.href)')) == len(hrefs)
    finally:
        ctx.close()


def test_abbreviation_card_on_hover_focus_and_tap(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
    pg = ctx.new_page()
    try:
        pg.goto(url + 'docs/write/glossary/', wait_until='networkidle')
        tip = pg.locator('.sumi-tip')
        term = pg.locator('.sumi-prose p abbr', has_text='CI').first
        term.hover()
        sync_api.expect(tip).to_have_class(re.compile('is-open'))
        sync_api.expect(tip).to_contain_text('Continuous integration')
        # The browser's own tooltip is held back while the card shows.
        assert term.get_attribute('title') is None
        pg.mouse.move(0, 0)
        sync_api.expect(tip).not_to_have_class(re.compile('is-open'))
        assert term.get_attribute('title')
        term.focus()
        sync_api.expect(tip).to_have_class(re.compile('is-open'))
        assert term.get_attribute('aria-describedby') == 'sumi-tip'
        pg.keyboard.press('Escape')
        sync_api.expect(tip).not_to_have_class(re.compile('is-open'))
    finally:
        ctx.close()
    phone = browser.new_context(viewport={'width': 390, 'height': 800}, is_mobile=True, has_touch=True)
    pg = phone.new_page()
    try:
        pg.goto(url + 'docs/write/glossary/', wait_until='networkidle')
        pg.locator('.sumi-prose p abbr', has_text='CI').first.tap()
        sync_api.expect(pg.locator('.sumi-tip')).to_have_class(re.compile('is-open'))
        pg.locator('.sumi-prose h1').tap()
        sync_api.expect(pg.locator('.sumi-tip')).not_to_have_class(re.compile('is-open'))
    finally:
        phone.close()


def test_focused_lines_dim_the_rest(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/code/', wait_until='networkidle')
    block = page.locator('.sumi-lines--focus').first
    other = block.locator('.line:not(.is-focus)').first
    assert float(other.evaluate('e => getComputedStyle(e).opacity')) < 0.6
    assert block.locator('.line.is-focus').count() == 1
    assert '[!code' not in block.inner_text()
    block.hover()
    page.wait_for_timeout(400)
    assert float(other.evaluate('e => getComputedStyle(e).opacity')) == 1


def test_page_status_in_the_sidebar(base_url, page):
    url, _ = base_url
    page.goto(url + 'docs/write/code/', wait_until='networkidle')
    sync_api.expect(page.locator('.sumi-sidebar .sumi-nav a[href$="glossary/"] .sumi-status--new')).to_have_text('New')
    assert page.locator('.sumi-page-status').count() == 0
    page.goto(url + 'docs/write/glossary/', wait_until='networkidle')
    sync_api.expect(page.locator('.sumi-page-status .sumi-status--new')).to_be_visible()


CARDS = '\n'.join(f'- [Card {i}](#c{i})\n  Text {i}.' for i in range(6)) + '\n{.cards}\n'


def _card_columns(page):
    return page.evaluate(
        "new Set([...document.querySelectorAll('.sumi-cards > li')].map(li => Math.round(li.getBoundingClientRect().left))).size")


@pytest.mark.parametrize('width, layout, columns', [(1280, '', 2), (1280, 'wide', 3), (390, '', 1), (390, 'wide', 1)])
def test_cards_fit_the_page(tmp_path, browser, width, layout, columns):
    front = f'---\nlayout: {layout}\n---\n' if layout else ''
    url, server = _serve(tmp_path, {'index.md': front + '# Cards\n\n' + CARDS, 'other.md': '# Other\n'})
    ctx = browser.new_context(viewport={'width': width, 'height': 900})
    page = ctx.new_page()
    page.goto(url, wait_until='networkidle')
    assert _card_columns(page) == columns
    ctx.close()
    server.shutdown()


def test_wide_page_lines_up_with_the_header(tmp_path, browser):
    url, server = _serve(tmp_path, {'index.md': '---\nlayout: wide\n---\n# Wide\n\n' + CARDS, 'other.md': '# Other\n'})
    ctx = browser.new_context(viewport={'width': 1600, 'height': 900})
    page = ctx.new_page()
    page.goto(url, wait_until='networkidle')
    article = page.locator('.sumi-article').bounding_box()
    brand = page.locator('.sumi-brand').bounding_box()
    assert article['width'] <= 1200 and abs(article['x'] - brand['x']) <= 1
    ctx.close()
    server.shutdown()


@pytest.mark.parametrize('width', [1280, 390])
def test_stats_leave_no_empty_cell(tmp_path, browser, width):
    url, server = _serve(tmp_path, {'index.md': (
        '---\ntemplate: landing.html\nhero: {title: Hi}\nsections:\n  - type: stats\n    items:\n'
        '      - {value: 8x, label: faster}\n      - {value: 92%, label: hits}\n      - {value: "0", label: changes}\n---\n')})
    ctx = browser.new_context(viewport={'width': width, 'height': 900})
    page = ctx.new_page()
    page.goto(url, wait_until='networkidle')
    # Every row of the band is filled: the items of each row add up to the band's width.
    gaps = page.evaluate("""() => {
      const band = document.querySelector('.sumi-stats'), inner = band.clientWidth, rows = {};
      for (const d of band.children) { const r = d.getBoundingClientRect(); rows[Math.round(r.top)] = (rows[Math.round(r.top)] || 0) + r.width + 1; }
      return Object.values(rows).map(w => Math.abs(inner + 1 - w));
    }""")
    assert all(g <= 2 for g in gaps), gaps
    ctx.close()
    server.shutdown()


def test_old_tag_link_opens_the_tag_page(base_url, page):
    url, _ = base_url
    page.goto(url + 'blog/#tag=design')
    page.wait_for_url('**/blog/tags/design/')
    sync_api.expect(page.locator('.sumi-tag-filter .is-active')).to_have_text('design2')
    assert page.locator('.sumi-post-card').count() == 2
    assert not page.errors


def test_palette_fetches_a_long_page_list(tmp_path, page, monkeypatch):
    """Without the search plugin the palette matches page titles, also those past the inline list."""
    from mkdocs_sumi import plugin

    monkeypatch.setattr(plugin, 'NAV_INLINE_MAX', 5)
    docs = tmp_path / 'docs'
    docs.mkdir()
    (docs / 'index.md').write_text('# Home\n', encoding='utf-8')
    for i in range(12):
        (docs / f'p{i:02}.md').write_text(f'# Topic {i}\n', encoding='utf-8')
    (tmp_path / 'mkdocs.yml').write_text('site_name: Test\ntheme: sumi\nplugins: [sumi]\n', encoding='utf-8')
    site = tmp_path / 'site'
    build.build(load_config(str(tmp_path / 'mkdocs.yml'), site_dir=str(site)))
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        page.goto(f'http://127.0.0.1:{server.server_address[1]}/p02/', wait_until='networkidle')
        page.keyboard.press('Control+k')
        page.keyboard.type('Topic 11')
        sync_api.expect(page.locator('.sumi-palette-item')).to_have_count(1)
        sync_api.expect(page.locator('.sumi-palette-item').first).to_contain_text('Topic 11')
        assert page.errors == []
    finally:
        server.shutdown()


def test_notices_stack_above_the_header_and_stay_closed(base_url, browser):
    url, _ = base_url
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900}, locale='zh-CN')
    pg = ctx.new_page()
    pg.goto(url + 'docs/')
    ann, bar, head = pg.locator('.sumi-announce'), pg.locator('.sumi-lang-suggest[data-lang="zh"]'), pg.locator('.sumi-header')
    sync_api.expect(ann).to_be_visible()
    sync_api.expect(bar).to_be_visible()
    assert ann.bounding_box()['y'] < bar.bounding_box()['y'] < head.bounding_box()['y']
    # The offer is one sentence, and the name of the language is its link.
    assert bar.locator('a[data-lang-link]').inner_text() == '简体中文'
    ann.locator('.sumi-announce-close').click()
    sync_api.expect(ann).to_be_hidden()
    # The next page hides the closed bar by itself, before sumi.js runs, so it never flashes.
    pg.route('**/assets/js/sumi.js*', lambda route: route.abort())
    pg.goto(url + 'docs/write/callouts/')
    assert not pg.locator('.sumi-announce').is_visible()
    bar = pg.locator('.sumi-lang-suggest[data-lang="zh"]')
    sync_api.expect(bar).to_be_visible()
    bar.locator('a[data-lang-link]').click()
    pg.wait_for_url('**/zh/docs/write/callouts/')
    ctx.close()
