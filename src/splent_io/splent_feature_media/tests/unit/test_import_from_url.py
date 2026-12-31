"""An image imported by its URL is read through the safe fetch: never from
the server's own network, never larger than an upload may be."""

from unittest.mock import Mock, patch

from flask import Flask

from splent_framework.fetch import FetchError, Fetched

from splent_io.splent_feature_media import services


def test_an_address_the_safe_fetch_refuses_imports_nothing():
    app = Flask(__name__)
    app.config["MEDIA_MAX_UPLOAD_SIZE"] = 1000
    service = services.MediaService()
    service.repository = Mock()
    service.repository.from_source.return_value = None
    with (
        app.app_context(),
        patch(
            "splent_framework.fetch.fetch", side_effect=FetchError("not public")
        ) as fetched,
    ):
        assert service.import_from_url("http://169.254.169.254/latest") is None

    assert fetched.call_args.kwargs["allowed_hosts"] is None
    assert fetched.call_args.kwargs["max_bytes"] == 1000


def test_the_answer_keeps_its_type():
    body = Fetched(b"png", "image/png", "https://cdn.example.org/a.png")
    assert body.content_type == "image/png" and bytes(body) == b"png"
