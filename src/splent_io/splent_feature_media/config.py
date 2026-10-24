"""
media feature configuration.

Injects environment variables into Flask app.config.
Add your feature's env vars here so the framework can track them.

[tool.splent.config_schema] in pyproject.toml declares each one's type. A
framework that reads it (1.22.0 and later) resolves them itself right after
inject_config, so a value of the wrong type stops the start there instead
of keeping the default below. An older one leaves them to this module.

To regenerate from source code: splent feature:inject-config splent_feature_media
"""

import os


def inject_config(app):
    # An unset or empty value keeps the gallery, so a blank line in a .env
    # cannot silently take a public page down.
    gallery = os.getenv("MEDIA_PUBLIC_GALLERY", "")
    accel_prefix = os.getenv("PROTECTED_FILES_ACCEL_PREFIX", "")

    app.config.update(
        {
            # Public gallery page at /media. Products whose library holds
            # course material rather than a public showcase set this to false
            # so anonymous visitors cannot enumerate the whole library. Also
            # admin-editable in the settings panel, which wins at request time.
            "MEDIA_PUBLIC_GALLERY": gallery.strip().lower() not in ("0", "false", "no"),
            # Main-nav label for the public gallery. Empty keeps the gallery
            # out of the nav; a label ("Photos", "Fotos") adds the entry.
            "MEDIA_NAV_LABEL": os.getenv("MEDIA_NAV_LABEL", "").strip(),
            # Where restricted files live, OUTSIDE static/. Empty means
            # <instance_path>/protected_uploads. In production this path must
            # be a persistent volume.
            "PROTECTED_UPLOADS_DIR": os.getenv("PROTECTED_UPLOADS_DIR", ""),
            # An internal nginx location prefix (for example /_protected)
            # hands protected downloads to nginx via X-Accel-Redirect. That
            # location must be declared internal or the whole protected
            # directory becomes reachable.
            "PROTECTED_FILES_ACCEL_PREFIX": accel_prefix,
            # Latest public photos on the homepage; 0 (the default) shows
            # none. Also admin-editable in the settings panel, which wins.
            "MEDIA_HOME_COUNT": _int_env("MEDIA_HOME_COUNT", 0),
            # Public gallery behaviour; all admin-editable in the panel,
            # which wins over these environment values.
            "MEDIA_GALLERY_VIEW": os.getenv("MEDIA_GALLERY_VIEW", "grid").strip()
            or "grid",
            "MEDIA_GALLERY_PAGE_SIZE": _int_env("MEDIA_GALLERY_PAGE_SIZE", 48),
            "MEDIA_SLIDESHOW_SECONDS": _int_env("MEDIA_SLIDESHOW_SECONDS", 4),
            "MEDIA_UPLOAD_IN_GALLERY": os.getenv("MEDIA_UPLOAD_IN_GALLERY", "")
            .strip()
            .lower()
            not in ("0", "false", "no"),
        }
    )

    # The largest file the library accepts, in bytes. init_feature raises
    # the request cap to it (raise_request_cap).
    app.config["MEDIA_MAX_UPLOAD_SIZE"] = _size_env(
        "MEDIA_MAX_UPLOAD_SIZE", DEFAULT_MAX_UPLOAD_SIZE
    )


def raise_request_cap(app):
    """Raise the framework's request cap to MEDIA_MAX_UPLOAD_SIZE.

    The framework caps request bodies at a size meant for forms, and a
    library takes files bigger than that (slides, recordings, scanned
    course material). The cap is raised to the media limit, never lowered,
    and MAX_CONTENT_LENGTH in the deployment's .env still wins over both.

    Called from init_feature, not inject_config. A framework that reads
    [tool.splent.config_schema] resolves MEDIA_MAX_UPLOAD_SIZE right after
    inject_config, and the product's value beats a docker/.env merged before
    the product changed it. Raised from the environment, the cap could then
    let through files far bigger than the limit the product set.
    """
    limit = app.config.get("MEDIA_MAX_UPLOAD_SIZE", DEFAULT_MAX_UPLOAD_SIZE)
    current = app.config.get("MAX_CONTENT_LENGTH")
    if current is not None and (limit is None or limit > current):
        app.config["MAX_CONTENT_LENGTH"] = limit


DEFAULT_MAX_UPLOAD_SIZE = 100 * 1024 * 1024

_SIZE_UNITS = {"": 1, "B": 1, "K": 1024, "KB": 1024, "M": 1024**2, "MB": 1024**2}
_SIZE_UNITS.update({"G": 1024**3, "GB": 1024**3})


def _size_env(name, default):
    """Bytes from 100M, 1G or 524288. 0 means no limit. A typo keeps the default."""
    raw = os.getenv(name, "").strip().upper()
    if not raw:
        return default
    digits = raw.rstrip("KMGB")
    unit = raw[len(digits) :]
    try:
        size = int(digits) * _SIZE_UNITS[unit]
    except (ValueError, KeyError):
        return default
    return size or None


def _int_env(name, default):
    raw = os.getenv(name, "").strip()
    try:
        return int(raw) if raw else default
    except ValueError:
        return default
