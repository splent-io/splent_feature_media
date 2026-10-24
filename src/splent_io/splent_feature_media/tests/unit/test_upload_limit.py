"""The library raises the app's request cap to its own limit, and never lowers it."""

import tomllib
from pathlib import Path

import pytest
from flask import Flask

from splent_io.splent_feature_media.config import (
    DEFAULT_MAX_UPLOAD_SIZE,
    inject_config,
    raise_request_cap,
)

MB = 1024 * 1024
PYPROJECT = Path(__file__).resolve().parents[5] / "pyproject.toml"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.delenv("MEDIA_MAX_UPLOAD_SIZE", raising=False)
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * MB
    return app


def load(app):
    """What the framework runs: inject_config, then init_feature's step."""
    inject_config(app)
    raise_request_cap(app)


def test_the_default_raises_a_form_sized_cap(app):
    load(app)
    assert app.config["MAX_CONTENT_LENGTH"] == DEFAULT_MAX_UPLOAD_SIZE


@pytest.mark.parametrize(
    "value, expected",
    [
        ("250M", 250 * MB),
        ("1G", 1024 * MB),
        ("524288000", 524288000),
        ("2gb", 2048 * MB),
    ],
)
def test_the_limit_is_read_with_its_unit(app, monkeypatch, value, expected):
    monkeypatch.setenv("MEDIA_MAX_UPLOAD_SIZE", value)
    load(app)
    assert app.config["MAX_CONTENT_LENGTH"] == expected


def test_zero_lifts_the_cap(app, monkeypatch):
    monkeypatch.setenv("MEDIA_MAX_UPLOAD_SIZE", "0")
    load(app)
    assert app.config["MAX_CONTENT_LENGTH"] is None


def test_a_smaller_limit_never_lowers_the_cap(app, monkeypatch):
    app.config["MAX_CONTENT_LENGTH"] = 200 * MB
    monkeypatch.setenv("MEDIA_MAX_UPLOAD_SIZE", "50M")
    load(app)
    assert app.config["MAX_CONTENT_LENGTH"] == 200 * MB


def test_an_app_without_a_cap_keeps_none(app):
    app.config["MAX_CONTENT_LENGTH"] = None
    load(app)
    assert app.config["MAX_CONTENT_LENGTH"] is None


def test_a_typo_keeps_the_default(app, monkeypatch):
    monkeypatch.setenv("MEDIA_MAX_UPLOAD_SIZE", "lots")
    load(app)
    assert app.config["MAX_CONTENT_LENGTH"] == DEFAULT_MAX_UPLOAD_SIZE


def test_the_cap_follows_the_resolved_limit_over_a_stale_environment(app, monkeypatch):
    """A docker/.env merged before the product set 20M still says 100M,
    the default. The framework resolves the product's 20M right after
    inject_config, and the cap is raised to that, not to the 100M."""
    runtime = pytest.importorskip("splent_framework.params.runtime")
    schema = pytest.importorskip("splent_framework.params.schema")
    if not PYPROJECT.is_file():
        pytest.skip("an installed package ships no pyproject.toml")
    with open(PYPROJECT, "rb") as handle:
        declared = schema.read_pyproject("splent_feature_media", tomllib.load(handle))
    registry = runtime.ParamRegistry({"MEDIA_MAX_UPLOAD_SIZE": "20M"})
    registry.add(declared)
    app.extensions[runtime.PARAMS_KEY] = registry
    monkeypatch.setenv("MEDIA_MAX_UPLOAD_SIZE", "100M")

    inject_config(app)
    runtime.resolve_feature(app, "splent_io.splent_feature_media")
    raise_request_cap(app)

    assert app.config["MEDIA_MAX_UPLOAD_SIZE"] == 20 * MB
    assert app.config["MAX_CONTENT_LENGTH"] == 20 * MB
