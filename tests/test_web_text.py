"""How the panel shortens text that does not fit (F1, P8 of the redesign).

A version is cut in the middle, never at the end: `0.5.13+mc1.20.1` keeps its start and its end,
which is where versions differ. The full value stays in `title` and in the text for screen readers.
"""
import re

from src.web import middle_ellipsis
from tests.test_web_modpacks import BUNDLE_ID, card, row, setup

# Real versions from tests/fixtures/modrinth (Sodium and Iris).
SODIUM = "mc1.21.11-0.8.15-beta.1-fabric"
IRIS = "1.10.8+1.21.11-fabric"


def test_middle_ellipsis_keeps_both_ends() -> None:
    assert middle_ellipsis("1.20.1-0.5.13+mc1.20.1", 14) == "1.20.1-…1.20.1"
    cut = middle_ellipsis(SODIUM, 20)
    assert len(cut) == 20 and cut.startswith("mc1.21.11-") and cut.endswith("-fabric") and "…" in cut


def test_middle_ellipsis_leaves_short_values() -> None:
    assert middle_ellipsis("0.5.13", 14) == "0.5.13"
    assert middle_ellipsis("x" * 18) == "x" * 18


def test_version_cells_cut_in_the_middle() -> None:
    client, modpack, _ = setup()
    modpack.rows = [row("P1", "Sodium", build_version=SODIUM, newer_version=IRIS)]
    sodium = card(client.get(f"/modpacks/{BUNDLE_ID}").text, "P1")
    [cell] = re.findall(r'<span class="[^"]*font-mono[^"]*" title="([^"]*)">(.*?)</span>\s*</summary>', sodium, re.S)
    title, inner = cell
    full = f"{SODIUM} → {IRIS}"
    assert title == full
    assert f'<span class="sr-only">{full}</span>' in inner
    shown = re.findall(r'<span[^>]*aria-hidden="true"[^>]*>(.*?)</span>', inner, re.S)
    assert shown and all("…" in text and SODIUM not in text for text in shown)
    for text in shown:  # both ends of the build's version stay visible
        assert text.strip().startswith("mc1.21") and "abric → 1.10" in text and text.strip().endswith("bric")
    assert "truncate" not in re.search(r'<span class="([^"]*font-mono[^"]*)" title=', sodium).group(1)  # type: ignore[union-attr]
