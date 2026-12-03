"""Short text never splits over lines, and no word is cut in two (the owner, 2026-12-03, on the home page's columns:
«hay un fallo claro de columnas con mal ancho»; «un texto no debería nunca partirse en muchas líneas, sobre todo si
es corto»). The sweep counts both on every page: `wrapped_short` and `split_words`."""

import inspect

import scripts.visual_sweep as sweep

RETURN = ("return {small_targets, crowded, primaries, low_contrast, truncated, wrapped_labels, wrapped_short, "
          "split_words, section_scroll};")


def _segment(start: str, end: str) -> str:
    js: str = sweep.MEASURE_JS
    return js[js.index(start):js.index(end, js.index(start))]


def test_the_measure_returns_both_counts() -> None:
    assert RETURN in sweep.MEASURE_JS


def test_wrapped_short_counts_any_short_text_on_more_than_one_line() -> None:
    """Any element, not only labels: a table cell, a column of a card's line, a heading. Its whole text is at most
    24 characters, it is not a piece of a sentence (its block holds at most 40), and its text spans more than 1.6 ×
    its line-height. What `wrapped_labels` already counts is not counted twice."""
    short = _segment("const wrapped_short = [];", "const split_words = [];")
    assert "if (el.closest(LABELS)) continue;" in short
    assert "text.length === 0 || text.length > 24" in short
    assert "getComputedStyle(block).display.startsWith('inline')" in short
    assert "squash(block.textContent).length > 40" in short
    assert "range.getClientRects()" in short
    assert "bottom - top > 1.6 * line" in short


def test_split_words_counts_a_word_whose_letters_land_on_two_lines() -> None:
    """«Operato/r», «program/ado»: a column squeezed to nothing with `overflow-wrap: break-word` cuts a word anywhere.
    Every word of 2 to 20 characters is a range; more than one line top among its rects is a cut. A longer token (an id,
    a path) must break, or it widens the page."""
    split = _segment("const split_words = [];", "let section_scroll = 0;")
    assert "/\\S{2,}/g" in split
    assert "range.setStart(node, match.index);" in split
    assert "range.setEnd(node, match.index + match[0].length);" in split
    assert "tops.size > 1" in split
    assert "if (match[0].length > 20) continue;" in split


def test_the_redesign_counts_and_details_carry_both() -> None:
    """With text at 200 % a short text may take the lines it needs (HIG), as `wrapped_labels`; a word is never cut."""
    redesign = inspect.getsource(sweep.check_redesign)
    assert '"wrapped_short": 0 if context == TEXT_ZOOM else len(found["wrapped_short"])' in redesign
    assert '"split_words": len(found["split_words"])' in redesign
    assert '"wrapped_short": found["wrapped_short"][:DETAIL_LIMIT]' in redesign
    assert '"split_words": found["split_words"][:DETAIL_LIMIT]' in redesign
