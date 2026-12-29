"""photo.JPG and photo.jpg are two photos, each with its own thumbnail."""

import io
import os
import uuid

import pytest
from werkzeug.datastructures import FileStorage

from splent_framework.db import db
from splent_io.splent_feature_media.models import MediaItem
from splent_io.splent_feature_media.services import MediaService, public_dir

Image = pytest.importorskip("PIL.Image", reason="Pillow not installed")
PREFIX = "thumb-"


@pytest.fixture(autouse=True)
def _leave_the_storage_as_it_was(test_app):
    yield
    with test_app.app_context():
        root = public_dir()
    for folder, _, files in os.walk(root):
        for name in files:
            if name.startswith(PREFIX):
                os.remove(os.path.join(folder, name))


@pytest.fixture
def service(clean_database):
    return MediaService()


@pytest.fixture
def base():
    return f"{PREFIX}{uuid.uuid4().hex[:8]}"


def _upload(service, filename, colour):
    body = io.BytesIO()
    Image.new("RGB", (40, 30), colour).save(body, "JPEG")
    body.seek(0)
    return service.save_upload(
        FileStorage(stream=body, filename=filename, content_type="image/jpeg")
    )


def _path(item):
    return os.path.join(public_dir(), "thumbs", item.thumbnail)


def _reddish(item):
    with Image.open(_path(item)) as image:
        red, _green, blue = image.convert("RGB").getpixel((5, 5))
    return red > blue


def test_names_that_differ_in_case_or_spelling_do_not_share(service, base):
    items = [
        _upload(service, base + ext, colour)
        for ext, colour in ((".JPG", "red"), (".jpg", "blue"), (".jpeg", "red"))
    ]

    assert len({item.thumbnail for item in items}) == 3
    assert [_reddish(item) for item in items] == [True, False, True]


def test_a_thumbnail_named_the_old_way_is_not_taken(service, base):
    old = _upload(service, base + ".jpeg", "red")
    os.rename(_path(old), os.path.join(public_dir(), "thumbs", base + ".jpg"))
    old.thumbnail = base + ".jpg"
    db.session.commit()

    new = _upload(service, base + ".jpg", "blue")

    assert new.thumbnail != old.thumbnail
    assert _reddish(old) and not _reddish(new)


def test_repair_separates_the_ones_that_share(service, base):
    first = _upload(service, base + ".JPG", "red")
    second = _upload(service, base + ".jpg", "blue")
    alone = _upload(service, base + "-alone.jpg", "red")
    kept = alone.thumbnail
    first.thumbnail = second.thumbnail
    db.session.commit()

    assert {i.id for i in service.shared_thumbnails()} == {first.id, second.id}
    assert service.repair_thumbnails() == 2

    db.session.expire_all()
    assert _reddish(first) and not _reddish(second)
    assert alone.thumbnail == kept
    assert service.shared_thumbnails() == []
    assert service.repair_thumbnails() == 0


def test_deleting_an_image_keeps_a_thumbnail_another_one_shows(service, base):
    first = _upload(service, base + ".JPG", "red")
    second = _upload(service, base + ".jpg", "blue")
    first.thumbnail = second.thumbnail
    db.session.commit()
    path = _path(second)

    service.delete_item(first.id)
    assert os.path.isfile(path)

    service.delete_item(second.id)
    assert not os.path.exists(path)
    assert MediaItem.query.count() == 0
