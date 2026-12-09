"""The schema cut to one tag, and one operation as a markdown page (T11 of
`docs/superpowers/plans/2026-12-07-api-ia-p2.md`; d-7985ee-20ac69).

The whole schema is more than a tool of an AI agent returns at once, and the docs page needs JavaScript. A reader
asks `/openapi.json?tag=<tag>` for one group of operations, with only the components they use, and each link of
`/llms.txt` opens `<docs>/op/<operationId>.md`, made here from the same schema. Nothing here is written by hand: a
change to a route shows in both."""
import copy
import json
import re
from typing import Any, Optional

REF = re.compile(r'"\$ref":\s*"#/components/schemas/([^"]+)"')
# An error answer several operations share (i-7985ee-661163, `src/routers/v1/openapi.py` `share_errors`).
RESPONSE_REF = re.compile(r'"\$ref":\s*"#/components/responses/([^"]+)"')
METHODS = ("get", "post", "put", "patch", "delete")


def _refs(value: Any) -> set[str]:
    return set(REF.findall(json.dumps(value)))


def tag_schema(schema: dict[str, Any], tag: Optional[str] = None,
               operation: Optional[str] = None) -> Optional[dict[str, Any]]:
    """The schema with only the operations of `tag` (or the one `operation`), the shared error answers they point to,
    and the component schemas both reach; None when no operation matches."""
    def wanted(op: dict[str, Any]) -> bool:
        return (tag is None or tag in op.get("tags", [])) and (operation is None or op.get("operationId") == operation)

    paths: dict[str, Any] = {}
    for path, item in schema.get("paths", {}).items():
        kept = {method: op for method, op in item.items() if method in METHODS and wanted(op)}
        if kept:
            paths[path] = kept
    if not paths:
        return None
    every = schema.get("components", {}).get("schemas", {})
    answers = schema.get("components", {}).get("responses", {})
    shared = {name: answers[name] for name in sorted(set(RESPONSE_REF.findall(json.dumps(paths)))) if name in answers}
    if operation is not None:
        # One operation shares with nothing: its answers go back in place, as short as before they were shared.
        paths = {path: {method: {**op, "responses": {status: shared.get(str(answer.get("$ref", "")).rsplit("/", 1)[-1],
                                                                         answer)
                                                     for status, answer in op.get("responses", {}).items()}}
                        for method, op in item.items()}
                 for path, item in paths.items()}
        shared = {}
    needed: set[str] = set()
    todo = _refs(paths) | _refs(shared)
    while todo:
        name = todo.pop()
        if name in needed or name not in every:
            continue
        needed.add(name)
        todo |= _refs(every[name])
    part = {key: value for key, value in schema.items() if key not in ("paths", "components", "tags")}
    part["paths"] = copy.deepcopy(paths)
    components = {key: value for key, value in schema.get("components", {}).items()
                  if key not in ("schemas", "responses")}
    components["schemas"] = {name: every[name] for name in sorted(needed)}
    if shared:
        components["responses"] = shared
    part["components"] = copy.deepcopy(components)
    used = {name for item in paths.values() for op in item.values() for name in op.get("tags", [])}
    known = [t for t in schema.get("tags", []) if t.get("name") in used]
    part["tags"] = known or [{"name": name} for name in sorted(used)]
    return part


def _type(value: dict[str, Any]) -> str:
    """A short type for a reader: `Lock`, `string`, `array of ModRow`, `"a" | "b"`, `integer | null`."""
    if "$ref" in value:
        return str(value["$ref"]).rsplit("/", 1)[-1]
    if "enum" in value:
        return " | ".join(json.dumps(v, ensure_ascii=False) for v in value["enum"])
    for key in ("anyOf", "oneOf"):
        if key in value:
            return " | ".join(_type(v) for v in value[key])
    if value.get("type") == "array":
        return f"array of {_type(value.get('items', {}))}"
    found = value.get("type", "any")
    if "pattern" in value:
        found += f" (`{value['pattern']}`)"
    return str(found)


def _cell(text: Any) -> str:
    return " ".join(str(text or "").split()).replace("|", "\\|")


def _properties(schema: dict[str, Any], every: dict[str, Any]) -> list[str]:
    """One line per property of a body's schema, a reference followed once."""
    if "$ref" in schema:
        name = str(schema["$ref"]).rsplit("/", 1)[-1]
        schema = every.get(name, {})
    if schema.get("type") == "array":
        return [f"An array of {_type(schema.get('items', {}))}."]
    required = set(schema.get("required", []))
    lines = [f"- `{name}` ({_type(value)}{', required' if name in required else ''}): "
             f"{_cell(value.get('description', ''))}".rstrip(": ")
             for name, value in schema.get("properties", {}).items()]
    if schema.get("additionalProperties") is False:
        lines.append("- Any other field is refused (422 `invalid_request`).")
    return lines


def operation_page(schema: dict[str, Any], operation_id: str, schema_path: str) -> Optional[str]:
    """One operation as markdown: route, description, marks, parameters, body and answers. None for an unknown id."""
    found = next(((method, path, op) for path, item in schema.get("paths", {}).items()
                  for method, op in item.items() if method in METHODS and op.get("operationId") == operation_id), None)
    if found is None:
        return None
    method, path, op = found
    every = schema.get("components", {}).get("schemas", {})
    tag = (op.get("tags") or [""])[0]
    lines = [f"# {operation_id}", "", f"`{method.upper()} {path}` · tag `{tag}`", ""]
    if op.get("summary"):
        lines += [f"**{op['summary']}**", ""]
    lines += [op.get("description", "").strip(), ""]
    areas = op.get("x-areas") or {}
    access = op.get("x-access", "")
    if areas:
        access += " (" + ", ".join(f"{area}: {level}" for area, level in areas.items()) + ")"
    dangerous = op.get("x-dangerous-for-key") or []
    lines += ["## Marks", "", f"- x-access: {access}", f"- x-safety: {', '.join(op.get('x-safety', []))}",
              f"- x-dangerous-for-key: {'; '.join(dangerous) if dangerous else 'none'}", ""]
    parameters = op.get("parameters", [])
    if parameters:
        lines += ["## Parameters", "", "| Name | In | Type | Required | Description |", "|---|---|---|---|---|"]
        for parameter in parameters:
            value = parameter.get("schema", {})
            default = f" Default: `{json.dumps(value['default'])}`." if "default" in value else ""
            lines.append(f"| `{parameter['name']}` | {parameter['in']} | {_cell(_type(value))} | "
                         f"{'yes' if parameter.get('required') else 'no'} | "
                         f"{_cell(parameter.get('description', ''))}{default} |")
        lines.append("")
    body = op.get("requestBody")
    if body:
        lines += ["## Body", ""]
        for media, content in body.get("content", {}).items():
            lines.append(f"`{media}`, {_type(content.get('schema', {}))}"
                         f"{' (required)' if body.get('required') else ''}:")
            lines += [""] + _properties(content.get("schema", {}), every) + [""]
    lines += ["## Answers", ""]
    shared = schema.get("components", {}).get("responses", {})
    for status, answer in op.get("responses", {}).items():
        # A shared answer is said where the reader is: its words, not a reference to follow.
        answer = shared.get(str(answer.get("$ref", "")).rsplit("/", 1)[-1], answer) if "$ref" in answer else answer
        shapes = [f"{media}: {_type(content.get('schema', {}))}" for media, content in answer.get("content", {}).items()]
        headers = ", ".join(f"`{name}`" for name in answer.get("headers", {}))
        lines.append(f"- `{status}`: {_cell(answer.get('description', ''))}"
                     + (f" ({'; '.join(shapes)})" if shapes else "")
                     + (f" Headers: {headers}." if headers else ""))
    lines += ["", f"The JSON schema of this operation, with every type named here: `{schema_path}?operation={operation_id}`.",
              ""]
    return "\n".join(lines)
