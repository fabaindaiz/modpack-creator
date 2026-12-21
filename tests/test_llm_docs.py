"""A schema per tag, and a markdown page per operation, for a reader with a small context (T11 of
`docs/superpowers/plans/2026-12-07-api-ia-p2.md`; d-7985ee-20ac69).

The whole schema is about 230 KB, more than a tool of Claude Code returns. `/openapi.json?tag=<tag>` answers only that
tag's operations and the components they use. Each link of `/llms.txt` points to `/docs/op/<operationId>.md`, a page
made from the schema that needs no JavaScript (llmstxt.org asks for markdown). Both behind the same credential as the
schema."""
import json
import re
import pytest

from tests.test_openapi import answers, client, operations, schema, with_session

# What a reader takes in one go (T11): a tag's schema under 80 KB, one operation's under 20 KB. The modpack tag is
# over it; its own limit only goes down (the error answers each operation repeated are shared since 2026-12-09,
# `components/responses`, i-7985ee-661163). Raised, each time by what an approved task added: from 145_000 by
# T12's pages (d-7985ee-3560bf), `limit` and `before` on `bundle_find` and `build_find` and the 422 `bundle_find` now
# answers, about 1.6 KB; by T14 and T15, the six response examples (about 5 KB, kept to the fields that say something)
# and the repeat sentence of each POST (the per-403 `WWW-Authenticate` header was left out to save 11 KB); and by T13,
# a description for every property of an answer, which also took `mod_list`, the largest operation (with its T14
# example), past 20 KB. From here both only go down again (plan 2026-12-08-api-ia-p3). Down on 2026-12-09 by the error
# answers shared (i-7985ee-661163): the modpack tag from 172.5 KB to 122.4 KB; what keeps it over 80 KB is its
# properties' descriptions and its examples. One operation alone shares with nothing, so `mod_list` stays as it was.
LIMIT = 80_000
# Raised by 1.5 KB and 1 KB for the lock's notice of an omitted dependency (d-7985ee-960cf1).
# Raised by 1 KB for what every error says of itself (request_id, error_type, debug: d-7985ee-4a7337), in the shared
# error answer, kept to one line each.
LIMITS = {"modpack": 125_500}
OPERATION_LIMIT = 27_500
REF = re.compile(r'"\$ref":\s*"#/components/schemas/([^"]+)"')
RESPONSE_REF = re.compile(r'"\$ref":\s*"#/components/responses/([^"]+)"')
PAGE_LINK = re.compile(r"\]\((/docs/op/([a-z0-9_]+)\.md)\)")


def tags() -> list[str]:
    return sorted({tag for _, _, op in operations(schema()) for tag in op.get("tags", [])})


@pytest.mark.parametrize("tag", tags())
def test_a_tag_answers_only_its_operations_with_every_component_they_use(tag: str) -> None:
    answer = with_session(client()).get("/openapi.json", params={"tag": tag})
    assert answer.status_code == 200
    part = answer.json()
    ops = operations(part)
    assert ops and all(op.get("tags", [None])[0] == tag for _, _, op in ops)
    assert {op["operationId"] for _, _, op in ops} == {op["operationId"] for _, _, op in operations(schema())
                                                       if tag in op.get("tags", [])}
    text = json.dumps(part)
    assert set(REF.findall(text)) <= set(part["components"]["schemas"]), "a $ref that does not resolve"
    # The shared error answers (i-7985ee-661163): those its operations point to, and only those.
    assert set(RESPONSE_REF.findall(text)) == set(part["components"].get("responses", {}))
    assert len(answer.content) < LIMITS.get(tag, LIMIT), len(answer.content)
    assert [t["name"] for t in part.get("tags", [])] == [tag]


def test_an_operation_answers_only_itself_and_what_it_uses() -> None:
    session = with_session(client())
    spec = schema()
    for _, _, op in operations(spec):
        answer = session.get("/openapi.json", params={"operation": op["operationId"]})
        part = answer.json()
        assert [o["operationId"] for _, _, o in operations(part)] == [op["operationId"]]
        assert set(REF.findall(answer.text)) <= set(part["components"]["schemas"])
        assert set(RESPONSE_REF.findall(answer.text)) == set(part["components"].get("responses", {}))
        # Back inline, each answer whole: what the whole schema says, read where it lives (review of e99665c).
        assert operations(part)[0][2]["responses"] == answers(spec, op), op["operationId"]
        assert len(answer.content) < OPERATION_LIMIT, (op["operationId"], len(answer.content))


def test_an_unknown_tag_is_a_404() -> None:
    answer = with_session(client()).get("/openapi.json", params={"tag": "nope"})
    assert answer.status_code == 404 and answer.json()["code"] == "not_found"


def test_without_a_tag_the_schema_is_whole() -> None:
    whole = with_session(client()).get("/openapi.json").json()
    assert len(operations(whole)) == len(operations(schema()))


def test_every_link_of_llms_txt_is_a_markdown_page_of_its_operation() -> None:
    session = with_session(client())
    links = PAGE_LINK.findall(session.get("/llms.txt").text)
    ids = {op["operationId"] for _, _, op in operations(schema())}
    assert links and {op_id for _, op_id in links} <= ids
    for path, op_id in sorted(set(links)):
        page = session.get(path)
        assert page.status_code == 200, path
        assert page.headers["content-type"].startswith("text/markdown"), path
        assert page.text.startswith(f"# {op_id}\n"), path


def op_page(op_id: str) -> str:
    return with_session(client()).get(f"/docs/op/{op_id}.md").text


def test_a_page_says_the_route_the_marks_the_parameters_the_body_and_every_answer() -> None:
    spec = schema()
    ops = {op["operationId"]: (method, path, op) for method, path, op in operations(spec)}
    method, path, op = ops["pin_set"]
    page = op_page("pin_set")
    assert f"`{method.upper()} {path}`" in page
    assert op["description"].split(".")[0] in page
    assert f"x-access: {op['x-access']}" in page and "x-dangerous-for-key" in page
    for parameter in op["parameters"]:
        assert f"`{parameter['name']}`" in page
    assert "## Body" in page
    for status, answer in answers(spec, op).items():
        # A shared answer (i-7985ee-661163) is read where it lives: the page says its words, not a reference.
        assert f"`{status}`: {" ".join(answer["description"].split())[:60]}" in page, status


def test_every_operation_has_its_page_and_an_unknown_one_is_a_404() -> None:
    session = with_session(client())
    for _, _, op in operations(schema()):
        assert session.get(f"/docs/op/{op['operationId']}.md").status_code == 200, op["operationId"]
    assert session.get("/docs/op/nope.md").status_code == 404


def test_without_a_credential_a_page_and_a_tag_are_401() -> None:
    anonymous = client()
    assert anonymous.get("/docs/op/bundle_find.md").status_code == 401
    assert anonymous.get("/openapi.json", params={"tag": "modpack"}).status_code == 401
