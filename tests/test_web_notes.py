"""A note is written in a dialog (O8 tanda 2, P1 of d-7985ee-a68b5c; user-walk N7, N8, N14).

The dialog opens in #note-dialog, outside the page's lists, so no redraw of #mods takes a half-written
note. Its form carries a draft key (app.js keeps the draft in localStorage) and an idempotency key.
Saving answers the note into its list, out of band, and closes the dialog.
"""
import html
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Optional

import pytest

from src.library.notes import ERROR_MAX, SECRET_PATTERNS, cut_error, mask_secrets

from src.model.modpack.note import NoteTarget
from src.model.users import Actor
from tests._actors import EDITOR
from src.model.pterodactyl import PterodactylServer
from tests.test_web_modpacks import BUNDLE_ID, HTMX, build, note, setup_all


class Notes:
    """NoteService for the panel: what it was asked to write, and the note it answers."""

    def __init__(self) -> None:
        self.notes: list[Any] = []
        self.asked: list[dict[str, Any]] = []
        self.created: list[tuple[Any, ...]] = []
        self.edited: list[tuple[Any, ...]] = []
        self.archived: list[tuple[Any, ...]] = []

    async def find(self, bundle_id: str, **filters: Any) -> list[Any]:
        self.asked.append(filters)
        return self.notes

    async def create(self, bundle_id: str, target: NoteTarget, verdict: str, text: str, error: Optional[str],
                     server_id: Optional[str], key: str, actor: Actor) -> Any:
        self.created.append((bundle_id, target, verdict, text, error, server_id, key, actor))
        return note(verdict, text, build_number=target.build_number, project_id=target.project_id,
                    version_id=target.version_id, version_number=target.version_number)

    async def get(self, note_id: str, *, actor: Any = None) -> Any:
        return note("fails", "antes", build_number=15)

    async def edit(self, note_id: str, verdict: str, text: str, error: Optional[str], rev: int, actor: Actor) -> Any:
        self.edited.append((note_id, verdict, text, rev, actor))
        return note(verdict, text, build_number=15)

    async def archive(self, note_id: str, actor: Actor, archived: bool = True) -> Any:
        self.archived.append((note_id, archived, actor))
        return note(build_number=15, archived=archived)


def notes_setup() -> tuple[Any, Notes, Any, Any]:
    import main
    from dependency_injector import providers
    client, modpack, _, _, ptero = setup_all()
    notes = Notes()
    main.container.noteService.override(providers.Object(notes))
    return client, notes, modpack, ptero


def dialog_tag(text: str) -> str:
    return text.split("<dialog")[1].split(">")[0]


def test_add_note_opens_the_dialog_outside_mods() -> None:
    client, _, _, ptero = notes_setup()
    ptero.servers = [PterodactylServer.model_construct(id="srv1", name="Survival", bundle_id=str(BUNDLE_ID),
                                                       is_suspended=False, status=None)]
    response = client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"build": 15}, headers=HTMX)
    text = response.text
    assert response.status_code == 200 and "data-autoopen" in dialog_tag(text)
    assert "Nota sobre el build 15" in text and 'name="verdict"' in text and "Survival" in text
    page = client.get(f"/modpacks/{BUNDLE_ID}").text
    assert page.index('id="note-dialog"') > page.index("</main>")


def test_the_dialog_warns_about_secrets_and_size() -> None:
    client, _, _, _ = notes_setup()
    text = client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"mod": "P1", "version": "v-P1", "numero": "1.0"},
                      headers=HTMX).text
    assert "Nota sobre Sodium 1.0" in text
    assert "No pegues contraseñas; los tokens y las IPs se ocultan." in text
    assert "Si pasa de 64 KiB se guardan el principio y el final." in text


def test_the_size_notice_reacts_to_what_is_pasted() -> None:
    """Review of tanda 2: the 64 KiB notice was fixed text. The error field carries its limits and a notice,
    hidden until app.js sees a paste over the limit and says how much is cut (P2 of d-7985ee-a68b5c); without
    JavaScript the fixed text still says it."""
    from pathlib import Path
    client, _, _, _ = notes_setup()
    text = client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"build": 15}, headers=HTMX).text
    assert 'data-error-limit="65536" data-error-head="49152" data-error-tail="16384"' in text
    notice = text[text.index("data-error-over"):]
    notice = notice[:notice.index("</p>")]
    assert "hidden" in notice and 'role="status"' in notice
    assert "Este error pasa de 64 KiB: se guardarán el principio y el final, sin unos" in text
    assert '<span data-error-cut></span> KB del medio.' in text
    js = (Path(__file__).resolve().parent.parent / "src/web/static/app.js").read_text()
    assert "textarea[data-error-limit]" in js and "[data-error-over]" in js and "[data-error-cut]" in js
    # Review of 2026-10-30: the KB cut round up, as the server's (cut_error): never «unos 0 KB».
    size = js[js.index("function errorSize"):]
    size = size[:size.index("\n  }\n")]
    assert "Math.ceil((length - kept) / 1024)" in size and "Math.round" not in size


# Masking shrinks an IP (raw over the limit, masked under) and grows a short token (raw under, masked over).
SHRINKS = "1.2.3.4 " * 9000     # 72000 characters; masked «*** » x 9000 = 36000
GROWS = "token=a " * 7000       # 56000 characters; masked «token=*** » x 7000 = 70000


def _error_field(text: str) -> str:
    field = text[text.index('<textarea name="error"'):]
    return field[:field.index(">")]


def test_the_panel_masks_with_the_servers_patterns_before_it_counts() -> None:
    """Roadmap: the panel counted a pasted error before masking its secrets and the server after (an IP becomes
    ***), so with secrets the notice differed. The field carries the server's own patterns (one source) and
    masking with them as app.js does gives the server's text: the same verdict and the same KB cut."""
    client, _, _, _ = notes_setup()
    field = _error_field(client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"build": 15}, headers=HTMX).text)
    patterns = json.loads(html.unescape(field.split("data-error-mask='")[1].split("'")[0]))

    def panel_masks(text: str) -> str:  # what app.js does: every match becomes its group 1 then ***
        for source, flags in patterns:
            text = re.sub(source, r"\1***", text, flags=re.IGNORECASE if "i" in flags else 0)
        return text

    for text in (SHRINKS, GROWS, "--accessToken eyJ.a /203.0.113.7:5 https://discord.com/api/webhooks/1/x v1.20.1"):
        assert panel_masks(text) == mask_secrets(text)
        length = len(panel_masks(text))
        _, cut = cut_error(mask_secrets(text))
        assert (length > ERROR_MAX) == (cut > 0)
    js = (Path(__file__).resolve().parent.parent / "src/web/static/app.js").read_text()
    size = js[js.index("function errorSize"):]
    size = size[:size.index("\n  }\n")]
    assert "maskedError(field)" in size and "field.value" not in size


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's count")
@pytest.mark.parametrize("text", [SHRINKS, GROWS], ids=["masked-shrinks", "masked-grows"])
def test_the_panels_notice_runs_to_the_servers_verdict(text: str, tmp_path: Path) -> None:
    """app.js's own errorSize, run in node over a stand-in field: shown exactly when the server cuts, with its
    KB."""
    client, _, _, _ = notes_setup()
    dialog = client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"build": 15}, headers=HTMX).text
    attrs = dict(re.findall(r"(data-error-[a-z]+)=(?:\"([^\"]*)\"|'[^']*')", _error_field(dialog)))
    mask = _error_field(dialog).split("data-error-mask='")[1].split("'")[0]
    attrs["data-error-mask"] = html.unescape(mask)
    js = (Path(__file__).resolve().parent.parent / "src/web/static/app.js").read_text()
    start = js.index("  // An error over the limit says")
    functions = js[start:js.index("  document.addEventListener('input'", start)]
    harness = tmp_path / "count.js"
    harness.write_text(functions + """
var attrs = %s;
var cut = {textContent: ''};
var notice = {hidden: true, querySelector: function () { return cut; }};
var field = {value: %s, getAttribute: function (name) { return attrs[name]; },
             parentElement: {querySelector: function () { return notice; }}};
errorSize(field);
console.log(JSON.stringify({shown: !notice.hidden, cut: cut.textContent}));
""" % (json.dumps(attrs), json.dumps(text)))
    run = subprocess.run(["node", str(harness)], capture_output=True, text=True, timeout=30, check=True)
    panel = json.loads(run.stdout)
    _, server_cut = cut_error(mask_secrets(text))
    assert panel["shown"] == (server_cut > 0)
    if server_cut:
        assert panel["cut"] == str(server_cut)


def _js_masks(texts: list[str], tmp_path: Path) -> list[str]:
    """app.js's own maskedError, run in node with SECRET_PATTERNS as the field carries them."""
    js = (Path(__file__).resolve().parent.parent / "src/web/static/app.js").read_text()
    start = js.index("  // An error over the limit says")
    functions = js[start:js.index("  document.addEventListener('input'", start)]
    harness = tmp_path / "mask.js"
    harness.write_text(functions + """
var mask = %s;
console.log(JSON.stringify(%s.map(function (value) {
  return maskedError({value: value, getAttribute: function () { return mask; }});
})));
""" % (json.dumps(json.dumps(SECRET_PATTERNS)), json.dumps(texts)))
    run = subprocess.run(["node", str(harness)], capture_output=True, text=True, timeout=30, check=True)
    return list(json.loads(run.stdout))


# Python's re is Unicode-aware for \b \d \w and case folding; JavaScript without the u flag is ASCII.
NON_ASCII = [
    "ñtoken=abc",                    # ñ is a word character only to Unicode: \b before «token» differs
    "ip ١٩٢.١٦٨.٠.١ here",           # Arabic-Indic digits are \d only to Unicode
    "toKen=abc",                # KELVIN SIGN folds to k only under Unicode case folding
    "x ٣1.2.3.4 y",                  # an Arabic-Indic digit before an IP: the lookbehind sees \d or not
]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's masking")
def test_the_server_masks_non_ascii_as_the_panel_does(tmp_path: Path) -> None:
    """Review: Python compiled SECRET_PATTERNS Unicode-aware and the panel reads them ASCII, so on non-ASCII
    input the server masked what the panel did not (or the reverse) and the size notice drifted. Both read
    them ASCII."""
    assert _js_masks(NON_ASCII, tmp_path) == [mask_secrets(text) for text in NON_ASCII]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node to run app.js's count")
def test_a_browser_without_lookbehind_counts_raw_and_still_keeps_the_draft(tmp_path: Path) -> None:
    """Review: Safari < 16.4 rejects the IP pattern's lookbehind with a SyntaxError in new RegExp. Out of
    maskedError it escaped into the input listener before the draft was saved. Now any failure of the masking
    counts the raw text, and the draft is kept."""
    attrs = {"data-error-limit": "10", "data-error-head": "4", "data-error-tail": "2",
             "data-error-mask": json.dumps(SECRET_PATTERNS)}
    js = (Path(__file__).resolve().parent.parent / "src/web/static/app.js").read_text()
    start = js.index("  function draftKey")
    functions = js[start:js.index("  // A plain form marked data-submit-on-change", start)]
    harness = tmp_path / "old.js"
    harness.write_text("""
var RealRegExp = RegExp;
RegExp = function (source, flags) {
  if (source.indexOf('(?<') >= 0) { throw new SyntaxError('Invalid regular expression: invalid group'); }
  return new RealRegExp(source, flags);
};
var listeners = {};
var document = {addEventListener: function (type, f) { (listeners[type] = listeners[type] || []).push(f); }};
function Element() {}
var stored = {};
var localStorage = {setItem: function (k, v) { stored[k] = v; }, getItem: function (k) { return stored[k] || null; },
                    removeItem: function (k) { delete stored[k]; }};
""" + functions + """
var attrs = %s;
var cut = {textContent: ''};
var notice = {hidden: true, querySelector: function () { return cut; }};
var field = Object.create(Element.prototype);
field.value = %s; field.name = 'error';
field.getAttribute = function (name) { return attrs[name]; };
field.parentElement = {querySelector: function () { return notice; }};
field.matches = function () { return true; };
var form = {getAttribute: function () { return 'b:build-15'; }, querySelectorAll: function () { return [field]; }};
field.closest = function () { return form; };
var masked = maskedError(field);
errorSize(field);
listeners.input.forEach(function (f) { f({target: field}); });
console.log(JSON.stringify({masked: masked, shown: !notice.hidden, cut: cut.textContent, draft: stored['draft:b:build-15'] || null}));
""" % (json.dumps(attrs), json.dumps("1.2.3.4 token=a")))
    run = subprocess.run(["node", str(harness)], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert out["masked"] == "1.2.3.4 token=a"  # the raw text, all of it: no half-masked count
    assert out["shown"] is True and out["cut"] == "1"
    assert json.loads(out["draft"]) == {"error": "1.2.3.4 token=a"}


def test_the_form_carries_a_draft_key_and_an_idempotency_key() -> None:
    client, _, _, _ = notes_setup()
    first = client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"build": 15}, headers=HTMX).text
    second = client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"build": 15}, headers=HTMX).text
    assert f'data-draft="{BUNDLE_ID}:build-15"' in first
    key = first.split('name="key" value="')[1].split('"')[0]
    assert len(key) >= 16 and key not in second


def test_saving_answers_the_note_into_its_list_and_closes() -> None:
    client, notes, _, _ = notes_setup()
    response = client.post(f"/modpacks/{BUNDLE_ID}/notas", headers=HTMX, data={
        "build": "15", "verdict": "fails", "text": "pantalla negra", "error": "", "server": "", "key": "k-123"})
    text = response.text
    assert response.status_code == 200
    assert f'id="notes-build-15" hx-swap-oob="afterbegin"' in text and "pantalla negra" in text
    assert '<div id="note-dialog" hx-swap-oob="innerHTML"></div>' in text
    (bundle_id, target, verdict, said, error, server_id, key, actor) = notes.created[0]
    assert (bundle_id, target.build_number, verdict, said, error, server_id, key, actor) == (
        str(BUNDLE_ID), 15, "fails", "pantalla negra", None, None, "k-123", EDITOR)


def test_editing_and_archiving_answer_the_note_in_place() -> None:
    client, notes, _, _ = notes_setup()
    dialog = client.get("/notas/6adf6b88ebaffc9461992693/editar", headers=HTMX).text
    assert 'name="rev" value="0"' in dialog and "antes" in dialog
    edited = client.post("/notas/6adf6b88ebaffc9461992693", headers=HTMX,
                         data={"verdict": "works", "text": "ya anda", "error": "", "rev": "0"}).text
    assert "ya anda" in edited and 'hx-swap-oob="outerHTML"' in edited and notes.edited[0][1:4] == ("works", "ya anda", 0)
    archived = client.post("/notas/6adf6b88ebaffc9461992693/archivar", headers=HTMX).text
    assert "Nota archivada." in archived and "Deshacer" in archived and notes.archived[0][1] is True


def test_the_first_note_saved_takes_the_empty_state_away() -> None:
    """Review of tanda 2: a new note showed next to «Todavía no hay notas.». The empty state has an id, and
    saving deletes it out of band."""
    client, notes, modpack, _ = notes_setup()
    modpack.builds = [build(15)]
    page = client.get(f"/modpacks/{BUNDLE_ID}/builds/15").text
    assert '<p id="notes-build-15-empty" class="text-sm text-muted">Sin notas. Agrega una con «Agregar nota».</p>' in page
    saved = client.post(f"/modpacks/{BUNDLE_ID}/notas", headers=HTMX, data={
        "build": "15", "verdict": "fails", "text": "pantalla negra", "error": "", "server": "", "key": "k-1"}).text
    assert '<p id="notes-build-15-empty" hx-swap-oob="delete"></p>' in saved


def test_the_build_page_offers_add_note() -> None:
    client, _, modpack, _ = notes_setup()
    modpack.builds = [build(15)]
    text = client.get(f"/modpacks/{BUNDLE_ID}/builds/15").text
    assert f'hx-get="/modpacks/{BUNDLE_ID}/notas/nueva?build=15"' in text and 'id="notes-build-15"' in text


def test_a_draft_is_per_version() -> None:
    """Final review, important 5: a draft of 1.6.4 came back in 1.7.2's dialog."""
    client, _, _, _ = notes_setup()
    one = client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"mod": "P1", "version": "v164", "numero": "1.6.4"}, headers=HTMX).text
    two = client.get(f"/modpacks/{BUNDLE_ID}/notas/nueva", params={"mod": "P1", "version": "v172", "numero": "1.7.2"}, headers=HTMX).text
    keys = [text.split('data-draft="')[1].split('"')[0] for text in (one, two)]
    assert keys[0] != keys[1] and keys[0].endswith("v164")
