"""The library's entry in the application shell's menu registry, and its hook.

media registers the entry in the Administration section without naming any
roles, so it takes the ones role_required gives the library and shows to
exactly the accounts the library lets in. The sidebar hook used to be drawn
for every signed-in account, and a plain user met a 403 behind it; it asks
the same question as the gate now.
"""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from flask import Flask
from flask_babel import Babel
from flask_login import LoginManager, login_user

import splent_io.splent_feature_media.routes  # noqa: F401  (the gated screens)
import splent_framework.storage as splent_storage
from splent_framework.nav.menu_registry import clear_menus, get_menu_items, menu
from splent_io.splent_feature_media import init_feature, media_bp
from splent_io.splent_feature_media.hooks import media_admin_link


class _Account(SimpleNamespace):
    is_authenticated = True
    is_anonymous = False

    @property
    def is_active(self):
        return self.active

    def get_id(self):
        return str(self.id)


@pytest.fixture
def app(no_access_policies, monkeypatch):
    clear_menus()
    # init_feature states media's storage moves in the framework's registry,
    # for this bare app's folders. Kept to this test: left there, the moves
    # of a later test's app came after these, twice as many as media has.
    monkeypatch.setattr(splent_storage, "_moves", [])
    app = Flask(__name__)
    app.config.update(SECRET_KEY="test", TESTING=True)
    Babel(app)
    LoginManager(app).user_loader(lambda account_id: None)
    app.register_blueprint(media_bp)
    init_feature(app)
    yield app
    clear_menus()


@contextmanager
def serving(app, account, path="/admin/media"):
    with app.test_request_context(path):
        if account is not None:
            login_user(account, force=True)
        yield


def test_the_entry_opens_the_library_from_the_administration_section(app):
    (item,) = [item for item in get_menu_items() if item.key == "media_admin"]

    assert item.endpoint == "media.admin_index"
    assert item.section == "admin"
    assert item.order == 60
    assert item.icon == "image"
    assert item.roles is None


@pytest.mark.parametrize("role", ["admin", "staff"])
def test_the_roles_the_library_lets_in_see_it(app, role):
    with serving(app, _Account(id=1, role=role, active=True)):
        assert [entry["key"] for entry in menu("admin")] == ["media_admin"]
        assert 'href="/admin/media"' in media_admin_link()


@pytest.mark.parametrize(
    "account",
    [
        _Account(id=2, role="user", active=True),
        _Account(id=3, role="admin", active=False),
        None,
    ],
    ids=["user", "inactive admin", "anonymous"],
)
def test_an_account_the_library_refuses_does_not_see_it(app, account):
    with serving(app, account):
        assert menu("admin") == []
        assert media_admin_link() == ""


def test_it_is_current_on_a_file_page(app):
    with serving(app, _Account(id=1, role="admin", active=True), "/admin/media/7"):
        (entry,) = menu("admin")

    assert entry["active"] is True
