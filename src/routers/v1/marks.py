"""Marks on each operation of the schema, for an agent choosing what to call (T7 of
`docs/superpowers/plans/2026-12-07-api-ia-p2.md`; d-7985ee-1fb8db): who may call it (`x-access`, `x-areas`), what it
does to the state (`x-safety`) and what of it no API key may ask (`x-dangerous-for-key`).

They are hints, in the vocabulary of MCP's `ToolAnnotations`: the services still decide every request. Access is
derived from what decides it, `KEY_METHODS` and `OPERATOR_METHODS`, through the service methods each endpoint calls;
safety from the method, the body (a PUT of an array replaces a collection) and the answers, and for a POST from
`REPEATABLE_POSTS`, which its description's «Safe to repeat» sentence explains (T15). The dangerous parts are written here, and tests/test_operation_marks.py keeps
them equal to the inventory's requests, run against the routes."""
import ast
import inspect
import textwrap
from typing import Any, Callable, Optional

from fastapi import FastAPI
from fastapi.routing import APIRoute, iter_route_contexts

from src.library.auth.roles import OPERATOR_METHODS
from src.library.auth.scopes import AREA_NAMES, KEY_METHODS

# What of an operation answers 403 `dangerous_action` to any key (d-7985ee-a6964a, 058658, 658aa9): a person does it
# in the panel.
DANGEROUS_FOR_KEY: dict[str, list[str]] = {
    "bundle_update": [
        "`version`", "`loader`", "`loader_version` once set", "`secondary_loaders`",
        "`pins` below the version in use, with `confirm_downgrade`",
        "`server_decisions` that make client-only a mod the build in force or a linked server runs",
    ],
    "bundle_via": ["`confirm_via`"],
    "pin_set": ["a version below the one in use, with `confirm_downgrade`"],
    "pack_replace": ["a list without a mod the build in force or a linked server runs, or an active bridge"],
    "project_remove": ["a mod the build in force or a linked server runs, or an active bridge"],
    "build_approve": ["`recommend` for a build older than the one in force"],
    "build_recommend": ["a build older than the one in force"],
}


# The POST operations a second identical request leaves as the first did (T15), each for the reason its description's
# «Safe to repeat» sentence gives; every other POST says «Not safe to repeat» (tests/test_openapi.py keeps the two
# equal). Read from the services: a natural `key`, the one active job per key of `JobDatabase.enqueue`, an add that
# skips what is there, a state set or checked against `rev`.
REPEATABLE_POSTS: frozenset[str] = frozenset({
    "note_create", "knowledge_mark",
    "modpack_catalog",
    "project_add", "knowledge_join", "server_import_confirm", "server_import_local",
    "build_approve", "bundle_via", "knowledge_status", "knowledge_withdraw",
    "modpack_resolve", "project_create_many", "server_scan", "server_scan_job",
})


def service_calls(endpoint: Optional[Callable[..., Any]]) -> set[str]:
    """`Class.method` of every call `<param>.<method>(...)` in the endpoint's body whose receiver is a parameter
    annotated with a class of `src.services`."""
    if endpoint is None:
        return set()
    function = inspect.unwrap(endpoint)
    classes = {name: p.annotation for name, p in inspect.signature(function).parameters.items()
               if inspect.isclass(p.annotation) and p.annotation.__module__.startswith("src.services")}
    found = set()
    for node in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(function)))):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id in classes):
            found.add(f"{classes[node.func.value.id].__name__}.{node.func.attr}")
    return found


def access(endpoint: Callable[..., Any]) -> tuple[str, dict[str, str]]:
    """(`x-access`, `x-areas`): `operator` for an operator's action or one closed to other keys (only a key marked as
    operator reaches it, d-7985ee-734fba), `any-key` when no method asks for an area, else the highest level with
    each area's."""
    calls = service_calls(endpoint)
    rules = [KEY_METHODS[c] for c in calls if c in KEY_METHODS]
    if any(c in OPERATOR_METHODS for c in calls) or any(rule.level is None for rule in rules):
        return "operator", {}
    areas: dict[str, str] = {}
    for rule in rules:
        for area in rule.areas:
            name = AREA_NAMES[area]
            if rule.level == "edit" or areas.get(name) is None:
                areas[name] = rule.level or "read"
    if not areas:
        return "any-key", {}
    return ("edit" if "edit" in areas.values() else "read"), areas


def replaces_collection(method: str, op: dict[str, Any]) -> bool:
    """A PUT whose body is an array replaces a whole collection, and can drop several items at once
    (d-7985ee-d9648d); a PUT that sets one item (a pin, a rule, a link) takes an object or no body."""
    if method != "put":
        return False
    content = op.get("requestBody", {}).get("content", {})
    return any(media.get("schema", {}).get("type") == "array" for media in content.values())


def safety(method: str, op: dict[str, Any]) -> list[str]:
    """`x-safety`, from the method, the body and the answers."""
    operation_id, responses = op["operationId"], op.get("responses", {})
    if method == "get":
        return ["read-only", "idempotent"]
    found = []
    if "202" in responses:
        found.append("queues-job")
    if "201" in responses or operation_id.endswith("_create"):
        found.append("creates")
    if method == "delete" or replaces_collection(method, op):
        found.append("destructive")
    if method in ("put", "patch", "delete") or (method == "post" and operation_id in REPEATABLE_POSTS):
        found.append("idempotent")
    return found or ["writes"]


def add_marks(app: FastAPI, schema: dict[str, Any], operation_id: Callable[[APIRoute], str]) -> dict[str, Any]:
    """Mark every operation of `schema` (the app's, whose ids `operation_id` gives), in place, and return it."""
    endpoints = {}
    for context in iter_route_contexts(app.routes):
        route = context.original_route
        if isinstance(route, APIRoute) and route.include_in_schema:
            endpoints[operation_id(route)] = route.endpoint
    for item in schema.get("paths", {}).values():
        for method, op in item.items():
            endpoint = endpoints.get(op.get("operationId", ""))
            if endpoint is None:
                continue
            try:
                level, areas = access(endpoint)
            except (OSError, TypeError):
                # No source to read (a lambda, an image of .pyc files): say so rather than guess, and never fail the
                # schema (review of 2026-12-07).
                level, areas = "unknown", {}
            op["x-access"] = level
            if areas:
                op["x-areas"] = areas
            op["x-safety"] = safety(method, op)
            op["x-dangerous-for-key"] = DANGEROUS_FOR_KEY.get(op["operationId"], [])
    return schema


def install_marks(app: FastAPI, operation_id: Callable[[APIRoute], str]) -> None:
    """Make `app.openapi()` answer the schema with its marks; FastAPI caches it, so they are added once."""
    build = app.openapi

    def openapi() -> dict[str, Any]:
        cached = app.openapi_schema is not None
        schema = build()
        return schema if cached else add_marks(app, schema, operation_id)

    app.openapi = openapi  # type: ignore[method-assign]
