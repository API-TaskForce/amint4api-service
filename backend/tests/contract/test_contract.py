"""The code is the contract: same operations, parameters, inputs, outputs and errors (T005)."""

from pathlib import Path

import pytest
import yaml

CONTRACT = yaml.safe_load(
    (Path(__file__).parents[3] / "specs/002-extraction-service/contracts/openapi.yaml").read_text(encoding="utf-8")
)
PREFIX = "/api/v1"

# Operations of the contract that are still to be written. This list can only get shorter.
PENDING = {
    "listProviders",
    "listProviderKeys",
    "saveProviderKey",
    "deleteProviderKey",
    "listAccessKeys",
    "createAccessKey",
    "revokeAccessKey",
    "createExtraction",
    "listExtractions",
    "getExtraction",
    "cancelExtraction",
    "listDatasheets",
    "uploadDatasheet",
    "getDatasheet",
    "updateDatasheet",
    "deleteDatasheet",
    "uploadVersion",
    "getVersion",
    "downloadVersion",
    "listFacts",
    "listCollections",
    "createCollection",
    "getCollection",
    "updateCollection",
    "deleteCollection",
    "addToCollection",
    "removeFromCollection",
    "downloadCollection",
    "getProfile",
    "adminModerateDatasheet",
    "adminMarkReference",
    "adminModerateCollection",
}


def operations(document, prefix=""):
    return {
        o["operationId"]: (path.removeprefix(prefix), method, o)
        for path, methods in document["paths"].items()
        for method, o in methods.items()
    }


EXPECTED = operations(CONTRACT)
DONE = sorted(EXPECTED.keys() - PENDING)


@pytest.fixture(scope="module")
def generated(app):
    return app.openapi()


def resolve(document, node):
    while "$ref" in node:
        target = document
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        node = target
    return node


def shape(document, schema, output):
    """What matters of a schema: fields, which ones are required, and types. An output always has all its
    fields, so there `required` is not compared."""
    schema = resolve(document, schema)
    if "allOf" in schema:
        merged = {"type": "object", "properties": {}, "required": []}
        for part in schema["allOf"]:
            part = resolve(document, part)
            merged["properties"] |= part.get("properties", {})
            merged["required"] += part.get("required", [])
        schema = merged
    options = schema.get("anyOf") or schema.get("oneOf")
    if options:
        found = [shape(document, o, output) for o in options]
        return ("null", *[f for f in found if f != "null"]) if "null" in found else tuple(found)
    kind = schema.get("type")
    if isinstance(kind, list):
        return ("null", *[shape(document, {**schema, "type": k}, output) for k in kind if k != "null"])
    if kind == "array":
        return [shape(document, schema["items"], output)]
    if kind == "object" and "properties" in schema:
        fields = {k: shape(document, v, output) for k, v in schema["properties"].items()}
        return fields if output else (fields, sorted(schema.get("required", [])))
    if "enum" in schema or "const" in schema:
        return sorted(str(v) for v in schema.get("enum", [schema.get("const")]) if v is not None)
    return kind


def test_the_pending_list_is_exact(generated):
    done = operations(generated).keys()
    assert done - EXPECTED.keys() == set(), "operations that are not in the contract"
    assert EXPECTED.keys() - done == PENDING


@pytest.mark.parametrize("name", DONE)
def test_operation(generated, name):
    path, method, expected = EXPECTED[name]
    got_path, got_method, got = operations(generated, PREFIX)[name]
    assert (got_path, got_method) == (path, method)
    assert got["tags"] == expected["tags"] and got["summary"] == expected["summary"]

    def parameters(document, operation):
        found = [resolve(document, p) for p in operation.get("parameters", [])]
        return sorted((p["name"], p["in"], p.get("required", False)) for p in found)

    assert parameters(generated, got) == parameters(CONTRACT, expected)
    assert got["responses"].keys() == expected["responses"].keys()

    def body(document, operation):
        content = operation.get("requestBody", {}).get("content", {})
        return {t: shape(document, c["schema"], output=False) for t, c in content.items()}

    assert body(generated, got) == body(CONTRACT, expected)
    for status, response in expected["responses"].items():
        if status[0] not in "45":
            content = resolve(CONTRACT, response).get("content", {})
            got_content = got["responses"][status].get("content", {})
            assert got_content.keys() == content.keys()
            for kind, c in content.items():
                assert shape(generated, got_content[kind]["schema"], True) == shape(CONTRACT, c["schema"], True)
