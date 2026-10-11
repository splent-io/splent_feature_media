"""The library raises the app's request cap to its own limit, and never lowers it."""

import pytest
from flask import Flask

from splent_io.splent_feature_media.config import DEFAULT_MAX_UPLOAD_SIZE, inject_config

MB = 1024 * 1024


@pytest.fixture
def app(monkeypatch):
    monkeypatch.delenv("MEDIA_MAX_UPLOAD_SIZE", raising=False)
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * MB
    return app


def test_the_default_raises_a_form_sized_cap(app):
    inject_config(app)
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
    inject_config(app)
    assert app.config["MAX_CONTENT_LENGTH"] == expected


def test_zero_lifts_the_cap(app, monkeypatch):
    monkeypatch.setenv("MEDIA_MAX_UPLOAD_SIZE", "0")
    inject_config(app)
    assert app.config["MAX_CONTENT_LENGTH"] is None


def test_a_smaller_limit_never_lowers_the_cap(app, monkeypatch):
    app.config["MAX_CONTENT_LENGTH"] = 200 * MB
    monkeypatch.setenv("MEDIA_MAX_UPLOAD_SIZE", "50M")
    inject_config(app)
    assert app.config["MAX_CONTENT_LENGTH"] == 200 * MB


def test_an_app_without_a_cap_keeps_none(app):
    app.config["MAX_CONTENT_LENGTH"] = None
    inject_config(app)
    assert app.config["MAX_CONTENT_LENGTH"] is None


def test_a_typo_keeps_the_default(app, monkeypatch):
    monkeypatch.setenv("MEDIA_MAX_UPLOAD_SIZE", "lots")
    inject_config(app)
    assert app.config["MAX_CONTENT_LENGTH"] == DEFAULT_MAX_UPLOAD_SIZE
