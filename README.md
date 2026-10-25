# splent_feature_media

The `media` feature of a [SPLENT](https://splent.io) product line: a media
library to upload and manage files, the analogue of WordPress's Media
Library, with a public gallery the product may show or keep to itself.

A SPLENT feature is a Python package that a product composes with others:
its models, routes, services, templates and hooks are registered when the
product starts. What this feature provides and requires is listed in the
`[tool.splent.contract]` section of `pyproject.toml`, which
`splent feature:contract --write` keeps in sync with the source. What it
reads from the environment, and its defaults, is `[tool.splent.config]`.

## Use it in a product

```bash
splent feature:add splent_feature_media
```

## Frontend

The library's image editor, on an image's detail page
(`media/admin_detail.html`), is Cropper.js: crop, rotate and reset over the
preview, and the crop saved as a new media item. Its script is
`assets/js/cropper.js`, which imports Cropper.js and its stylesheet;
`cropperjs` 1.6.2 is an npm dependency in `frontend/package.json`, locked in
`frontend/package-lock.json`, and nothing of it is vendored. The SPLENT
toolchain builds the entry `cropper` into `assets/dist/cropper.bundle.js`
and `assets/dist/cropper.css`, which the page loads, and only that page:
Cropper's `.cropper-*` classes are global. The message the editor shows when
a crop cannot be saved reaches the script in a `data-*` attribute, in the
page's language. The markup uses the shell's Bootstrap CSS, declared in
`splent.shell`, so `product:validate` checks the product provides it.

The public gallery's own script and stylesheet (`assets/js/gallery.js`,
`assets/css/gallery.css`) and the picker's (`assets/css/picker.css`) are the
feature's own code, without a build, served as they are and registered with
`register_asset`.

```bash
splent feature:compile media            # build it once, in development mode
splent feature:compile media --watch    # again on every change
splent feature:compile media --verify   # the files match assets/meta/manifest.json
splent feature:npm media outdated       # a newer Cropper.js?
```

## Develop

```bash
splent feature:test splent_feature_media
splent feature:contract splent_feature_media
```

## Release

```bash
splent feature:release splent_feature_media --dry-run --bump minor
splent feature:release splent_feature_media
```

The first command rehearses the release, its frontend gates included (the
production build, the licences of what the bundle ships and `npm audit`),
and changes nothing. The second publishes it to the git forge and to PyPI,
and a PyPI version is permanent.
