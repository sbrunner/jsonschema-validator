# Copyright (c) 2024-2027, Camptocamp SA
# SPDX-License-Identifier: BSD-2-Clause

import json
from pathlib import Path
from typing import Any

import pytest
import requests
import ruamel.yaml
import yaml

import jsonschema_validator


def test_validate_ruamel() -> None:
    """Test."""
    ruamel_yaml = ruamel.yaml.YAML()
    errors, _data = jsonschema_validator.validate(
        "test.yaml",
        ruamel_yaml.load(
            """
root:
  - 8
  - test: 8
  - toto: 8""",
        ),
        {
            "type": "object",
            "properties": {
                "root": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"test": {"type": "string"}},
                        "required": ["test"],
                    },
                },
            },
        },
    )
    assert errors == [
        "-- test.yaml:3:3 root.0: 8 is not of type 'object' (rule: properties.root.items.type)",
        "-- test.yaml:4:5 root.1.test: 8 is not of type 'string' (rule: properties.root.items.properties.test.type)",
        "-- test.yaml:5:5 root.2: 'test' is a required property (rule: properties.root.items.required)",
    ]


def test_validate_yaml() -> None:
    """Test."""
    errors, _data = jsonschema_validator.validate(
        "test.yaml",
        yaml.load(
            """
root:
  - 8
  - test: 8
  - toto: 8""",
            Loader=yaml.SafeLoader,
        ),
        {
            "type": "object",
            "properties": {
                "root": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"test": {"type": "string"}},
                        "required": ["test"],
                    },
                },
            },
        },
    )
    assert errors == [
        "-- test.yaml root.0: 8 is not of type 'object' (rule: properties.root.items.type)",
        "-- test.yaml root.1.test: 8 is not of type 'string' (rule: properties.root.items.properties.test.type)",
        "-- test.yaml root.2: 'test' is a required property (rule: properties.root.items.required)",
    ]


def test_validate_deep() -> None:
    """Test."""
    errors, _data = jsonschema_validator.validate(
        "test.yaml",
        yaml.load(
            """
root:
  level2:
    test: 8""",
            Loader=yaml.SafeLoader,
        ),
        {
            "type": "object",
            "properties": {
                "root": {
                    "type": "object",
                    "properties": {
                        "level2": {
                            "type": "object",
                            "properties": {
                                "test": {"type": "string"},
                            },
                        },
                    },
                },
            },
        },
    )
    assert errors == [
        "-- test.yaml root.level2.test: 8 is not of type 'string' (rule: properties.root.properties.level2.properties.test.type)",
    ]


def test_default() -> None:
    """Test."""
    _errors, data = jsonschema_validator.validate(
        "test.yaml",
        {},
        {
            "type": "object",
            "properties": {
                "root": {
                    "default": "abc",
                },
            },
        },
        default=True,
    )
    assert data == {"root": "abc"}


def test_command_correct() -> None:
    """Test."""
    jsonschema_validator.main(["tests/correct.yaml"])


def test_command_wrong() -> None:
    """Test."""
    with pytest.raises(SystemExit) as result:
        jsonschema_validator.main(["tests/wrong.yaml"])
    assert result.value.code == 1, result.value


def test_bundled_metaschemas() -> None:
    """Test."""
    for uri in (
        "https://json-schema.org/draft/2020-12/schema",
        "http://json-schema.org/draft-07/schema#",
        "http://json-schema.org/draft-07/schema",
        "https://json-schema.org/draft/2019-09/schema",
    ):
        assert uri in jsonschema_validator.BUNDLED_METASCHEMAS, uri


def test_command_standard_metaschema_without_network(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Test.

    The standard meta-schemas are bundled, they must not be fetched.
    """

    def forbidden(*args: object, **kwargs: object) -> Any:
        raise AssertionError("The standard meta-schemas must not be fetched")

    monkeypatch.setattr(requests, "get", forbidden)

    for schema_uri in (
        "https://json-schema.org/draft/2020-12/schema",
        "http://json-schema.org/draft-07/schema#",
    ):
        schema_file = tmp_path / "schema.json"
        schema = {"$schema": schema_uri, "type": "object", "properties": {"test": {"type": "string"}}}
        schema_file.write_text(json.dumps(schema), encoding="utf-8")
        jsonschema_validator.main([str(schema_file)])


def test_command_unreachable_schema(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Test.

    The status code is reported to be able to tell an unreachable schema from an invalid file.
    """

    class Response:
        ok = False
        status_code = 403

    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: Response())

    schema_file = tmp_path / "schema.json"
    schema_file.write_text(
        json.dumps({"$schema": "https://example.com/schema.json", "type": "object"}),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as result:
        jsonschema_validator.main([str(schema_file)])
    assert result.value.code == 2, result.value
    assert "(HTTP 403)" in capsys.readouterr().out
