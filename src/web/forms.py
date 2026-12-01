"""A form that fails validation draws itself again with the error under its field (D5, F2).

htmx sends the id of the element that made the request as `HX-Trigger`: a form with an id knows
its own answer. The response replaces the whole form (`HX-Retarget`, `outerHTML`) with status 422;
app.js leaves a response that retargets alone. A request that does not come from that form (a
search hit posting to the same route) keeps the notice, which is also the last resort
(`INVALID_FORM`, src/web/__init__.py)."""
from fastapi import Request
from fastapi.responses import HTMLResponse

from src.model.users import Actor
from src.web import render


def comes_from(request: Request, form_id: str) -> bool:
    return request.headers.get("HX-Request") == "true" and request.headers.get("HX-Trigger") == form_id


def form_with_error(request: Request, template: str, actor: Actor, form_id: str, **context: object) -> HTMLResponse:
    """The form again, refused (422), to take the place of the form with id `form_id`."""
    response = render(request, template, actor, **context)
    response.status_code = 422
    response.headers["HX-Retarget"] = f"#{form_id}"
    response.headers["HX-Reswap"] = "outerHTML"
    return response
