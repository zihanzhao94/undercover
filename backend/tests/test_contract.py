from pathlib import Path

from fastapi.routing import APIRoute

from backend.main import app

ROOT = Path(__file__).resolve().parents[2]


def test_every_operation_has_an_id_and_a_one_line_docstring():
    routes = [route for route in app.routes if isinstance(route, APIRoute)]
    assert routes
    for route in routes:
        assert route.operation_id, route.path
        doc = (route.endpoint.__doc__ or "").strip()
        assert doc, route.path
        assert "\n" not in doc, route.path


def test_no_operation_has_an_optional_input():
    schema = app.openapi()
    models = schema["components"]["schemas"]
    for path, methods in schema["paths"].items():
        for operation in methods.values():
            for parameter in operation.get("parameters", []):
                assert parameter["required"], (path, parameter["name"])
            body = operation.get("requestBody")
            if body:
                assert body["required"], path
                name = body["content"]["application/json"]["schema"]["$ref"]
                model = models[name.split("/")[-1]]
                assert set(model["required"]) == set(model["properties"]), path


def test_no_source_mentions_the_answer_key():
    sources = [
        path
        for folder in ("backend", "agent")
        for path in (ROOT / folder).rglob("*")
        if path.is_file()
        and path.suffix in {".py", ".md"}
        and "tests" not in path.parts
    ]
    assert sources
    for path in sources:
        assert "evals" not in path.read_text(encoding="utf-8"), path
