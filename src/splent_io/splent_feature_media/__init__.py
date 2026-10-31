import os
from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.nav.nav_registry import register_nav_item
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_media.services import MediaService

media_bp = create_blueprint(__name__)


def init_feature(app):
    from splent_framework.settings.settings_schema import register_settings

    from splent_io.splent_feature_media.config import raise_request_cap

    register_service(app, "MediaService", MediaService)
    # The files media kept in the product's shared folders before the
    # storage: static/uploads becomes its public folder, the loose files of
    # the protected uploads its private one (the subfolders there are other
    # features'). `splent storage:migrate` moves them at start, once.
    from splent_framework.storage import register_storage_move

    from splent_io.splent_feature_media.services import legacy_folders

    uploads, protected = legacy_folders(app)
    register_storage_move("media", uploads, public=True)
    register_storage_move(
        "media",
        protected,
        only=lambda name: os.path.isfile(os.path.join(protected, name)),
    )
    # Once MEDIA_MAX_UPLOAD_SIZE holds the value the product decided.
    raise_request_cap(app)
    # Admin-configurable behaviour (framework renders the panel from this
    # schema). MEDIA_NAV_LABEL stays env-only: the nav registers at init
    # time, so a panel value would claim a change it cannot deliver until
    # restart. The storage paths are deployment decisions, not editorial.
    register_settings(
        "media",
        "Media",
        [
            {
                "key": "public_gallery",
                "type": "bool",
                "default": "1",
                "label": "Public gallery",
                "help": "The gallery page at /media, browsable by anyone. Off answers 404 so visitors cannot enumerate the library.",
            },
            {
                "key": "home_count",
                "type": "int",
                "default": "0",
                "label": "Photos on the homepage",
                "help": "How many of the latest public photos the homepage shows. Zero hides the section.",
            },
            {
                "key": "gallery_view",
                "type": "select",
                "default": "grid",
                "options": [
                    ("grid", "Grid (uniform tiles)"),
                    ("mosaic", "Mosaic (natural proportions)"),
                ],
                "label": "Default gallery view",
                "help": "How the gallery opens; visitors can switch and their choice is remembered in their browser.",
            },
            {
                "key": "gallery_page_size",
                "type": "int",
                "default": "48",
                "label": "Photos per scroll page",
                "help": "How many photos load at once as the visitor scrolls the gallery.",
            },
            {
                "key": "slideshow_seconds",
                "type": "int",
                "default": "4",
                "label": "Slideshow interval (seconds)",
                "help": "Seconds each photo stays on screen in the slideshow.",
            },
            {
                "key": "upload_in_gallery",
                "type": "bool",
                "default": "1",
                "label": "New uploads go to the gallery",
                "help": "Whether the upload form ticks 'Show in the public gallery' by default. Each file can still be toggled.",
            },
        ],
        icon="folder",
    )
    # The gallery stays out of the main nav unless the product names it.
    # A photo-heavy site (an event, a lab with a showcase) sets
    # MEDIA_NAV_LABEL to whatever its visitors should read ("Photos",
    # "Fotos", "Gallery") and gets the entry; everyone else keeps /media
    # reachable but unadvertised.
    label = app.config.get("MEDIA_NAV_LABEL", "")
    if label and app.config.get("MEDIA_PUBLIC_GALLERY", True):
        register_nav_item(key="media", label=label, href="/media", order=45)
    # Public gallery chrome: the view toolbar and mosaic layout, and the
    # infinite scroll + slideshow driver (which talks to the theme lightbox).
    from splent_framework.assets.asset_registry import register_asset

    register_asset(
        "css", "media.assets", order=100, subfolder="css", filename="gallery.css"
    )
    register_asset(
        "js", "media.assets", order=100, subfolder="js", filename="gallery.js"
    )
    _register_menu()


def _register_menu():
    """The library's entry in the Administration section.

    No roles here: the entry takes the ones role_required gives the library
    (splent_framework.roles.PANEL_ROLES), so it shows to exactly the accounts the
    library lets in. It is current on the list and on each file's page. The
    layout.authenticated_sidebar hook in hooks.py draws the same entry for
    the shells that still render slots; it stays for one minor, and a shell
    draws one or the other, never both.
    """
    from flask_babel import lazy_gettext as _l
    from splent_framework.nav.menu_registry import register_menu_item

    register_menu_item(
        "media_admin",
        _l("Media"),
        endpoint="media.admin_index",
        icon="image",
        section="admin",
        order=60,
        match="media.admin",
    )


def inject_context_vars(app):
    return {}
