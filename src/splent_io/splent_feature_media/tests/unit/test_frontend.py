"""The image editor's Cropper.js is an npm dependency the feature's bundle
ships (SD-01), not a copy vendored in assets/ nor a CDN.

The detail page loads the bundle and the stylesheet the SPLENT toolchain
builds from assets/js/cropper.js, and runs no script of its own.
"""

import json
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]
ROOT = PACKAGE.parents[2]
TEMPLATE = PACKAGE / "templates" / "media" / "admin_detail.html"


def test_cropper_is_a_dependency_of_frontend():
    package = json.loads((ROOT / "frontend" / "package.json").read_text())
    assert package["dependencies"] == {"cropperjs": "1.6.2"}
    assert package["splent"]["entries"] == {"cropper": "./js/cropper.js"}


def test_no_copy_of_cropper_is_vendored():
    assets = PACKAGE / "assets"
    vendored = [
        path.relative_to(assets).as_posix()
        for path in assets.rglob("*cropper*")
        if "dist" not in path.relative_to(assets).parts
    ]
    assert vendored == ["js/cropper.js"]


def test_the_detail_page_loads_the_bundle_and_no_inline_script():
    text = TEMPLATE.read_text()
    assert "filename='cropper.bundle.js'" in text
    assert "filename='cropper.css'" in text
    assert "subfolder='dist'" in text
    scripts = text[text.index("{% block scripts %}") :]
    assert not re.search(r"<script(?![^>]*\bsrc=)", scripts)
    # The editor's message, in the page's language, for the bundle to show.
    assert "data-crop-error=\"{{ _('Could not save the cropped image.') }}\"" in text
