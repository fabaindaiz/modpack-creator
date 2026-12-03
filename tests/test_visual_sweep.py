"""What the visual sweep (scripts/visual_sweep.py) seeds and shoots, checked without a browser or a
database: the sweep itself runs by hand (scripts/visual-sweep.sh). The token migration
(d-7985ee-cc655d) asked it to also show «Cómo funciona», an open «?», a card's pin origins and a full
scan's reason; this keeps those in the sweep, with data that makes each of them appear."""
import json
import re
import sys
import types
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import scripts.visual_sweep as sweep
from src.library.pins import pin_view
from src.library.scan import full_reason_text
from src.model.modpack import ModpackBundle
from src.model.utils import MinecraftLoaders

IDS = {key: f"id-{key}" for key in ("server", "server_new", "bundle", "pending", "empty", "job", "dryrun", "problems",
                                    "fix", "import_job", "downgrade", "bridged", "issue", "suspicion")}


def test_the_sweep_visits_como_funciona() -> None:
    assert sweep.pages(IDS)["help"] == "/como-funciona"


def test_the_sweep_shoots_an_open_help_the_pin_origins_and_the_scan_reason() -> None:
    assert {"help-open", "pin-origins", "server-scan-reason"} <= set(sweep.TOKEN_SHOTS)


def test_the_seeded_full_scan_has_a_reason_the_server_page_says() -> None:
    assert full_reason_text(sweep.SCAN_FULL_REASON)


def test_the_seeded_pin_has_several_origins_on_its_card() -> None:
    record = sweep.pin_origins_record()
    bundle = ModpackBundle.model_construct(name="x", description="", version="26.3", loader=MinecraftLoaders.fabric,
                                           pins={sweep.PIN_ORIGINS_MOD: sweep.PIN_ORIGINS_VERSION},
                                           pin_origins={sweep.PIN_ORIGINS_MOD: record})
    view = pin_view(bundle, sweep.PIN_ORIGINS_MOD)
    assert view is not None and len(view.origins) >= 2
    assert view.selected == record.selected  # the pinned version is the origin in use, not «elegida a mano»
    assert any(o.valid is False and o.problem for o in view.origins)  # a line that says why it does not pass


def test_the_sweep_visits_the_knowledge_base() -> None:
    """O8 tanda 3: the base, a confirmed entry and a suspicion are shot whole."""
    assert {"knowledge", "knowledge-entry", "knowledge-suspicion"} <= set(sweep.pages(IDS))


def test_the_sweep_measures_the_redesign_rules() -> None:
    """F0 of the redesign round: what only a browser can measure (targets, neighbours, primaries, the contrast of
    the computed colours, the focus walk and the layout shift) runs on every page, before the sweep's own contexts:
    on the seeded data alone, with the worker off (the owner, 2026-12-02: «Datos fijos y sin refresco»)."""
    import inspect
    for measure in ("small_targets", "crowded", "primaries", "low_contrast"):
        assert measure in sweep.MEASURE_JS
    assert "elementFromPoint" in sweep.FOCUS_WALK_JS
    redesign = inspect.getsource(sweep.check_redesign)
    for step in ("MEASURE_JS", "walk_focus(", "layout_shift(", "pages(ids)"):
        assert step in redesign
    assert "check_redesign(" in inspect.getsource(sweep.measure_fixed)
    shoot = inspect.getsource(sweep.shoot)
    assert "check_redesign(" not in shoot  # the jobs the shoot's checks start would change what it measures
    assert "check_jobs_in_place(" in shoot


def test_sweep_known_keys_are_context_page_measure() -> None:
    """SWEEP_KNOWN is filled from the first run's report: each key «<context>:<page>:<measure>» names a redesign
    context, a page of `pages()` and a measure the sweep counts, and each value is a count."""
    measures = {"small_targets", "crowded", "primaries_over", "low_contrast", "focus", "layout_shift_milli",
                "overflow_px", "truncated", "wrapped_labels", "wrapped_short", "split_words", "section_scroll"}
    for key, value in sweep.SWEEP_KNOWN.items():
        parts = key.split(":")
        assert len(parts) == 3, f"{key}: la clave es <contexto>:<página>:<medida>"
        context, page, measure = parts
        assert re.fullmatch(r"(light|dark)-[a-z0-9-]+-(360|1024|1280)", context), key
        assert page in sweep.pages(IDS), key
        assert measure in measures, key
        assert type(value) is int and value >= 0, key


def test_counts_above_the_baseline_are_new_and_below_it_are_reported(monkeypatch: Any) -> None:
    """A count over its SWEEP_KNOWN entry is a «nuevo» problem; one under it is reported (it does not fail), so
    the baseline is shrunk like the static ratchets."""
    monkeypatch.setattr(sweep, "SWEEP_KNOWN", {"light-desktop-1280:home:crowded": 3,
                                               "light-desktop-1280:home:focus": 2})
    counts = {"crowded": 1, "focus": 4, "low_contrast": 0}
    new = sweep._new_counts("light-desktop-1280:home", counts)
    assert len(new) == 1 and new[0].startswith("nuevo: focus 4")
    lower = sweep._lower_counts("light-desktop-1280:home", counts)
    assert lower == ["bajó: light-desktop-1280:home:crowded 1 (conocido 3): achica SWEEP_KNOWN"]
    import inspect
    assert "_lower_counts(" in inspect.getsource(sweep.check_redesign)
    main = inspect.getsource(sweep.main)
    assert '"lowered"' in main
    assert "lowered" not in main[main.index("bad ="):main.index("print(", main.index("bad ="))]  # reported, not failed


def test_without_a_baseline_nothing_is_new_nor_lower(monkeypatch: Any) -> None:
    monkeypatch.setattr(sweep, "SWEEP_KNOWN", {})
    assert sweep._new_counts("x:y", {"crowded": 9}) == [] == sweep._lower_counts("x:y", {"crowded": 9})


def test_the_text_zoom_context_says_it_skips_the_csp_check() -> None:
    """Text at 200 % is injected before the first paint (an init script, which needs the CSP bypassed): the zoom's
    own reflow is never a layout shift, and the context says a CSP violation there goes unseen."""
    import inspect
    redesign = inspect.getsource(sweep.check_redesign)
    zoom = [options for name, _, _, options in sweep.REDESIGN_CONTEXTS if name == sweep.TEXT_ZOOM]
    assert zoom == [{"bypass_csp": True}]
    assert "add_init_script(TEXT_ZOOM_INIT)" in redesign
    assert "200%" in sweep.TEXT_ZOOM_INIT and "documentElement" in sweep.TEXT_ZOOM_INIT
    assert "add_style_tag" not in redesign  # added after load, its reflow counted as the page's shift
    assert "__sweepShift = 0" not in redesign
    assert "CSP" in sweep.TEXT_ZOOM_NOTE
    assert "TEXT_ZOOM_NOTE" in redesign


def test_the_focus_walk_takes_chromium_s_auto_outline_as_visible() -> None:
    """`outline-style: auto` is Chromium's default two-tone ring: visible on any background, no ratio to measure."""
    assert "outlineStyle === 'auto'" in sweep.FOCUS_WALK_JS


def test_the_colours_are_measured_as_painted_with_opacity() -> None:
    """`opacity` (a «×» at opacity-70, a disabled button at 50 %) fades the text and backgrounds it covers: the
    contrast is measured on the colours composed through every ancestor's opacity."""
    helpers = sweep._COLOUR_HELPERS
    assert ".opacity" in helpers and "const painted" in helpers
    assert "painted(el, rgba(getComputedStyle(el).color))" in sweep.MEASURE_JS
    assert "painted(" in sweep.FOCUS_WALK_JS


def test_targets_use_the_minimum_of_their_context() -> None:
    """D6: 44 × 44 on touch (360 px), 28 × 28 on a desktop pointer (1024 and 1280 px; d-7985ee-9fb1d0 adds 1024)."""
    assert sweep.TARGET_MIN == {360: 44, 1024: 28, 1280: 28}


def test_targets_count_the_after_box() -> None:
    """D6: `.touch-target` grows the area with its `::after`, not the box; a control measures the larger of its box
    and its `::after`, cut by an ancestor that clips its overflow (a clipped part takes no touch; F1, Review Focus 3)."""
    js = sweep.MEASURE_JS
    assert "getComputedStyle(el, '::after')" in js
    assert "Math.max(box.width" in js and "Math.max(box.height" in js
    assert "overflowX" in js and "overflowY" in js


def test_a_radio_or_checkbox_is_measured_with_its_label() -> None:
    """WCAG 2.5.8: a click on its label checks a radio or a checkbox, so its target is the larger of its own reach
    and its label's (the one that wraps it, else the first of `labels`): «Ajustes»' radios are 13 × 13 inside a
    `.touch-target` label (F2 sweep). Only the size: where it sits, for `crowded`, stays the input's own box."""
    js = sweep.MEASURE_JS
    targets = js[js.index("const labelOf"):js.index("const small_targets")]
    assert "input[type=radio], input[type=checkbox]" in targets
    assert "el.closest('label')" in targets and "el.labels" in targets
    assert "reach(label, label.getBoundingClientRect())" in targets
    assert "visible(label)" in targets
    # The neighbours are still measured from the input's own box.
    assert "top: box.top + scrollY, bottom: box.bottom + scrollY" in targets


def test_low_contrast_skips_disabled_controls() -> None:
    """WCAG 1.4.3 exempts the text of an inactive component: a disabled control (one a disabled fieldset disables
    too) or one marked `aria-disabled` is not counted in `low_contrast` (a disabled button at 50 % is meant to look
    off)."""
    js = sweep.MEASURE_JS
    for marker in (":disabled", '[aria-disabled="true"]'):
        assert marker in js, marker
    loop = js[js.index("const low_contrast"):js.index("return {small_targets")]
    assert "inactive(el)" in loop
    assert loop.index("inactive(el)") < loop.index("contrast(")  # skipped before it is measured


def test_inline_links_in_text_are_exempt_from_target_size() -> None:
    """WCAG 2.5.8 exempts a target in a sentence: a link computed `display: inline` with text of its own block around
    it (not separators, not other controls' text) is neither a small target nor a crowded neighbour. A link styled as
    a control (`inline-flex`, `block`, padded, `.touch-target`), a field, a button or a summary still counts."""
    js = sweep.MEASURE_JS
    sentence = js[js.index("const inSentence"):js.index("const targets")]
    assert "tagName !== 'A'" in sentence
    assert "display !== 'inline'" in sentence
    assert "touch-target" in sentence and "padding" in sentence
    assert "closest(TARGETS)" in sentence  # another link's text is not the sentence
    assert "\\p{L}" in sentence  # a «·» or a «,» between links is not a sentence
    assert "blockOf(" in sentence  # text in the same block as the link, not in a nested one
    targets = js[js.index("const targets"):js.index("const small_targets")]
    assert "!inSentence(el)" in targets  # out of both small_targets and crowded


def test_the_middle_click_waits_for_the_tab_s_url() -> None:
    """A tab opened by a click may still be about:blank when its first load ends: the check waits for its real URL
    before reading it, and if that never comes, the problem names the URL where the tab stayed."""
    import inspect
    source = inspect.getsource(sweep.check_mod_drawer)
    wait = 'tab.wait_for_url(f"**/mods/{NEEDS_BETA}*", timeout=10_000)'
    assert wait in source
    assert source.index("opened.value") < source.index(wait) < source.index("urllib.parse.urlsplit(tab.url)")
    after = source[source.index(wait):]
    assert "abrió {tab.url}" in after


class Clicked(BaseException):  # past the check's own `except Exception`
    pass


class RecordingPage:
    """Enough of a Playwright page for check_mod_drawer to reach its first click: what it waited for, in order."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def goto(self, url: str) -> None:
        self.calls.append("goto")

    def wait_for_load_state(self, state: str = "load") -> None:
        self.calls.append(f"load:{state}")

    def wait_for_function(self, expression: str, timeout: float = 0) -> None:
        self.calls.append(f"function:{expression}")

    def wait_for_timeout(self, ms: float) -> None:
        self.calls.append("timeout")

    def locator(self, selector: str) -> "RecordingPage":
        return self

    @property
    def context(self) -> "RecordingPage":
        return self

    def expect_page(self, timeout: float = 0) -> Any:
        from contextlib import nullcontext
        return nullcontext()

    def click(self, **options: object) -> None:
        self.calls.append("click")
        raise Clicked


def test_the_drawer_check_clicks_only_once_the_packs_jobs_ended() -> None:
    """The Ctrl+click of the mod drawer failed in 2 of 4 sweeps, at random widths: «Todos» right after the tabs
    (which resolve the pack and may queue its catalog job) is redrawn when that job ends, and its banner leaves,
    moving the link under the pointer. The check waits for no job in the banner, and for the redraw, first."""
    import pytest
    page = RecordingPage()
    with pytest.raises(Clicked):
        sweep.check_mod_drawer(page, "https://x", None, IDS, "p", [])  # type: ignore[arg-type]
    first_click = page.calls.index("click")
    waited = page.calls[:first_click]
    quiet = next(i for i, c in enumerate(waited) if c.startswith("function:") and "#job-banner" in c)
    assert "load:networkidle" in waited[quiet:]


def test_a_missing_focus_says_what_the_browser_computed() -> None:
    """A date input showed no focus with the panel's rule in the CSS (2026-12-01): the line names the computed
    outline and box-shadow, so the next sweep tells why."""
    message = re.search(r"problems\.push\(name \+ ': el foco no tiene contorno visible.*?\)'\);", sweep.FOCUS_WALK_JS, re.S)
    assert message, "el mensaje del foco"
    for value in ("outlineStyle", "outlineWidth", "outlineColor", "boxShadow"):
        assert value in message.group(0)


def test_sweep_known_holds_the_first_baseline() -> None:
    """F0's last step: SWEEP_KNOWN is filled, every key a context, a page and a measure the sweep counts."""
    assert sweep.SWEEP_KNOWN
    measures = {"small_targets", "crowded", "primaries_over", "low_contrast", "focus", "layout_shift_milli", "overflow_px",
                "truncated", "wrapped_labels", "wrapped_short", "split_words", "section_scroll"}
    for key, count in sweep.SWEEP_KNOWN.items():
        context, page, measure = key.split(":")
        assert measure in measures and count > 0 and page
        assert context.endswith(("-360", "-1024", "-1280"))


def test_the_sweep_shoots_ajustes_and_the_green_accent() -> None:
    """The owner's Ajustes page and the green theme (d-7985ee-21c25a) are seen before F1's merge: the page is in
    every context, and two contexts carry the accent cookie (light at 1280, dark at 360 on touch)."""
    import inspect
    assert sweep.pages(IDS)["settings"] == "/ajustes"
    source = inspect.getsource(sweep.check_redesign)
    names = [name for name, _, _, _ in sweep.REDESIGN_CONTEXTS]
    for context in ("light-green-desktop-1280", "dark-green-touch-360"):
        assert context in names, context
    assert '"name": "accent", "value": accent' in source and "context_accent(context)" in source


def test_every_accent_theme_has_a_context_and_its_cookie() -> None:
    """d-7985ee-2e2be0 (the visual round, task 12): violet and fuchsia each in dark at 1280, where the translucent
    accent-soft is composited over the page. A context's accent is the one its name carries, and only one of ACCENTS."""
    from src.web import ACCENTS, DEFAULT_ACCENT
    names = [name for name, _, _, _ in sweep.REDESIGN_CONTEXTS]
    for context in ("dark-violet-desktop-1280", "dark-fuchsia-desktop-1280"):
        assert context in names, context
    for accent in ACCENTS:
        if accent != DEFAULT_ACCENT:
            assert any(sweep.context_accent(name) == accent for name in names), accent
    assert sweep.context_accent("dark-violet-desktop-1280") == "violet"
    assert sweep.context_accent("light-green-desktop-1280") == "green"
    assert sweep.context_accent("dark-desktop-1280") is None
    assert sweep.context_accent("light-editor-touch-360") is None


def test_a_target_s_own_overflow_clips_its_after() -> None:
    """A `.touch-target` link with `overflow: hidden` on itself clips its own `::after`: the walk of clipping boxes
    starts at the element, not at its parent, so it is not credited the full 28 px."""
    js = sweep.MEASURE_JS
    reach = js[js.index("const reach"):js.index("const blockOf")]
    assert "for (let node = el; node && node !== document.documentElement; node = node.parentElement)" in reach
    assert "node = el.parentElement" not in reach
    # hidden, clip, auto and scroll all clip: anything but visible.
    assert "style.overflowX !== 'visible'" in reach and "style.overflowY !== 'visible'" in reach


def test_low_contrast_exempts_only_text_inside_a_disabled_control() -> None:
    """`fieldset[disabled]` exempted every text under it, its first <legend> (HTML does not disable it) and its hints
    and errors too (WCAG 1.4.3 does not exempt them). Only a disabled form control's own text (`:disabled` already
    matches the controls a disabled fieldset disables) and `aria-disabled` are inactive; the fieldset itself is not
    a control, so `:disabled` is asked of controls only."""
    js = sweep.MEASURE_JS
    assert ("const inactive = (el) => Boolean(el.closest("
            "':is(button, input, select, textarea, optgroup, option):disabled, [aria-disabled=\"true\"]'));") in js
    assert "fieldset[disabled]" not in js


def test_a_row_control_is_not_a_sentence() -> None:
    """A title link in a table cell or a <summary> next to metadata, or the first content of a list item in a nav or
    a list of links, is a row's control, not a link in a sentence: it keeps its target size."""
    js = sweep.MEASURE_JS
    sentence = js[js.index("const inSentence"):js.index("const targets")]
    row = "if (block.matches('summary, td, th') || block.closest('[role=\"row\"], [role=\"gridcell\"]')) return false;"
    assert row in sentence
    assert sentence.index(row) < sentence.index("createTreeWalker(block")  # before any word can exempt it
    assert "const item = el.closest('li');" in sentence
    assert "item.closest('nav')" in sentence
    assert "every((li) => li.querySelector('a'))" in sentence
    assert "el.contains(first)" in sentence


def test_the_redesign_contexts_are_a_module_constant() -> None:
    """The contexts are REDESIGN_CONTEXTS, which check_redesign walks: the baseline's coverage can be checked."""
    import inspect
    names = [name for name, _, _, _ in sweep.REDESIGN_CONTEXTS]
    assert names == ["light-touch-360", "light-desktop-1024", "light-desktop-1280", "dark-touch-360", "dark-desktop-1280",
                     "light-reduced-motion-1280", "light-forced-colors-1280", sweep.TEXT_ZOOM,
                     "light-green-desktop-1280", "dark-green-touch-360", "dark-violet-desktop-1280",
                     "dark-fuchsia-desktop-1280", "light-editor-touch-360"]
    assert "in REDESIGN_CONTEXTS:" in inspect.getsource(sweep.check_redesign)
    # The editor's bar differs from the operator's (its role, the jobs it starts): measured at 360 on touch, as the
    # F1 review found it could wrap there.
    assert 'cookies["editor" if "-editor-" in context else "operator"]' in inspect.getsource(sweep.check_redesign)


def test_sweep_known_covers_every_context_and_page() -> None:
    """A context or a page with no SWEEP_KNOWN key would have every count at 0 known: its first run would fail on
    everything, or a new page would slip in unmeasured. Every context and page appears in at least one key, or is
    named in SWEEP_CLEAN: measured at 0 on everything in every context (F2 sweep fixes, 2026-12-02: «Ajustes»)."""
    keys = [key.split(":") for key in sweep.SWEEP_KNOWN]
    contexts = {context for context, _, _ in keys}
    pages = {page for _, page, _ in keys}
    for name, _, _, _ in sweep.REDESIGN_CONTEXTS:
        assert name in contexts, name
    for page in sweep.pages(IDS):
        assert page in pages or page in sweep.SWEEP_CLEAN, page
    # A clean page has no key left: one with a key is not clean.
    assert not pages & sweep.SWEEP_CLEAN and sweep.SWEEP_CLEAN <= set(sweep.pages(IDS))


def _segment(start: str, end: str) -> str:
    js = sweep.MEASURE_JS
    assert start in js and end in js, (start, end)
    return js[js.index(start):js.index(end)]


def test_truncated_counts_cut_text_that_does_not_fit() -> None:
    """The owner saw text cut with «…» in the top bar (2026-12-01; docs/research/2026-12-01-hig-barra-y-tablas.md):
    every visible element whose computed `text-overflow` is `ellipsis`, or that clamps its lines, and whose content
    does not fit, is counted on every page. Only one that carries its whole text in its own `title` is exempt."""
    truncated = _segment("const truncated", "const LABELS")
    assert "[...document.body.querySelectorAll('*')]" in truncated
    assert "const clamp = style.getPropertyValue('-webkit-line-clamp');" in truncated
    # Skipped unless it cuts with an ellipsis or clamps its lines, is visible and does not fit.
    assert "if (style.textOverflow !== 'ellipsis' && !(clamp !== '' && clamp !== 'none')) continue;" in truncated
    assert "if (!visible(el)) continue;" in truncated
    # An ellipsis cuts across, a clamp cuts down: each is checked on its own axis (F1 review: a 24 px badge inside a
    # one-line `truncate` overflowed its height with no ellipsis shown).
    assert "const clamped = clamp !== '' && clamp !== 'none';" in truncated
    assert "const cut = clamped ? el.scrollHeight > el.clientHeight + 1 : el.scrollWidth > el.clientWidth + 1;" in truncated
    assert "if (!cut) continue;" in truncated
    # The exemption: its own title, or that of the link or button it sits in (the person's name in the header), equal
    # to its full text, whitespace collapsed.
    assert "const full = el.textContent.trim().replace(/\\s+/g, ' ');" in truncated
    assert "const holder = el.closest('[title]');" in truncated
    assert ("if (full && holder && (holder.getAttribute('title') || '').trim().replace(/\\s+/g, ' ') === full) continue;"
            in truncated)
    for field in ("selector: describe(el)", "text: full.slice(0, 60)", "scrollWidth: el.scrollWidth",
                  "clientWidth: el.clientWidth"):
        assert field in truncated, field


def test_wrapped_labels_counts_short_labels_split_over_lines() -> None:
    """The owner saw short labels on two lines (2026-12-01): a badge or pill (an inline `rounded-full`), the jobs
    indicator, a nav link or a button whose visible text is at most 24 characters and whose text spans more than
    1.6 × its line-height (the union of its visible text nodes' client rects, so padding and a min-height do not count,
    nor a 1 px `.sr-only` text) is counted on every page."""
    js = sweep.MEASURE_JS
    assert ("const LABELS = '[class*=\"rounded-full\"], #my-jobs *, nav a, button, [role=button]';") in js
    wrapped = _segment("const LABELS", "return {small_targets")
    assert "el.matches('[class*=\"rounded-full\"]') && !getComputedStyle(el).display.startsWith('inline')" in wrapped
    assert "if (!visible(node.parentElement)) continue;" in wrapped
    assert "const range = document.createRange();" in wrapped
    assert "range.selectNodeContents(node);" in wrapped
    assert "range.getClientRects()" in wrapped
    assert "text.length === 0 || text.length > 24" in wrapped
    # `line-height: normal` resolves to no pixels: 1.2 × the font size stands in.
    assert "style.lineHeight === 'normal' ? 1.2 * parseFloat(style.fontSize) : parseFloat(style.lineHeight)" in wrapped
    assert "bottom - top > 1.6 * line" in wrapped
    for field in ("selector: describe(el)", "text,", "height: Math.round(bottom - top)"):
        assert field in wrapped, field
    assert "return {small_targets, crowded, primaries, low_contrast, truncated, wrapped_labels, wrapped_short, split_words, section_scroll};" in js


def test_the_redesign_counts_and_details_carry_truncated_and_wrapped_labels() -> None:
    import inspect
    redesign = inspect.getsource(sweep.check_redesign)
    assert '"truncated": len(found["truncated"])' in redesign
    assert '"wrapped_labels": 0 if context == TEXT_ZOOM else len(found["wrapped_labels"])' in redesign
    assert '"truncated": found["truncated"][:DETAIL_LIMIT]' in redesign
    assert '"wrapped_labels": found["wrapped_labels"][:DETAIL_LIMIT]' in redesign


def test_the_new_measures_are_new_until_the_baseline_takes_them(monkeypatch: Any) -> None:
    """SWEEP_KNOWN has no key for them yet: the next run reports each as «nuevo» (known 0), and the comment by
    SWEEP_KNOWN says so; `_new_counts` is not changed for them."""
    import inspect
    source = inspect.getsource(sweep)
    comment = source[:source.index("SWEEP_KNOWN: dict")]
    comment = comment[comment.rindex("PRIMARY_MAX"):]
    assert "truncated" in comment and "wrapped_labels" in comment and "«nuevo»" in comment
    monkeypatch.setattr(sweep, "SWEEP_KNOWN", {"c:p:crowded": 3})
    assert sweep._new_counts("c:p", {"truncated": 2, "wrapped_labels": 0}) == ["nuevo: truncated 2 (conocido 0)"]


def test_the_layout_shift_has_a_margin_for_run_to_run_noise(monkeypatch: Any) -> None:
    """The same page shifted 9 and then 52 thousandths in two runs (2026-12-01): a shift is new only above its
    known value plus SHIFT_MARGIN_MILLI; every other count stays exact."""
    monkeypatch.setattr(sweep, "SWEEP_KNOWN", {"c:p:layout_shift_milli": 9, "c:p:crowded": 3})
    assert sweep.SHIFT_MARGIN_MILLI == 50
    assert sweep._new_counts("c:p", {"layout_shift_milli": 59, "crowded": 3}) == []
    assert sweep._new_counts("c:p", {"layout_shift_milli": 60, "crowded": 3}) != []
    assert sweep._new_counts("c:p", {"layout_shift_milli": 0, "crowded": 4}) != []


def test_labels_may_wrap_with_text_at_200_percent() -> None:
    """HIG typography: at large text sizes, let labels use the lines they need and stack. With text at 200 % a
    button that wraps is right, so wrapped_labels is not counted in that context (fifth F1 sweep, 2026-12-01)."""
    import inspect
    source = inspect.getsource(sweep.check_redesign)
    assert '"wrapped_labels": 0 if context == TEXT_ZOOM else len(found["wrapped_labels"])' in source


# Fixed data and no refresh (the owner, 2026-12-02, «Datos fijos y sin refresco»): the redesign's measures moved with
# the jobs that ran during the sweep (the jobs page's targets by 1–2) and with the polls that redrew rows while a page
# was measured. They now run first, on the seeded data, with the app's worker off, every poll held and the browser's
# clock at the seed's time; the sweep's own checks, which need the worker, run after, on an app with it on.

FROZEN = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
SHIFTS = [{"milli": 92, "at": 340, "sources": [{"node": "details", "from": [0, 380, 1180, 20], "to": [0, 1490, 1180, 20]}]}]
PRIMARIES = [{"selector": "button.bg-accent «Crear build»", "text": "Crear build"},
             {"selector": "a.bg-accent «Simular instalación»", "text": "Simular instalación"},
             {"selector": "button.bg-accent «Escanear ahora»", "text": "Escanear ahora"}]
TEMPLATES = Path(sweep.__file__).resolve().parent.parent / "src" / "web" / "templates"


class FakeClock:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def set_fixed_time(self, time: datetime) -> None:
        self.log.append(f"clock:{time.isoformat()}")


class FakeResponse:
    status = 200


class FakeKeyboard:
    def press(self, key: str) -> None:
        pass


class FakePage:
    """Enough of a Playwright page for the warm-up and check_redesign: what it visited and waited for."""

    def __init__(self, log: list[str]) -> None:
        self.log = log
        self.keyboard = FakeKeyboard()

    def on(self, event: str, handler: Any) -> None:
        pass

    def goto(self, url: str) -> FakeResponse:
        self.log.append(f"goto:{url}")
        return FakeResponse()

    def wait_for_load_state(self, state: str = "load") -> None:
        self.log.append(f"load:{state}")

    def wait_for_timeout(self, ms: float) -> None:
        pass

    def screenshot(self, **options: Any) -> None:
        pass

    def evaluate(self, script: str, arg: Any = None) -> Any:
        if script == sweep.MEASURE_JS:
            return {"small_targets": [], "crowded": [], "primaries": list(PRIMARIES), "low_contrast": [],
                    "truncated": [], "wrapped_labels": [], "wrapped_short": [], "split_words": [], "section_scroll": 37}
        if script == sweep.FOCUS_WALK_JS:
            return []
        if script == sweep.SHIFT_DETAIL_JS:
            return {"first_paint": 120, "entries": SHIFTS}
        if script == sweep.POLLS_HELD_JS:
            return 3
        if "__sweepShift" in script:
            return 0.092
        return 0


class FakeContext:
    def __init__(self, options: dict[str, Any], shared: list[str]) -> None:
        self.options = options
        self.log: list[str] = []
        self.shared = shared
        self.scripts: list[str] = []
        self.clock = FakeClock(self.log)

    def add_cookies(self, cookies: list[dict[str, str]]) -> None:
        self.log.extend(f"cookie:{c['name']}={c['value']}" for c in cookies)

    def route(self, url: str, handler: Any) -> None:
        pass

    def add_init_script(self, script: str) -> None:
        self.scripts.append(script)

    def new_page(self) -> FakePage:
        self.log.append("page")
        return FakePage(self.log)

    def close(self) -> None:
        self.shared.append("context closed")


class FakeBrowser:
    def __init__(self) -> None:
        self.contexts: list[FakeContext] = []
        self.shared: list[str] = []

    def new_context(self, **options: Any) -> FakeContext:
        context = FakeContext(options, self.shared)
        self.contexts.append(context)
        return context

    def close(self) -> None:
        self.shared.append("browser closed")


def test_the_worker_is_a_switch_of_the_app_s_configuration() -> None:
    assert sweep.app_env("mongodb://x", "http://stub/")["JOBS_WORKER"] == "on"
    assert sweep.app_env("mongodb://x", "http://stub/", worker=False)["JOBS_WORKER"] == "off"


def test_the_redesign_is_measured_with_the_worker_off_before_the_checks_that_start_jobs(monkeypatch: Any,
                                                                                         tmp_path: Path) -> None:
    """One app with the worker off serves the measures, on the seeded data; then one with it on serves the sweep's
    checks (builds, imports and the catalog are jobs). The browser's clock is the seed's time."""
    calls: list[tuple[Any, ...]] = []

    async def seed(mongo_uri: str, now: datetime) -> dict[str, str]:
        calls.append(("seed", now))
        return dict(IDS)

    class Stub:
        url = "http://stub/"

        def start(self) -> None:
            calls.append(("stub",))

        def stop(self) -> None:
            calls.append(("stub stopped",))

    @contextmanager
    def serving(mongo_uri: str, modrinth_url: str, log: Any, worker: bool) -> Iterator[str]:
        calls.append(("app", worker))
        yield f"http://app-{'on' if worker else 'off'}"
        calls.append(("app stopped", worker))

    def measure_fixed(base: str, out: Path, ids: dict[str, str], cookies: dict[str, str],
                      frozen_at: datetime) -> dict[str, Any]:
        calls.append(("measure", base, frozen_at))
        return {}

    def shoot(base: str, out: Path, ids: dict[str, str], cookies: dict[str, str]) -> dict[str, Any]:
        calls.append(("shoot", base))
        return {}

    for name, fake in (("seed", seed), ("ModrinthStub", Stub), ("serving", serving), ("measure_fixed", measure_fixed),
                       ("shoot", shoot)):
        monkeypatch.setattr(sweep, name, fake)
    (tmp_path / "work").mkdir()
    monkeypatch.chdir(tmp_path / "work")
    monkeypatch.setattr(sys, "argv", ["visual_sweep.py", "mongodb://x", str(tmp_path / "out")])
    assert sweep.main() == 0
    assert [c[0] for c in calls] == ["seed", "stub", "app", "measure", "app stopped", "app", "shoot", "app stopped",
                                     "stub stopped"]
    assert calls[2] == ("app", False) and calls[5] == ("app", True)
    assert calls[3][1] == "http://app-off" and calls[6][1] == "http://app-on"
    assert calls[3][2] == calls[0][1]  # the clock the pages read is the one the seed wrote with
    assert json.loads((tmp_path / "out" / "report.json").read_text()) == {}


def test_the_measures_start_after_a_warm_up_of_every_page(monkeypatch: Any) -> None:
    """A pack's page queues its catalog job when it loads: with the worker off it stays queued. Every page is visited
    once before anything is measured, so every context measures the same data, the first one too. As the editor, so
    the queued jobs do not put an «en curso» in the operator's bar."""
    browser = FakeBrowser()

    @contextmanager
    def sync_playwright() -> Iterator[Any]:
        yield types.SimpleNamespace(chromium=types.SimpleNamespace(launch=lambda executable_path=None: browser))

    module = types.ModuleType("playwright.sync_api")
    module.sync_playwright = sync_playwright  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "playwright", types.ModuleType("playwright"))
    monkeypatch.setitem(sys.modules, "playwright.sync_api", module)

    def check_redesign(given: Any, base: str, out: Path, ids: dict[str, str], cookies: dict[str, str],
                       frozen_at: datetime) -> dict[str, Any]:
        assert given is browser and frozen_at == FROZEN
        browser.shared.append("measured")
        return {"redesign-x": {}}

    monkeypatch.setattr(sweep, "check_redesign", check_redesign)
    report = sweep.measure_fixed("http://app", Path("."), IDS, {"operator": "op", "editor": "ed"}, FROZEN)
    assert report == {"redesign-x": {}}
    assert browser.shared == ["context closed", "measured", "browser closed"]
    [warm] = browser.contexts
    assert warm.log[0] == "cookie:session=ed"
    visits = [entry.removeprefix("goto:http://app") for entry in warm.log if entry.startswith("goto:")]
    assert visits == list(sweep.pages(IDS).values())
    for path in sweep.pages(IDS).values():
        after = warm.log[warm.log.index(f"goto:http://app{path}"):]
        assert after[1] == "load:networkidle", path
    assert sweep.HOLD_POLLS_INIT not in warm.scripts  # nothing is measured there


def test_every_redesign_context_holds_the_polls_and_fixes_the_clock(monkeypatch: Any, tmp_path: Path) -> None:
    """In every context: the polls are held from the first document (an init script), the clock is fixed at the
    seed's time before the first page, and each page's report carries what moved and how many polls were held."""
    monkeypatch.setattr(sweep, "pages", lambda ids: {"home": "/", "dryrun": "/jobs/x"})
    browser = FakeBrowser()
    report = sweep.check_redesign(browser, "http://app", tmp_path, IDS, {"operator": "op", "editor": "ed"}, FROZEN)
    assert len(browser.contexts) == len(sweep.REDESIGN_CONTEXTS)
    for context in browser.contexts:
        assert sweep.HOLD_POLLS_INIT in context.scripts and sweep.LAYOUT_SHIFT_INIT in context.scripts
        clock = f"clock:{FROZEN.isoformat()}"
        assert clock in context.log and context.log.index(clock) < context.log.index("page")
    entry = report["redesign-light-desktop-1280-dryrun"]
    assert entry["measures"]["layout_shift_milli"] == 92
    assert entry["details"]["layout_shift"] == {"first_paint": 120, "entries": SHIFTS}
    assert entry["details"]["polls_held"] == 3


# The visual round's sweep (d-7985ee-9fb1d0, plan 2026-12-02-ronda-visual, task 1): the bar's sections scrolled
# sideways and passed, because no measure looked at an inner scroll nor at a width between 768 and 1280 px.

def test_the_redesign_measures_at_1024_on_a_desktop_pointer() -> None:
    """A light context at 1024 px, with a mouse: the width where the sections first lose their icons."""
    contexts = {name: (scheme, width, options) for name, scheme, width, options in sweep.REDESIGN_CONTEXTS}
    assert contexts["light-desktop-1024"] == ("light", 1024, {})
    assert sweep.TARGET_MIN[1024] == 28


def test_section_scroll_measures_the_visible_sections_row_and_its_list() -> None:
    """REQ-22: at no width does the sections row scroll sideways. MEASURE_JS returns the pixels the visible
    `nav[aria-label="Secciones"]`, or its list, hides sideways (`scrollWidth - clientWidth`); the «Menú» twin under
    `sm:` is hidden there and is not measured."""
    section = _segment("let section_scroll = 0;", "return {small_targets")
    assert "document.querySelectorAll('nav[aria-label=\"Secciones\"]')" in section
    assert "if (!visible(nav)) continue;" in section
    assert "nav.querySelector('ul')" in section
    assert "box.scrollWidth - box.clientWidth" in section
    assert ("return {small_targets, crowded, primaries, low_contrast, truncated, wrapped_labels, wrapped_short, split_words, section_scroll};"
            in sweep.MEASURE_JS)


def test_the_primaries_detail_names_each_button(monkeypatch: Any, tmp_path: Path) -> None:
    """REQ-14's table in the plan is checked with data: the report lists each primary counted, by selector and text,
    and `primaries_over` is how many pass PRIMARY_MAX. `section_scroll` is a count of its own, in pixels."""
    primaries = _segment("const primaries", "const inactive")
    assert ".map((el) => ({selector: describe(el), text: (el.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 60)}))" in primaries
    monkeypatch.setattr(sweep, "pages", lambda ids: {"home": "/"})
    report = sweep.check_redesign(FakeBrowser(), "http://app", tmp_path, IDS, {"operator": "op", "editor": "ed"},
                                  FROZEN, only_context="light-desktop-1024")
    entry = report["redesign-light-desktop-1024-home"]
    assert entry["details"]["primaries"] == PRIMARIES
    assert entry["measures"]["primaries_over"] == 1
    assert entry["measures"]["section_scroll"] == 37


def test_the_old_sweep_shoots_1024_too() -> None:
    """The bar's captures for the owner: light and dark at 360, 768, 1024 and 1280 px."""
    assert sweep.WIDTHS == (360, 768, 1024, 1280)


def test_the_sweep_s_own_checks_keep_their_polls_and_clock() -> None:
    """The checks after the measures wait for a pack's banner to leave (`_pack_quiet`) and for a job's row to end:
    they need the polls and the real clock."""
    import inspect
    for check in (sweep.shoot, sweep.check_jobs_in_place):
        source = inspect.getsource(check)
        assert "HOLD_POLLS_INIT" not in source and "set_fixed_time" not in source


def test_the_held_polls_are_every_poll_of_the_panel_and_nothing_else() -> None:
    """A poll is an `hx-trigger` of `every <n>s` (the bar's list, a pack's banner, a job's row, card and summary, an
    import): each one in the templates matches POLL_TRIGGER, and nothing else does (a `load`, `intersect once`, an
    event): what loads with the page still loads. The init script cancels a matching request in
    `htmx:beforeRequest`, which htmx documents as cancellable: no request, no swap, no console error."""
    found = [(path.name, value) for path in TEMPLATES.rglob("*.html")
             for value in re.findall(r'hx-trigger(?:"\s*:\s*|=)"([^"]*)"', path.read_text())]
    polls = [(name, value) for name, value in found if re.search(r"\bevery\b", value)]
    assert len(polls) >= 5, polls
    assert len(found) > len(polls)
    for name, value in found:
        assert bool(re.search(sweep.POLL_TRIGGER, value)) == ((name, value) in polls), (name, value)
    held = sweep.HOLD_POLLS_INIT
    assert json.dumps(sweep.POLL_TRIGGER) in held
    assert "'htmx:beforeRequest'" in held and "event.preventDefault()" in held and "__sweepPollsHeld" in held


def test_the_layout_shift_keeps_what_moved_and_when() -> None:
    """The dry run's shift came in two sizes (about 92 or 145 thousandths) with nothing to tell why: each shift now
    keeps its time, its size and what moved (each source's rect before and after), and the page its first paint, so
    a run says which node moved and whether it was before the first paint."""
    init = sweep.LAYOUT_SHIFT_INIT
    assert "window.__sweepShift = 0;" in init and "if (!entry.hadRecentInput)" in init
    for part in ("__sweepShifts", "entry.sources", "previousRect", "currentRect", "entry.startTime",
                 "'first-contentful-paint'", "__sweepFirstPaint"):
        assert part in init, part
    assert "__sweepShifts" in sweep.SHIFT_DETAIL_JS and "__sweepFirstPaint" in sweep.SHIFT_DETAIL_JS


def test_the_seed_s_times_come_from_one_clock() -> None:
    """Every time the seed writes is `now`, the one the browser's clock is fixed at: the relative dates read the
    same in every context and every run."""
    import inspect
    assert "now" in inspect.signature(sweep.seed).parameters
    for function in (sweep.seed, sweep.seed_builds, sweep.seed_knowledge):
        assert "datetime.now(" not in inspect.getsource(function), function.__name__


def test_the_sweep_imports_without_the_apps_configuration() -> None:
    """The sweep's driver runs without the app's environment (it hands one to the app it starts): importing a module that
    reads a required variable at import time stopped the whole sweep (2026-12-03, `from src.web import ACCENTS`)."""
    import os
    import subprocess
    import sys
    root = Path(__file__).resolve().parent.parent
    # What scripts/visual-sweep.sh gives the driver: MONGODB_URI and PYTHONPATH, nothing of the app's .env.
    env = {key: value for key, value in os.environ.items() if not key.startswith(("OIDC_", "SESSION_", "MONGODB_", "PTERODACTYL_"))}
    env.update(MONGODB_URI="mongodb://127.0.0.1:1", PYTHONPATH=str(root))
    result = subprocess.run([sys.executable, "-c", "import scripts.visual_sweep"], cwd=root, env=env, capture_output=True,
                            text=True, timeout=60)
    assert result.returncode == 0, result.stderr[-2000:]
