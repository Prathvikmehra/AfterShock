import hashlib
import json
from pathlib import Path

import pytest

from ingestion import (
    EmptyDocumentError,
    IngestionFailureReason,
    InvalidEncodingError,
    MalformedDocumentError,
    OversizedDocumentError,
    RelationshipOrigin,
    chunk_config,
    chunk_config_file,
    chunk_openapi,
    chunk_openapi_file,
)

SAMPLES = Path(__file__).parents[3] / "data" / "sample-workspace" / "v1.8"
OPENAPI = "openapi: 3.1.0\npaths:\n  /a:\n    get:\n"


def openapi(text: str, file_path: str = "api.yaml"):
    return chunk_openapi(text, file_path=file_path, service="checkout-service")


def config(text: str, file_path: str = "config.yaml"):
    return chunk_config(text, file_path=file_path)


def ranges(document):
    return [(c.start_line, c.end_line, c.heading_path) for c in document.chunks]


def links(document):
    return [(r.from_service, r.to_service) for r in document.relationships]


def test_sample_openapi() -> None:
    path = SAMPLES / "openapi" / "checkout-api.yaml"
    document = chunk_openapi_file(path, service="checkout-service")

    assert ranges(document) == [
        (12, 36, ("paths", "/checkouts", "post")),
        (38, 53, ("paths", "/checkouts/{checkoutId}", "get")),
        (56, 64, ("components", "schemas", "CheckoutRequest")),
        (65, 76, ("components", "schemas", "Checkout")),
    ]
    lines = path.read_text(encoding="utf-8").splitlines()
    for chunk in document.chunks:
        assert chunk.file_path == str(path)
        assert chunk.content == "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        assert chunk.content_hash == hashlib.sha256(chunk.content.encode()).hexdigest()

    assert links(document) == [
        ("checkout-service", "inventory-service"),
        ("checkout-service", "payment-adapter"),
    ]
    first = document.relationships[0]
    assert first.origin is RelationshipOrigin.SPECIFICATION
    assert first.reason == "Reserve stock before authorizing payment."
    assert first.evidence is document.chunks[0]


def test_sample_config() -> None:
    document = chunk_config_file(SAMPLES / "config" / "services.yaml")
    assert ranges(document) == [
        (3, 3, ("source_version",)),
        (5, 8, ("services", "checkout-service")),
        (9, 11, ("services", "payment-adapter")),
        (12, 15, ("services", "inventory-service")),
    ]
    assert document.relationships == ()


def test_identical_input_gives_identical_output() -> None:
    path = SAMPLES / "openapi" / "checkout-api.yaml"
    assert chunk_openapi_file(path, service="a") == chunk_openapi_file(path, service="a")
    text = (SAMPLES / "config" / "services.yaml").read_text(encoding="utf-8")
    assert config(text) == config(text)


def test_json_documents_keep_line_ranges() -> None:
    spec = {
        "openapi": "3.0.3",
        "paths": {"/a": {"get": {"x-service-dependencies": [{"service": "stock"}]}, "post": {}}},
        "components": {"schemas": {"A": {"type": "object"}}},
    }
    document = openapi(json.dumps(spec, indent="\t"), "api.json")
    assert ranges(document) == [
        (5, 11, ("paths", "/a", "get")),
        (12, 12, ("paths", "/a", "post")),
        (17, 19, ("components", "schemas", "A")),
    ]
    assert links(document) == [("checkout-service", "stock")]
    assert ranges(config('{"a": 1, "b": [2]}', "c.json")) == [(1, 1, ("a",)), (1, 1, ("b",))]


def test_ranges_leave_out_comments_and_blank_lines_behind_a_section() -> None:
    text = "a:\n  b: 1  # kept\n\n# about c\nc: 2\n# end\n...\n"
    assert ranges(config(text)) == [(1, 2, ("a",)), (5, 5, ("c",))]


def test_ranges_keep_block_text_and_aliases() -> None:
    text = "a: |\n  one\n  # text\n\nb: &b\n  - 1\nc:\n  - 2\n  - *b\nd: *b\ne:\nf: 'x\n  y'\n"
    assert ranges(config(text)) == [
        (1, 3, ("a",)),
        (5, 6, ("b",)),
        (7, 9, ("c",)),
        (10, 10, ("d",)),
        (11, 11, ("e",)),
        (12, 13, ("f",)),
    ]


def test_a_missing_value_ends_on_the_line_of_its_key() -> None:
    assert ranges(config("a: !x\n\nb: &b\n")) == [(1, 1, ("a",)), (3, 3, ("b",))]
    assert ranges(config("a:\n\n? b\n\n")) == [(1, 1, ("a",)), (3, 3, ("b",))]
    assert ranges(config("a:\n  ? b:\n")) == [(1, 2, ("a",))]


def test_openapi_ignores_keys_that_are_not_operations() -> None:
    text = "openapi: 3.0.0\npaths:\n  /a:\n    summary: s\n    parameters: []\n    get: {}\n"
    assert ranges(openapi(text)) == [(6, 6, ("paths", "/a", "get"))]
    assert openapi("openapi: 3.1.0\ncomponents: {}\n").chunks == ()


def test_document_cannot_choose_its_origin_or_link_to_itself() -> None:
    text = OPENAPI + (
        "      x-service-dependencies:\n"
        "        - {service: stock, origin: inferred}\n"
        "        - {service: checkout-service}\n"
    )
    [link] = openapi(text).relationships
    assert (link.to_service, link.origin, link.reason) == ("stock", "specification", None)


def test_config_links() -> None:
    text = """services:
  web:
    depends_on: [api, cache]
  api:
    depends_on: [api, stock, stock]
  stock:
    depends_on:
      db: {condition: healthy}
"""
    document = config(text)
    assert links(document) == [
        ("web", "api"),
        ("web", "cache"),
        ("api", "stock"),
        ("stock", "db"),
    ]
    assert {r.origin for r in document.relationships} == {RelationshipOrigin.CONFIGURATION}
    assert document.relationships[2].evidence.heading_path == ("services", "api")


def test_a_value_that_equals_a_service_name_is_not_a_link() -> None:
    text = """services:
  web:
    image: redis
    environment: {POSTGRES_USER: postgres, MODE: api}
    upstream: api
  api: {nested: {depends_on: [web]}}
  postgres: {}
  redis: {}
"""
    assert links(config(text)) == []


def test_services_that_are_not_a_mapping_stay_one_section() -> None:
    assert ranges(config("services:\n  - a\n  - b\n")) == [(1, 3, ("services",))]


def test_aliases_are_not_expanded() -> None:
    bomb = "a: &a [x, x]\n" + "".join(
        f"{b}: &{b} [{', '.join([f'*{a}'] * 9)}]\n"
        for a, b in zip("abcdefghijklm", "bcdefghijklmn", strict=True)
    )
    text = bomb + "services:\n  one: *n\n  two: &loop\n    - *loop\n"
    assert len(config(text).chunks) == 16


def test_tags_do_not_create_objects(tmp_path) -> None:
    target = tmp_path / "created"
    text = f"a: !!python/object/apply:pathlib.Path.touch ['{target}']\n"
    assert ranges(config(text)) == [(1, 1, ("a",))]
    assert not target.exists()


@pytest.mark.parametrize(
    "text, file_path, message",
    [
        ("a: [1\n", "c.yaml", "c.yaml:2: invalid YAML"),
        ("a: 1\n\tb: 2\n", "c.yaml", "c.yaml:2: invalid YAML"),
        ("a: \x00\n", "c.yaml", "c.yaml: invalid YAML"),
        ("a: 1\n---\nb: 2\n", "c.yaml", "invalid YAML"),
        ("a: *missing\n", "c.yaml", "invalid YAML"),
        ("a: 1\na: 2\n", "c.yaml", "c.yaml:2: duplicate key 'a'"),
        ("? [a]\n: 1\n", "c.yaml", "mapping key"),
        ("- a\n", "c.yaml", "top level"),
        ("services:\n  a:\n    depends_on: [{}]\n", "c.yaml", "c.yaml:3: depends_on"),
        ("a: " + "[" * 5000, "c.yaml", "c.yaml"),
        ('{"a": 1,}', "c.json", "c.json:1: invalid JSON"),
        ("a: 1\n", "c.json", "c.json:1: invalid JSON"),
        ('{"a": 1, "a": 2}', "c.json", "duplicate key"),
    ],
)
def test_malformed_config(text: str, file_path: str, message: str) -> None:
    with pytest.raises(MalformedDocumentError) as exc_info:
        config(text, file_path)
    assert exc_info.value.reason is IngestionFailureReason.MALFORMED_DOCUMENT
    assert message in str(exc_info.value)


@pytest.mark.parametrize(
    "text",
    [
        "swagger: '2.0'\npaths: {}\n",
        "paths: {}\n",
        OPENAPI + "      x-service-dependencies: stock\n",
        OPENAPI + "      x-service-dependencies: [{reason: no name}]\n",
        OPENAPI + "    get:\n",
    ],
)
def test_malformed_openapi(text: str) -> None:
    with pytest.raises(MalformedDocumentError):
        openapi(text)


@pytest.mark.parametrize("read", [openapi, config])
@pytest.mark.parametrize("text", ["", " \n\n", "# only a comment\n"])
def test_empty_documents(read, text: str) -> None:
    with pytest.raises(EmptyDocumentError):
        read(text)


def test_files_that_cannot_be_read(tmp_path) -> None:
    path = tmp_path / "c.yaml"
    path.write_bytes(b"a: \xff\n")
    with pytest.raises(InvalidEncodingError):
        chunk_config_file(path)
    with pytest.raises(InvalidEncodingError):
        chunk_openapi_file(path, service="a")
    with pytest.raises(OversizedDocumentError):
        chunk_config_file(path, max_bytes=3)
    with pytest.raises(OversizedDocumentError):
        chunk_config("a: 12345\n", file_path="c.yaml", max_bytes=3)


def test_invalid_arguments() -> None:
    with pytest.raises(ValueError, match="max_bytes"):
        chunk_config("a: 1\n", file_path="c.yaml", max_bytes=0)
    with pytest.raises(ValueError, match="service"):
        chunk_openapi(OPENAPI, file_path="api.yaml", service=" ")
