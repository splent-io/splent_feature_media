"""The media library in the back-office: upload, details, crop, the gallery
switch and deletion, for the staff the panel lets in and nobody else."""

import io
import os
import uuid

import pytest
from werkzeug.datastructures import FileStorage

from splent_framework.db import db
from splent_io.splent_feature_media.models import MediaItem
from splent_io.splent_feature_media.services import MediaService, public_dir

auth_models = pytest.importorskip("splent_io.splent_feature_auth.models")
Image = pytest.importorskip("PIL.Image", reason="Pillow not installed")
PREFIX = "lib-"


def _png(size=(4, 3)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "blue").save(buffer, "PNG")
    return buffer.getvalue()


def _name(ext=".png") -> str:
    return f"{PREFIX}{uuid.uuid4().hex[:8]}{ext}"


def _sign_in(test_client, test_app, role):
    email = f"{role}@example.com"
    with test_app.app_context():
        db.session.add(
            auth_models.User(email=email, password="secret12", role=role, active=True)
        )
        db.session.commit()
    test_client.post("/login", data={"email": email, "password": "secret12"})
    return test_client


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
def admin(test_client, test_app):
    return _sign_in(test_client, test_app, "admin")


def _stored(test_app, body=None, filename=None, content_type="image/png", **kw):
    with test_app.app_context():
        item = MediaService().save_upload(
            FileStorage(
                stream=io.BytesIO(body if body is not None else _png()),
                filename=filename or _name(),
                content_type=content_type,
            ),
            **kw,
        )
        return item.id


def _item(test_app, item_id):
    with test_app.app_context():
        item = db.session.get(MediaItem, item_id)
        if item is not None:
            db.session.expunge(item)
        return item


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/admin/media"),
        ("post", "/admin/media/upload"),
        ("get", "/admin/media/1"),
        ("post", "/admin/media/1/crop"),
        ("post", "/admin/media/1/gallery"),
        ("post", "/admin/media/1/delete"),
    ],
)
def test_a_plain_account_cannot_use_the_library(test_client, test_app, method, path):
    client = _sign_in(test_client, test_app, "user")

    assert getattr(client, method)(path).status_code == 403


def test_the_library_lists_restricted_items_too(admin, test_app):
    hidden = _stored(
        test_app,
        body=b"%PDF-1.4",
        filename=f"{PREFIX}exam-solutions.pdf",
        content_type="application/pdf",
        access="restricted",
        owner_feature="tests",
    )

    html = admin.get("/admin/media").get_data(as_text=True)

    assert f'href="/admin/media/{hidden}"' in html
    assert "exam-solutions" in html


def test_an_upload_is_recorded(admin, test_app):
    name = _name()

    response = admin.post(
        "/admin/media/upload",
        data={
            "file": (io.BytesIO(_png()), name),
            "title": "Lab photo",
            "alt": "The lab",
            "in_gallery": "1",
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 302
    with test_app.app_context():
        item = MediaItem.query.filter_by(filename=name).one()
        assert (item.title, item.alt, item.in_gallery) == ("Lab photo", "The lab", True)


def test_an_upload_without_a_file_records_nothing(admin, test_app):
    response = admin.post(
        "/admin/media/upload", data={}, content_type="multipart/form-data"
    )

    assert response.status_code == 302
    with test_app.app_context():
        assert MediaItem.query.count() == 0


def test_the_details_of_an_image_show_its_size(admin, test_app):
    item_id = _stored(test_app, body=_png(size=(13, 7)))

    html = admin.get(f"/admin/media/{item_id}").get_data(as_text=True)

    assert "13" in html and "7" in html


def test_saving_the_details(admin, test_app):
    item_id = _stored(test_app, in_gallery=True)

    response = admin.post(
        f"/admin/media/{item_id}", data={"alt": "Blue square", "title": "Square"}
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/admin/media/{item_id}")
    item = _item(test_app, item_id)
    assert (item.alt, item.title, item.in_gallery) == ("Blue square", "Square", False)


@pytest.mark.parametrize(
    "method,suffix",
    [("get", ""), ("post", "/crop"), ("post", "/gallery")],
)
def test_an_item_that_is_not_there(admin, method, suffix):
    assert getattr(admin, method)(f"/admin/media/999999{suffix}").status_code == 404


def test_a_crop_becomes_a_new_item(admin, test_app):
    item_id = _stored(test_app, title="Poster")

    response = admin.post(
        f"/admin/media/{item_id}/crop",
        data={"image": (io.BytesIO(_png(size=(2, 2))), "blob.png")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    url = response.get_json()["url"]
    new_id = int(url.rstrip("/").split("/")[-1])
    assert new_id != item_id
    assert _item(test_app, new_id).title == "Poster (cropped)"


def test_a_crop_is_refused_with_a_reason(admin, test_app):
    document = _stored(
        test_app,
        body=b"%PDF-1.4",
        filename=_name(".pdf"),
        content_type="application/pdf",
    )
    image = _stored(test_app)

    not_image = admin.post(f"/admin/media/{document}/crop")
    no_data = admin.post(f"/admin/media/{image}/crop")
    undecodable = admin.post(
        f"/admin/media/{image}/crop",
        data={"image": (io.BytesIO(b"not pixels"), "blob.png")},
        content_type="multipart/form-data",
    )

    assert (not_image.status_code, not_image.get_json()["error"]) == (
        400,
        "Only images can be cropped.",
    )
    assert no_data.status_code == 400 and no_data.get_json()["error"]
    assert undecodable.status_code == 400 and undecodable.get_json()["error"]


def test_the_gallery_switch_flips_and_returns_where_it_was_pressed(admin, test_app):
    item_id = _stored(test_app, in_gallery=True)

    response = admin.post(
        f"/admin/media/{item_id}/gallery",
        headers={"Referer": "http://localhost/admin/media?view=list"},
    )

    assert response.headers["Location"].endswith("/admin/media?view=list")
    assert _item(test_app, item_id).in_gallery is False
    admin.post(f"/admin/media/{item_id}/gallery")
    assert _item(test_app, item_id).in_gallery is True


def test_deleting_an_item(admin, test_app):
    item_id = _stored(test_app)

    response = admin.post(f"/admin/media/{item_id}/delete")

    assert response.status_code == 302
    assert _item(test_app, item_id) is None


def test_a_file_that_is_not_there_is_not_found(test_client):
    assert test_client.get("/media/file/999999").status_code == 404


@pytest.mark.usefixtures("public_gallery")
def test_the_page_size_is_kept_within_bounds(test_client, test_app, monkeypatch):
    """Two photos a page would make the infinite scroll hammer the server;
    the gallery takes at least six. The seventh photo is on the second page:
    it used to be skipped."""
    monkeypatch.setitem(test_app.config, "MEDIA_GALLERY_PAGE_SIZE", 2)
    for _ in range(7):
        _stored(test_app, in_gallery=True)

    first = test_client.get("/media").get_data(as_text=True)
    second = test_client.get("/media/page/2")

    assert first.count('class="gallery-grid__item"') == 6
    assert second.get_data(as_text=True).count('class="gallery-grid__item"') == 1
