"""
Integration tests for MediaService.import_from_file.

import_from_file is the seed-time sibling of import_from_url: a seeder copies
an image bundled inside a feature package into the public uploads directory
and records it. The contract under test is that a fresh import creates both
the file and the row, that repeating it with the same source_key returns the
existing row without duplicating the file, and that a missing source path
fails loudly instead of seeding a broken URL.
"""

import os

import pytest

from splent_io.splent_feature_media.models import MediaItem
from splent_io.splent_feature_media.services import MediaService, public_dir


@pytest.fixture
def source_image(tmp_path):
    path = tmp_path / "team-photo.png"
    path.write_bytes(b"\x89PNG fake body")
    return str(path)


def test_fresh_import_creates_file_and_row(test_client, test_app, source_image):
    with test_app.app_context():
        item = MediaService().import_from_file(
            source_image, source_key="seed://tests/team-photo.png"
        )
        assert item is not None
        assert item.id is not None
        # Uploads survive the per-test database reset, so a repeated run gets
        # a collision-safe suffix. Match on the stem, not the exact name.
        assert item.filename.startswith("team-photo")
        assert item.url == f"/static/uploads/{item.filename}"
        assert item.source_url == "seed://tests/team-photo.png"
        assert item.mime_type == "image/png"
        assert item.size == os.path.getsize(source_image)
        assert item.title == "team photo"
        # In media's public folder of the storage, served at the address the
        # item holds.
        dest = os.path.join(public_dir(), item.filename)
        assert os.path.isfile(dest)


def test_repeated_import_returns_existing_row_and_file(
    test_client, test_app, source_image
):
    with test_app.app_context():
        service = MediaService()
        first = service.import_from_file(
            source_image, source_key="seed://tests/idempotent.png"
        )
        uploads = public_dir()
        files_after_first = set(os.listdir(uploads))

        again = service.import_from_file(
            source_image, source_key="seed://tests/idempotent.png"
        )
        assert again.id == first.id
        assert again.filename == first.filename
        assert set(os.listdir(uploads)) == files_after_first
        assert (
            MediaItem.query.filter_by(source_url="seed://tests/idempotent.png").count()
            == 1
        )


def test_default_source_key_is_the_absolute_path(test_client, test_app, source_image):
    with test_app.app_context():
        item = MediaService().import_from_file(source_image)
        assert item.source_url == "file://" + os.path.abspath(source_image)


def test_missing_source_path_raises(test_client, test_app):
    with test_app.app_context():
        with pytest.raises(FileNotFoundError):
            MediaService().import_from_file("/nowhere/missing.png")


def test_a_public_file_answers_at_its_address_of_always(
    test_client, test_app, source_image
):
    """The file lives in media's public folder of the storage, and the
    address the item holds, /static/uploads/<name>, still serves it."""
    with test_app.app_context():
        item = MediaService().import_from_file(
            source_image, source_key="seed://tests/served.png"
        )
        address = item.url

    served = test_client.get(address)

    assert served.status_code == 200
    assert served.headers["Content-Type"] == "image/png"


def test_an_upload_that_could_run_code_never_does(test_client, test_app, tmp_path):
    """The address is the product's own origin: an HTML upload downloads, and
    an SVG is drawn with none of its scripts."""
    with test_app.app_context():
        addresses = {}
        for name in ("page.html", "drawing.svg"):
            source = tmp_path / name
            source.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
            addresses[name] = (
                MediaService()
                .import_from_file(str(source), source_key=f"seed://tests/{name}")
                .url
            )

    page = test_client.get(addresses["page.html"])
    drawing = test_client.get(addresses["drawing.svg"])

    assert page.headers["Content-Disposition"].startswith("attachment")
    assert page.mimetype == "application/octet-stream"
    assert drawing.mimetype == "image/svg+xml"
    assert "sandbox" in drawing.headers["Content-Security-Policy"]


def test_the_files_of_the_shared_folders_move_into_medias_storage(test_app, tmp_path):
    """static/uploads was media's public folder and the loose files of the
    protected uploads its private ones; another feature's subfolder there
    stays where it is."""
    from splent_framework.storage import migrate_storage, registered_moves

    sources = [
        move["source"] for move in registered_moves() if move["feature"] == "media"
    ]
    uploads, protected = sources
    os.makedirs(protected, exist_ok=True)
    os.makedirs(os.path.join(protected, "careers"), exist_ok=True)
    with open(os.path.join(protected, "restricted-moved.pdf"), "w") as handle:
        handle.write("pdf")

    migrate_storage(test_app)

    with test_app.app_context():
        assert os.path.isfile(MediaService().protected_dir() + "/restricted-moved.pdf")
    assert os.path.isdir(os.path.join(protected, "careers"))
