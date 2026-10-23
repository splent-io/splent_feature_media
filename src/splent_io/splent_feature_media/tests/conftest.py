import pytest

from splent_framework.fixtures.fixtures import *  # noqa: F401,F403


# The gallery at /media is the product's choice (MEDIA_PUBLIC_GALLERY, which
# the settings panel can override), and a product whose library holds more
# than a showcase turns it off. A test of the gallery sets the one it tests,
# so it passes in any product. The test client starts on an empty database,
# so no stored panel value overrides it.


@pytest.fixture
def public_gallery(test_app, monkeypatch):
    """The gallery open to anyone, for this test."""
    monkeypatch.setitem(test_app.config, "MEDIA_PUBLIC_GALLERY", True)


@pytest.fixture
def private_gallery(test_app, monkeypatch):
    """The gallery turned off, for this test."""
    monkeypatch.setitem(test_app.config, "MEDIA_PUBLIC_GALLERY", False)
