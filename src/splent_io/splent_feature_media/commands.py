"""CLI commands of splent_feature_media (feature:media)."""

import click
from flask.cli import with_appcontext


@click.command("repair-thumbnails")
@with_appcontext
def repair_thumbnails():
    """Give a thumbnail of its own to the images that share one."""
    from splent_io.splent_feature_media.services import MediaService

    count = MediaService().repair_thumbnails()
    if count:
        click.echo(f"  {count} images have a thumbnail of their own now.")
    else:
        click.echo("  No image shares its thumbnail.")


cli_commands = [repair_thumbnails]
