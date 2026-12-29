"""MediaService against the database and the storage: metadata edits, the
gallery switch, image sizes, thumbnails, crops, imports and deletion."""

import io
import os
import uuid
from unittest.mock import patch

import pytest
from werkzeug.datastructures import FileStorage

from splent_framework.db import db
from splent_framework.fetch import Fetched
from splent_io.splent_feature_media.models import MediaItem
from splent_io.splent_feature_media.services import MediaService, public_dir

Image = pytest.importorskip("PIL.Image", reason="Pillow not installed")
PREFIX = "svc-"


def _image_bytes(fmt="PNG", size=(4, 3), mode="RGB") -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, size, "red").save(buffer, fmt)
    return buffer.getvalue()


def _name(ext=".png") -> str:
    # The storage outlives the per-test database reset: a name of its own.
    return f"{PREFIX}{uuid.uuid4().hex[:8]}{ext}"


def _upload(body=None, filename=None, content_type="image/png", **kwargs):
    storage = FileStorage(
        stream=io.BytesIO(body if body is not None else _image_bytes()),
        filename=_name() if filename is None else filename,
        content_type=content_type,
    )
    return MediaService().save_upload(storage, **kwargs)


@pytest.fixture(autouse=True)
def _leave_the_storage_as_it_was(test_app):
    """The files these tests write outlive the database reset: removed after
    each test, by this module's prefix only, so a run of another feature
    going on at the same time keeps its own."""
    yield
    with test_app.app_context():
        roots = [public_dir(), MediaService().protected_dir()]
    for root in roots:
        for folder, _, files in os.walk(root):
            for name in files:
                if name.startswith(PREFIX):
                    os.remove(os.path.join(folder, name))


@pytest.fixture
def service(clean_database):
    return MediaService()


def test_editing_the_metadata(service):
    item = _upload(title="Old", alt="old", in_gallery=False)

    service.update_meta(item, alt="A red square", title="Square", in_gallery=True)

    assert (item.alt, item.title, item.in_gallery) == ("A red square", "Square", True)


def test_editing_without_a_gallery_choice_keeps_it(service):
    item = _upload(in_gallery=True)

    service.update_meta(item, alt="", title="")

    assert item.in_gallery is True
    assert (item.alt, item.title) == ("", "")


def test_editing_or_switching_nothing_answers_nothing(service):
    assert service.update_meta(None, alt="x") is None
    assert service.set_in_gallery(None, True) is None


def test_the_gallery_switch(service):
    item = _upload(in_gallery=True)

    service.set_in_gallery(item, False)

    assert db.session.get(MediaItem, item.id).in_gallery is False


def test_the_latest_gallery_images_leave_out_restricted_and_documents(service):
    shown = _upload(in_gallery=True)
    _upload(in_gallery=False)
    _upload(
        body=b"%PDF-1.4",
        filename=_name(".pdf"),
        content_type="application/pdf",
        in_gallery=True,
    )
    _upload(access="restricted", owner_feature="tests")

    assert [i.id for i in service.list_public_images(5)] == [shown.id]
    assert all(i.is_public for i in service.list_public_recent())


def test_the_gallery_pages_follow_on_without_a_gap(service):
    """Every page after the first began one photo late, and that photo was
    never shown."""
    ids = [_upload(in_gallery=True).id for _ in range(13)]

    first, more_after_first = service.gallery_page(1, 6)
    second, more_after_second = service.gallery_page(2, 6)
    third, more_after_third = service.gallery_page(3, 6)

    shown = [i.id for i in first + second + third]
    assert sorted(shown) == sorted(ids)
    assert (len(first), len(second), len(third)) == (6, 6, 1)
    assert (more_after_first, more_after_second, more_after_third) == (
        True,
        True,
        False,
    )


def test_the_library_lists_restricted_items_too(service):
    restricted = _upload(access="restricted", owner_feature="tests")

    assert restricted.id in [i.id for i in service.list_all_recent()]


def test_an_image_knows_its_size(service):
    item = _upload(body=_image_bytes(size=(5, 7)))

    assert service.dimensions(item) == (5, 7)


def test_a_document_or_a_lost_file_has_no_size(service):
    document = _upload(
        body=b"%PDF-1.4", filename=_name(".pdf"), content_type="application/pdf"
    )
    lost = _upload()
    os.remove(service.file_path(lost))

    assert service.dimensions(document) is None
    assert service.dimensions(lost) is None
    assert service.dimensions(None) is None


@pytest.mark.parametrize(
    "fmt,ext,thumb_ext",
    [("JPEG", ".jpeg", ".jpeg"), ("PNG", ".png", ".png"), ("WEBP", ".webp", ".webp")],
)
def test_a_public_image_gets_a_thumbnail_no_larger_than_the_grid(
    service, fmt, ext, thumb_ext
):
    item = _upload(
        body=_image_bytes(fmt, size=(1200, 300)),
        filename=_name(ext),
        content_type=f"image/{fmt.lower()}",
    )

    assert item.thumbnail.endswith(thumb_ext)
    thumb = os.path.join(public_dir(), "thumbs", item.thumbnail)
    with Image.open(thumb) as im:
        assert max(im.size) == MediaService.THUMB_MAX


def test_a_gif_keeps_its_format_in_the_thumbnail(service):
    item = _upload(
        body=_image_bytes("GIF"), filename=_name(".gif"), content_type="image/gif"
    )

    assert item.thumbnail.endswith(".gif")


def test_no_thumbnail_for_what_cannot_be_one(service):
    assert service.make_thumbnail("does-not-exist.png") == ""
    text = _name(".txt")
    with open(os.path.join(public_dir(), text), "w") as handle:
        handle.write("not an image")
    broken = _name(".png")
    with open(os.path.join(public_dir(), broken), "wb") as handle:
        handle.write(b"\x89PNG not really")

    assert service.make_thumbnail(text) == ""
    assert service.make_thumbnail(broken) == ""


def test_an_upload_without_a_name_or_with_an_unknown_access_is_refused(service):
    assert _upload(filename="") is None
    assert _upload(access="secret") is None


def test_a_crop_is_a_new_item_beside_the_original(service):
    original = _upload(title="Poster", alt="A poster", in_gallery=True)
    crop = FileStorage(
        stream=io.BytesIO(_image_bytes(size=(2, 2), mode="P")), filename="c.png"
    )

    item = service.save_cropped(original, crop)

    assert item.id != original.id
    assert item.title == "Poster (cropped)"
    assert (item.alt, item.in_gallery, item.access) == ("A poster", True, "public")
    assert item.filename.endswith("-cropped.png")
    assert os.path.isfile(service.file_path(item))
    assert os.path.isfile(service.file_path(original))


@pytest.mark.parametrize(
    "ext,content_type,mime",
    [(".jpg", "image/jpeg", "image/jpeg"), (".webp", "image/webp", "image/webp")],
)
def test_a_crop_keeps_the_originals_format(service, ext, content_type, mime):
    original = _upload(
        body=_image_bytes("JPEG" if ext == ".jpg" else "WEBP"),
        filename=_name(ext),
        content_type=content_type,
    )
    # The browser sends a PNG with transparency; a JPEG has none.
    crop = FileStorage(
        stream=io.BytesIO(_image_bytes(size=(2, 2), mode="RGBA")), filename="c.png"
    )

    item = service.save_cropped(original, crop)

    assert item.mime_type == mime
    assert item.filename.endswith(ext)


def test_what_cannot_be_cropped(service):
    document = _upload(
        body=b"%PDF-1.4", filename=_name(".pdf"), content_type="application/pdf"
    )
    image = _upload()
    not_an_image = FileStorage(stream=io.BytesIO(b"plain text"), filename="c.png")

    assert service.save_cropped(None, not_an_image) is None
    assert service.save_cropped(document, not_an_image) is None
    assert service.save_cropped(image, None) is None
    assert service.save_cropped(image, not_an_image) is None


def test_an_image_imported_by_its_address(service):
    url = f"https://cdn.example.org/{uuid.uuid4().hex[:8]}"
    body = Fetched(_image_bytes(), "image/png", url)

    with patch("splent_framework.fetch.fetch", return_value=body) as fetched:
        item = service.import_from_url(url, title="Logo", in_gallery=True)
        again = service.import_from_url(url)

    # No extension in the address: the type names it.
    assert item.filename.endswith(".png")
    assert (item.source_url, item.title, item.in_gallery) == (url, "Logo", True)
    assert item.thumbnail
    assert again.id == item.id
    assert fetched.call_count == 1


def test_an_empty_address_imports_nothing(service):
    assert service.import_from_url("") is None


def test_deleting_an_item_takes_its_file(service):
    item = _upload()
    path = service.file_path(item)

    assert service.delete_item(item.id) is True

    assert db.session.get(MediaItem, item.id) is None
    assert not os.path.exists(path)


def test_deleting_an_item_whose_file_is_gone_still_deletes_it(service):
    item = _upload()
    os.remove(service.file_path(item))

    assert service.delete_item(item.id) is True
    assert db.session.get(MediaItem, item.id) is None


def test_deleting_what_is_not_there(service):
    assert service.delete_item(999999) is False
