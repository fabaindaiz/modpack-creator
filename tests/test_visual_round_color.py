"""The visual round's colour on the dashboard (plan 2026-12-02-ronda-visual, task 6; d-7985ee-a2b193,
d-7985ee-f52fe3; spec REQ-1, REQ-2, REQ-3 and REQ-14).

What has a state shows it with more colour, never with colour alone: each attention card carries the edge of
its severity and the word for it, the count tiles carry the number, an icon and the `-soft` background of
their tone, and failure and warning have icons of their own. A state's edge is its own token, `-edge`, at
3:1 against `surface` and `raised` in every theme (the `-line` tokens are a soft box's border and do not get
there). Only the first attention card keeps its primary action: the others are secondary, so the dashboard
has one prominent button (REQ-14 with the tinted button counting, d-7985ee-f52fe3). Every class is written
whole, from a dict, where Tailwind sees it (`@source "../templates"`)."""
import ast
import re
from datetime import datetime, timedelta, timezone

import pytest
from beanie import PydanticObjectId

from src.model.jobs import Job
from tests._actors import OPERATOR
from tests.test_redesign_visual import (MACROS, balanced, contrast_pairs, failing_pairs, jinja_dict, macro_body,
                                        more_contrast_tokens)
from tests.test_visual_round_cards import STATE_TONES, concatenated_classes, render
from tests.test_web_base import FakeJobs, FakePterodactyl, FakeModpack, client, default_fakes
from tests.web_rules import TEMPLATES, accent_tokens, tokens

HOME = TEMPLATES / "home.html"
CLASS_LIST = re.compile(r"[a-z0-9:/.\-\[\]()%,]+")


def home_dict(name: str) -> dict:
    """A `{% set NAME = {...} %}` of home.html, read as the Python literal it is written as."""
    text = HOME.read_text()
    found = re.search(r"\{%-?\s*set\s+" + name + r"\s*=\s*(?=\{)", text)
    assert found, f"home.html no define {name}"
    inner, _ = balanced(text, found.end())
    value = ast.literal_eval("{" + inner + "}")
    assert isinstance(value, dict), name
    return value


def dashboard(failed: bool = True) -> str:
    """The dashboard of the usual doubles: Survival drifts (a warning), Creativo was never scanned and has no
    pack (two things to do), and, with `failed`, an update of Survival failed an hour ago (a failure)."""
    pterodactyl, modpack, jobs = default_fakes()
    linked = pterodactyl.servers[0]
    now = datetime.now(timezone.utc)
    failures = [Job.model_construct(id=PydanticObjectId(), kind="server_update", key=f"server:{linked.id}",
                                    payload={"server_id": str(linked.id), "dry_run": False}, status="failed",
                                    created_at=now - timedelta(hours=2), finished_at=now - timedelta(hours=1))]
    return client(OPERATOR, (pterodactyl, modpack, FakeJobs(jobs.jobs, failures if failed else []))).get("/").text


def section(text: str, id: str) -> str:
    found = re.search(rf'<section[^>]*id="{id}".*?</section>', text, re.S)
    assert found, id
    return found.group(0)


def tiles(text: str) -> list[tuple[set[str], str, str, str]]:
    """(classes, icon, number, label) of each count tile of the attention section."""
    strip = section(text, "atencion")
    found = re.search(r'<ul[^>]*aria-label="Resumen"[^>]*>(.*?)</ul>', strip, re.S)
    assert found, strip
    result = []
    for item in re.finditer(r'<li class="([^"]*)"[^>]*>(.*?)</li>', found.group(1), re.S):
        icon = re.search(r'<use href="[^"]*#([\w-]+)"', item.group(2))
        words = " ".join(re.sub(r"<[^>]+>", " ", item.group(2)).split())
        number, _, label = words.partition(" ")
        result.append((set(item.group(1).split()), icon.group(1) if icon else "", number, label))
    return result


def cards(text: str) -> list[str]:
    """Each attention card's markup, in order, the hidden ones too."""
    strip = section(text, "atencion")
    return re.findall(r'<li\b[^>]*class="[^"]*\bborder-line\b[^"]*"[^>]*>.*?</li>', strip, re.S)


# --- Severity: its tone, its icon, its word ----------------------------------------------------------------

def test_failure_and_warning_have_icons_of_their_own() -> None:
    severity = home_dict("SEVERITY")
    assert severity[0][0] != severity[1][0], severity
    badge_icons = jinja_dict(MACROS.read_text(), "BADGE_ICONS")
    for level, (icon, tone, word) in severity.items():
        # The card's badge draws the tone's icon: the severity's icon is that same one, never another.
        assert tone in STATE_TONES and badge_icons[tone] == icon, (level, icon, tone)
        assert word and word[0].isupper(), (level, word)
    assert [severity[n][1] for n in (0, 1)] == ["danger", "warning"]


def test_each_attention_card_has_the_edge_and_the_word_of_its_severity() -> None:
    found = cards(dashboard())
    assert len(found) == 4, found
    severity = home_dict("SEVERITY")
    expected = [severity[0], severity[1], severity[2], severity[3]]  # failed, drift, never scanned, no pack
    for card, (_, tone, word) in zip(found, expected):
        opening = re.match(r'<li\b[^>]*class="([^"]*)"', card)
        assert opening, card
        classes = set(opening.group(1).split())
        assert f"border-l-{tone}-edge" in classes, (tone, classes)
        assert word in card, (word, card)


def test_only_the_first_attention_card_keeps_its_primary_action() -> None:
    found = cards(dashboard())
    assert ["data-prominent" in card for card in found] == [True, False, False, False]
    assert section(dashboard(), "atencion").count("data-prominent") == 1


def test_the_first_card_is_primary_whatever_its_severity() -> None:
    found = cards(dashboard(failed=False))  # the drift comes first now
    assert ["data-prominent" in card for card in found] == [True, False, False]


# --- The count tiles -----------------------------------------------------------------------------------------

def test_the_tiles_show_a_number_an_icon_and_the_soft_background_of_their_tone() -> None:
    tones = home_dict("TILE_TONES")
    severity = home_dict("SEVERITY")
    found = tiles(dashboard())
    assert [number for _, _, number, _ in found] == ["1", "1", "2", "0"], found
    expected = [("danger", severity[0][0]), ("warning", severity[1][0]), ("info", severity[2][0]),
                ("inactive", "circle-check")]
    for (classes, icon, _, label), (tone, expected_icon) in zip(found, expected):
        assert set(tones[tone].split()) <= classes, (tone, classes)
        assert icon == expected_icon and label, (icon, label)
    assert {"bg-danger-soft", "bg-warning-soft", "bg-info-soft"} <= set().union(*(c for c, _, _, _ in found))


def test_a_tile_at_zero_takes_no_state_colour() -> None:
    """Nothing to count is not a state: «0 fallas» does not shout red."""
    danger = tiles(dashboard(failed=False))[0]
    assert danger[2] == "0" and set(home_dict("TILE_TONES")["inactive"].split()) <= danger[0], danger


def test_a_server_in_sync_counts_in_its_tile() -> None:
    pterodactyl, modpack, jobs = default_fakes()
    linked = pterodactyl.servers[0]
    calm = (FakePterodactyl([linked], {str(linked.id): "✅ coincide"}), modpack, jobs)
    found = tiles(client(OPERATOR, calm).get("/").text)
    assert [number for _, _, number, _ in found] == ["0", "0", "0", "1"], found
    assert set(home_dict("TILE_TONES")["success"].split()) <= found[3][0]


def test_every_tile_tone_is_whole_literal_classes_with_its_soft_background() -> None:
    text = HOME.read_text()
    tones = home_dict("TILE_TONES")
    assert set(tones) == {*STATE_TONES, "inactive"}
    for tone, value in tones.items():
        assert f'"{value}"' in text and all(CLASS_LIST.fullmatch(c) for c in value.split()), value
        assert ("bg-subtle" if tone == "inactive" else f"bg-{tone}-soft") in value.split(), (tone, value)


# A string that starts a colour utility and ends in a dash, joined to something: half a class. An id's prefix
# («server-card-» ~ id) is not one.
HALF_CLASS = re.compile(r"""["'](?:[\w-]+:)*(?:bg|text|border(?:-[lrtbxy])?|ring|outline|divide|fill|stroke)-"""
                        r"""[^"'\s]*["']\s*~|~\s*["']-[^"'\s]*["']""")


def test_home_builds_no_class_out_of_pieces() -> None:
    text = HOME.read_text()
    assert not [c for c in re.findall(r'class="([^"]*)"', text) if "~" in c]
    assert not HALF_CLASS.findall(text)
    for planted in ('{% set edge = "border-l-" ~ tone %}', '{{ "bg-" ~ tone ~ "-soft" }}', '{{ tone ~ "-soft" }}'):
        assert HALF_CLASS.findall(planted), planted
    assert not HALF_CLASS.findall('ui.card("server-card-" ~ row.server.id, SERVER_COLS)')


# --- The -edge tokens ------------------------------------------------------------------------------------------

EDGE_PAIRS = {(f"{tone}-edge", base, 3.0) for tone in STATE_TONES for base in ("surface", "raised")}


def test_the_edges_are_in_the_contrast_matrix() -> None:
    assert EDGE_PAIRS <= set(contrast_pairs())


def palettes() -> dict[str, dict[str, str]]:
    return {"claro": tokens(False), "oscuro": tokens(True),
            "claro, más contraste": more_contrast_tokens(False), "oscuro, más contraste": more_contrast_tokens(True),
            "claro, verde": accent_tokens(False, "green"), "oscuro, verde": accent_tokens(True, "green")}


@pytest.mark.parametrize("theme", list(palettes()))
def test_each_edge_reaches_3_to_1_on_surface_and_raised(theme: str) -> None:
    palette = palettes()[theme]
    assert all(f"{tone}-edge" in palette for tone in STATE_TONES), sorted(palette)
    failing = {pair for pair in failing_pairs(palette, theme) if "-edge/" in pair}
    assert not failing, failing


def test_a_line_token_planted_as_an_edge_fails() -> None:
    light = tokens(False)
    planted = {**light, **{f"{tone}-edge": light[f"{tone}-line"] for tone in STATE_TONES}}
    assert {pair for pair in failing_pairs(planted, "claro") if "-edge/" in pair}


def test_the_panel_edges_take_the_edge_tokens() -> None:
    edges = jinja_dict(MACROS.read_text(), "PANEL_TONES")
    for tone in STATE_TONES:
        assert f"border-l-{tone}-edge" in edges[tone].split(), (tone, edges[tone])


# --- The chip ------------------------------------------------------------------------------------------------

def test_the_chip_is_the_icon_on_its_soft_square() -> None:
    html = render('{{ ui.chip("server") }}')
    chip = re.match(r'\s*<span class="([^"]*)">\s*<svg[^>]*>\s*<use href="[^"]*#server"', html)
    assert chip and html.rstrip().endswith("</span>"), html
    assert {"bg-accent-soft", "text-accent-ink", "size-7"} <= set(chip.group(1).split()), html
    green = re.match(r'\s*<span class="([^"]*)">', render('{{ ui.chip("circle-check", "success") }}'))
    assert green and {"bg-success-soft", "text-success"} <= set(green.group(1).split())


def test_the_panel_and_the_empty_state_draw_their_chip_with_the_macro() -> None:
    text = MACROS.read_text()
    for name in ("panel", "empty_body"):
        body = macro_body(text, name)
        assert "chip(" in body and "size-7" not in body, name
    chip_tones = jinja_dict(text, "CHIP_TONES")
    assert chip_tones["accent"].split() == ["bg-accent-soft", "text-accent-ink"]
    assert not concatenated_classes(macro_body(text, "chip"))
