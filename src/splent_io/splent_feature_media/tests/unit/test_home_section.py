"""The latest public photos on the homepage: only there, only when the
product asks for some, and never at the cost of the page."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from splent_io.splent_feature_media import hooks


@pytest.fixture
def on(test_app):
    """A request to the given endpoint, with the media settings given."""

    def build(endpoint, **cfg):
        context = test_app.test_request_context("/")
        context.push()
        patches = [
            patch.object(hooks, "request", SimpleNamespace(endpoint=endpoint)),
            patch.object(hooks, "get_config", return_value=cfg),
        ]
        for p in patches:
            p.start()
        return context, patches

    started = []

    def run(endpoint, **cfg):
        started.append(build(endpoint, **cfg))

    yield run
    for context, patches in started:
        for p in patches:
            p.stop()
        context.pop()


def _photos(n):
    return [
        SimpleNamespace(
            id=i,
            url=f"/static/uploads/p{i}.jpg",
            thumbnail_url=f"/static/uploads/thumbs/p{i}.jpg",
            title=f"Photo {i}",
            alt="",
            filename=f"p{i}.jpg",
        )
        for i in range(n)
    ]


def test_nothing_off_the_homepage(on):
    on("media.gallery", home_count=6)

    assert hooks.media_home_section() == ""


def test_nothing_while_the_product_asks_for_none(on):
    on("public.index", home_count=0)

    assert hooks.media_home_section() == ""


def test_the_latest_photos_on_the_homepage(on):
    on("public.index", home_count=2, public_gallery=True)
    with patch.object(hooks, "service_proxy") as proxy:
        proxy.return_value.list_public_images.return_value = _photos(2)

        html = str(hooks.media_home_section())

    proxy.return_value.list_public_images.assert_called_once_with(2)
    assert "p0.jpg" in html and "p1.jpg" in html


def test_no_photos_no_section(on):
    on("public.index", home_count=3)
    with patch.object(hooks, "service_proxy") as proxy:
        proxy.return_value.list_public_images.return_value = []

        assert hooks.media_home_section() == ""


def test_a_library_that_cannot_be_read_leaves_the_homepage_alone(on):
    on("public.index", home_count=3)
    with patch.object(hooks, "service_proxy") as proxy:
        proxy.return_value.list_public_images.side_effect = RuntimeError("down")

        assert hooks.media_home_section() == ""
