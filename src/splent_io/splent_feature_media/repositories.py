from __future__ import annotations

from splent_io.splent_feature_media.models import MediaItem
from splent_framework.db import db
from splent_framework.repositories.BaseRepository import BaseRepository


class MediaRepository(BaseRepository):
    def __init__(self):
        super().__init__(MediaItem)

    def list_recent(self) -> list[MediaItem]:
        """Public items only.

        This is what the shared picker and every cross-feature consumer sees,
        so a restricted file can never be picked as a public page's image nor
        have its name enumerated. Use list_all_recent() from screens that are
        already gated and legitimately manage protected material.
        """
        return self.list_public_recent()

    def list_public_recent(self) -> list[MediaItem]:
        return (
            MediaItem.query.filter_by(access="public")
            .order_by(MediaItem.uploaded_at.desc())
            .all()
        )

    def _gallery_query(self):
        """Public images an editor left in the gallery, newest first."""
        return (
            MediaItem.query.filter_by(access="public", in_gallery=True)
            .filter(MediaItem.mime_type.like("image/%"))
            .order_by(MediaItem.uploaded_at.desc(), MediaItem.id.desc())
        )

    def list_public_images(self, limit: int) -> list[MediaItem]:
        """The latest gallery images, at most ``limit``."""
        return self._gallery_query().limit(limit).all()

    def list_gallery(self, page: int, per_page: int, extra: int = 0) -> list[MediaItem]:
        """One page of the gallery (1-based), and ``extra`` items past it.

        The page starts at ``(page - 1) * per_page`` whatever ``extra`` is:
        asked for one more to tell whether another page follows, it used to
        count that one into the offset, so every page after the first began
        one photo late and that photo was never shown."""
        page = max(1, page)
        return (
            self._gallery_query()
            .offset((page - 1) * per_page)
            .limit(per_page + extra)
            .all()
        )

    def count_gallery(self) -> int:
        return self._gallery_query().count()

    def list_all_recent(self) -> list[MediaItem]:
        return MediaItem.query.order_by(MediaItem.uploaded_at.desc()).all()

    def from_source(self, source_url: str) -> MediaItem | None:
        return MediaItem.query.filter_by(source_url=source_url).first()

    def with_thumbnail(self, thumbnail: str) -> list[MediaItem]:
        """The items with that THUMBNAIL. Compared here too, since a database
        may take photo.JPG and photo.jpg for the same text."""
        found = MediaItem.query.filter(MediaItem.thumbnail == thumbnail).all()
        return [item for item in found if item.thumbnail == thumbnail]

    def thumbnails(self):
        """``(item id, thumbnail)`` of each item that has one."""
        return db.session.query(MediaItem.id, MediaItem.thumbnail).filter(
            MediaItem.thumbnail != ""
        )

    def some(self, ids) -> list[MediaItem]:
        return (
            MediaItem.query.filter(MediaItem.id.in_(ids)).order_by(MediaItem.id).all()
        )
