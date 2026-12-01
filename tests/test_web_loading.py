"""Lo que sigue esperando a Modrinth dentro de la petición dice que carga (O6, dueño 2026-10-21): las
actualizaciones de un pack, la comparación de dos builds y la vista previa de una actualización
tardan hasta ~15 s. Sin script ni style inline (CSP, d-7985ee-491c83): un atributo que lee app.js, o
el indicador de htmx con su regla en app.css. Cómo se ve lo mira el barrido visual."""
import re
from pathlib import Path

from tests._actors import EDITOR, OPERATOR
from tests.test_web_home import calm_fakes, strip
from tests.test_web_base import BUNDLE_ID, FakeChecks, T0, client as home_client
from tests.test_web_modpacks import setup as modpacks_setup
from tests.test_web_servers import SERVER_ID, setup as servers_setup

ROOT = Path(__file__).resolve().parent.parent


def tag_with(text: str, needle: str) -> str:
    """The opening tag that holds `needle`."""
    found = re.search(r"<(a|button|select|p|input)\b[^>]*" + re.escape(needle) + r"[^>]*>", text)
    assert found, f"no tag with {needle!r}"
    return found.group(0)


def test_the_pack_searches_its_updates_with_a_job_not_a_slow_page() -> None:
    """O9 D6 (owner, 2026-10-26): the button queues the check and opens its page with the progress."""
    client, _, _ = modpacks_setup()
    text = client.get(f"/modpacks/{BUNDLE_ID}").text
    button = text[text.index(f'hx-post="/modpacks/{BUNDLE_ID}/actualizaciones/buscar?abrir=1"'):]
    assert button[button.index(">") + 1:].startswith("Buscar actualizaciones de mods")
    assert f'href="/modpacks/{BUNDLE_ID}/actualizaciones" data-loading' not in text


def test_comparing_two_builds_says_it_is_loading_once_sent() -> None:
    client, _, _ = modpacks_setup()
    text = client.get(f"/modpacks/{BUNDLE_ID}").text
    form = text[text.index(f'action="/modpacks/{BUNDLE_ID}/builds/compare"'):]
    form = form[:form.index("</form>")]
    assert 'data-loading="Comparando…"' in tag_with(form, 'type="submit"')


def test_the_dashboard_s_links_to_the_updates_say_they_are_loading() -> None:
    from src.model.modpack.update_check import AvailableUpdate, UpdateCheck

    check = UpdateCheck.model_construct(bundle_id=BUNDLE_ID, build_number=3, checked_at=T0, error=None, updates=[
        AvailableUpdate(project_id="a", from_version="1", to_version="2")])
    text = home_client(EDITOR, calm_fakes(), FakeChecks({BUNDLE_ID: check})).get("/").text
    link = tag_with(strip(text), f'href="/modpacks/{BUNDLE_ID}/actualizaciones"')
    assert 'data-loading="Cargando…"' in link
    other = [m.group(0) for m in re.finditer(rf'<a [^>]*href="/modpacks/{BUNDLE_ID}/actualizaciones"[^>]*>', text)]
    assert other and all("data-loading=" in tag for tag in other)


def test_another_build_s_preview_shows_that_it_loads() -> None:
    """The preview itself is the indicator (owner, 2026-12-01): a separate «Cargando cambios…» said it
    twice on first load and kept a blank line the rest of the time. While another build loads, what
    the preview shows is dimmed by its `htmx-request` (app.css), with no new text."""
    client, _ = servers_setup(OPERATOR)
    text = client.get(f"/servers/{SERVER_ID}").text
    select = tag_with(text, f'hx-get="/servers/{SERVER_ID}/update/preview" hx-trigger="change"')
    assert 'hx-indicator="#update-preview"' in select
    assert 'id="update-preview-loading"' not in text
    dialog = text.split('id="update-dialog-direct"', 1)[1].split("</dialog>", 1)[0]
    assert dialog.count("Cargando cambios…") == 1
    preview = re.search(r'<div id="update-preview"[^>]*>', text)
    assert preview is not None and "dim-while-loading" in preview.group(0) and "style=" not in preview.group(0)
    # The first load's «Cargando cambios…» is never dimmed: at half opacity muted text falls under
    # 4.5:1 (F1 review of the indicator fix). It is in the DOM from page load, inside a closed
    # dialog, so a `role="status"` on it was never announced; what the container's
    # `aria-live="polite"` announces is the preview once it arrives (F1 review). It carries its own
    # marker, `data-first-load`, and no role.
    first = re.search(r"<p\b[^>]*>Cargando cambios…</p>", dialog)
    assert first and "data-first-load" in first.group(0), "el primer aviso lleva data-first-load"
    assert 'role="status"' not in first.group(0), "el primer aviso no es un status: nunca se anunciaba"
    assert 'aria-live="polite"' in preview.group(0)
    assert re.search(r"opacity\s*:", dim_rule()), "la vista previa se atenúa mientras carga, salvo el primer aviso"


def dim_rule() -> str:
    """The body of the preview's dim rule; fails when the whole container is dimmed, first load included."""
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "src/web/assets/app.css").read_text(), flags=re.S)
    assert not re.search(r"\.dim-while-loading\.htmx-request\s*\{", css), "se atenúa el contenedor entero, aviso incluido"
    rule = re.search(r"\.dim-while-loading\.htmx-request\s*>\s*:not\(\[data-first-load\]\)\s*\{([^}]*)\}", css)
    assert rule, "la regla de atenuar no exime solo a [data-first-load]"
    return rule.group(1)


def test_the_preview_s_own_warnings_dim_while_another_build_loads() -> None:
    """F1 review: keyed on `role="status"`, the exemption left the preview's own warnings (`data-unexplained`
    and `data-bridged`, both `role="status"`) crisp while another build loaded, as if they applied to the
    new choice. Only the first-load line is exempt; every block of the preview, a single one too (the
    `preview_note`), is a child the rule dims."""
    assert re.search(r"opacity\s*:", dim_rule())
    body = (ROOT / "src/web/templates/servers/_preview_body.html").read_text()
    warnings = re.findall(r"<div data-(?:unexplained|bridged)\b[^>]*>", body)
    assert len(warnings) == 2 and all('role="status"' in tag for tag in warnings), warnings
    assert "data-first-load" not in body, "nada de la vista previa queda fuera de la atenuación"


def test_the_indicator_keeps_its_place() -> None:
    """Hidden until its request runs, but always taking its place (F1, P7): with `display: none` the
    content below jumped when the request began and again when it ended."""
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "src/web/assets/app.css").read_text(), flags=re.S)
    rules = {selector.strip(): body for selector, body in re.findall(r"([^{}]*\.htmx-indicator[^{}]*)\{([^}]*)\}", css)}
    assert rules, "app.css no tiene reglas para .htmx-indicator"
    assert not any(re.search(r"display\s*:", body) for body in rules.values()), \
        "el indicador no debe usar display: ocupa su lugar siempre, con visibility"
    assert re.search(r"visibility\s*:\s*hidden", rules.get(".htmx-indicator", ""))
    running = next((body for selector, body in rules.items()
                    if ".htmx-request .htmx-indicator" in selector and ".htmx-request.htmx-indicator" in selector), "")
    assert re.search(r"visibility\s*:\s*visible", running), "durante la petición el indicador se ve"


def test_app_js_says_a_slow_page_is_loading_and_puts_it_back_when_the_browser_returns() -> None:
    js = (ROOT / "src/web/static/app.js").read_text()
    assert "a[data-loading]" in js and "button[data-loading]" in js and "aria-busy" in js
    # Back from the slow page, a page from the browser's cache shows the link as it was.
    assert "pageshow" in js and "persisted" in js


def test_a_server_jobs_result_is_brought_into_view_when_it_arrives() -> None:
    """«Escanear ahora», «Simular» and «Importar» answer at the top of the page, far from the button
    (O9 user-walk, A13): the place says so and app.js scrolls to it on that swap."""
    page = (ROOT / "src/web/templates/servers/detail.html").read_text()
    for slot in ("scan-job", "install-job", "import-job"):  # under each button (O9 D7)
        assert re.search(rf'id="{slot}"[^>]*data-reveal', page)
    js = (ROOT / "src/web/static/app.js").read_text()
    assert "[data-reveal]" in js and "scrollIntoView" in js


def test_the_live_search_says_it_is_searching() -> None:
    """With Modrinth slow nothing showed for seconds (O9 user-walk, W5, A12): htmx's indicator, as
    the update preview."""
    client, _, _ = modpacks_setup()
    text = client.get(f"/modpacks/{BUNDLE_ID}").text
    field = tag_with(text, 'id="search-q"')
    assert 'hx-indicator="#search-loading"' in field
    indicator = tag_with(text, 'id="search-loading"')
    assert 'class="htmx-indicator' in indicator and 'role="status"' in indicator
    after = text[text.index('id="search-loading"'):]
    assert after[after.index(">") + 1:].startswith("Buscando en Modrinth…")


def test_the_search_indicator_shares_the_hint_s_row() -> None:
    """Owner, 2026-12-01: the indicator now keeps its place, so on a line of its own it left a blank
    line under the hint. It sits at the end of the hint's row, and drops below it only when narrow."""
    client, _, _ = modpacks_setup()
    text = client.get(f"/modpacks/{BUNDLE_ID}").text
    row = re.search(r'<div class="([^"]*)">\s*<p class="[^"]*">Solo resultados para [^<]*</p>\s*'
                    r'<p id="search-loading"[^>]*>Buscando en Modrinth…</p>\s*</div>', text)
    assert row, "el indicador no comparte la fila de «Solo resultados para …»"
    classes = row.group(1).split()
    assert {"flex", "flex-wrap", "justify-between"} <= set(classes)


def test_an_upload_says_how_far_it_is() -> None:
    """A Prism zip of up to 1 GiB took minutes with a disabled button and nothing else (O9 user-walk,
    W11, A11): the button says the share sent, from htmx's upload progress."""
    from tests.test_web_import import setup as import_setup

    client, _ = import_setup()
    text = client.get("/modpacks/importar").text
    form = text[text.index('hx-encoding="multipart/form-data"'):]
    form = form[:form.index("</form>")]
    assert 'data-progress="Subiendo…"' in tag_with(form, 'type="submit"')
    js = (ROOT / "src/web/static/app.js").read_text()
    assert "htmx:xhr:progress" in js and "button[data-progress]" in js
