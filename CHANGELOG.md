# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- PyPI publish workflow (`.github/workflows/publish.yml`) that builds the sdist and wheel and uploads them to PyPI through Trusted Publishing (OIDC) in the `pypi` GitHub environment when a GitHub Release is published or a `v*` tag is pushed, without storing a PyPI API token (#8).

### Changed

- `RELEASING.md` documents PyPI Trusted Publishing setup, adds the publish step, and extends the release checklist with running the publish workflow and verifying the released version on PyPI (#8).

## [0.1.3] - 2026-12-26

### Added

- CI workflow running lint, build, and test stages on pull requests and pushes to `main`, with the lint, build, and test checks required before merging into `main` (#6).
- Pytest test suite with unit coverage for query processing, result mapping, and navbar template injection, plus plugin boot tests against the NetBox 4.1–4.7 compatibility matrix (#5).
- Release process documentation in `RELEASING.md`, covering changelog maintenance, release-note preparation, and release policy (#4).
- Reusable release notes template and a prepared draft for the next release under `docs/release-notes/` (#4).
- Retroactive changelog entries for releases `0.1.0`, `0.1.1`, and `0.1.2` (#4).
- Pull request template that reminds contributors to update the changelog (#4).

## [0.1.2] - 2026-12-23

### Added

- Apache-2.0 `LICENSE` file, included in the distributed package (#3).
- `SECURITY.md` with private vulnerability reporting instructions, plus README links to the license and security policy (#3).

### Changed

- Packaging release with no functional changes since `0.1.1`.

## [0.1.1] - 2026-12-23

### Added

- Support for NetBox 4.5+ by resolving navigation menus through `get_menus()` while keeping `MENUS` for NetBox 4.1–4.4 (#2, fixes #1).
- README compatibility matrix covering NetBox 4.1–4.7 with the tested patch release of each minor line (#2).

### Changed

- README hero image switched to an animated WebP; obsolete static screenshots removed.

### Fixed

- `staff_only` menu items are restricted to superusers on NetBox 4.5+, where `User.is_staff` was removed (#2).

## [0.1.0] - 2026-12-23

### Added

- Initial release of the NetBox Command Palette plugin for NetBox 4.1+.
- Keyboard-driven command palette opened with `Ctrl+K` / `Cmd+K` and attached to the NetBox global search bar.
- Live global search results from NetBox's `search_backend`, grouped with navigation entries and quick actions.
- Navigation entries and quick Add/Import actions derived from NetBox's `MENUS` registry, filtered by user permissions.
- Toggle Color Mode action and native Tabler/Bootstrap 5 Light and Dark styling with no external JavaScript dependencies.
- Plugin settings `max_search_results`, `max_search_items_per_model`, and `show_footer_credit`.
- README installation, configuration, and usage documentation with screenshots.

[Unreleased]: https://github.com/itambox-community/netbox-command-palette/compare/v0.1.3...HEAD
[0.1.3]: https://github.com/itambox-community/netbox-command-palette/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/itambox-community/netbox-command-palette/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/itambox-community/netbox-command-palette/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/itambox-community/netbox-command-palette/releases/tag/v0.1.0
