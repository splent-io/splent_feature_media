"""[tool.splent.config_schema] says what config.py and the panel say.

The schema is what product:validate checks a product's value against and
what the framework resolves at boot, so its defaults are the ones
inject_config falls back to, every key of [tool.splent.config] is in it,
and what the settings panel edits is bound at runtime.
"""

import tomllib
from pathlib import Path

import pytest
from flask import Flask

from splent_io.splent_feature_media.config import inject_config

schema = pytest.importorskip("splent_framework.params.schema")

PYPROJECT = Path(__file__).resolve().parents[5] / "pyproject.toml"
PANEL = {
    "MEDIA_PUBLIC_GALLERY",
    "MEDIA_HOME_COUNT",
    "MEDIA_GALLERY_VIEW",
    "MEDIA_GALLERY_PAGE_SIZE",
    "MEDIA_SLIDESHOW_SECONDS",
    "MEDIA_UPLOAD_IN_GALLERY",
}


@pytest.fixture
def data():
    if not PYPROJECT.is_file():
        pytest.skip("an installed package ships no pyproject.toml")
    with open(PYPROJECT, "rb") as handle:
        return tomllib.load(handle)


@pytest.fixture
def declared(data):
    return schema.read_pyproject("splent_feature_media", data)


def test_the_schema_can_be_used(declared):
    assert declared.errors == []


def test_every_setting_is_declared(declared, data):
    assert set(declared.params) == set(data["tool"]["splent"]["config"])


def test_the_defaults_are_the_ones_inject_config_keeps(declared, monkeypatch):
    for key in declared.params:
        monkeypatch.delenv(key, raising=False)
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
    inject_config(app)
    for key, param in declared.params.items():
        assert param.default == app.config[key], key


def test_the_panel_settings_are_bound_at_runtime(declared):
    runtime = {k for k, p in declared.params.items() if p.bind == "runtime"}
    assert runtime == PANEL


def test_a_size_that_is_not_one_is_refused(declared):
    with pytest.raises(schema.ParamError, match="got '20Q'"):
        declared.params["MEDIA_MAX_UPLOAD_SIZE"].convert("20Q")
