# Releasing netbox-command-palette

This document describes how the project is versioned, how changelog entries are
maintained, how release notes are produced, and which checks are required before
a release is published.

## Versioning

The project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
(`MAJOR.MINOR.PATCH`).

- Patch releases contain backwards-compatible fixes, packaging changes, and
  documentation or hygiene updates.
- Minor releases contain backwards-compatible features and compatibility
  updates.
- Breaking changes require a major release (or a clearly flagged minor release
  before `1.0.0`) and must be listed under **Upgrade notes** in the release
  notes.

The version is declared in two places and both values must stay identical:

- `pyproject.toml` — `[project].version`
- `netbox_command_palette/__init__.py` — `CommandPaletteConfig.version`

Git tags use the `v` prefix (`vX.Y.Z`) and point to the release commit. Release
tags are protected against deletion and force-pushes. The supported NetBox range
is declared in `CommandPaletteConfig.min_version` and documented in the
compatibility matrix in `README.md`.

## Changelog

[`CHANGELOG.md`](CHANGELOG.md) follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/).

### Adding entries

- Every pull request that changes behavior, packaging, compatibility, or security
  adds an entry under `[Unreleased]` at the top of `CHANGELOG.md`.
- Place each entry in the applicable section: **Added**, **Changed**,
  **Deprecated**, **Removed**, **Fixed**, or **Security**. Keep sections in that
  order and omit sections that are empty.
- Write entries in English, from the perspective of plugin operators and
  integrators. Describe the user-visible effect, not the internal implementation.
- Reference GitHub issues and pull requests only, for example `(#123)` or
  `fixes #123`. Never include internal tracker identifiers or links.
- Do not add AI attribution, bot signatures, or generated-by footers.
- Changes with no user-visible effect (for example test-only or CI-only pull
  requests) may omit a changelog entry. Documentation and process changes that
  affect contributors belong under **Changed** or **Added**.
- If the pull request number is not known while writing the entry, add it after
  opening the pull request. The pull request template contains a checklist item
  for the changelog update.

### Cutting a release

At release time, the release manager:

1. Moves all `[Unreleased]` entries into a new `[X.Y.Z] - YYYY-MM-DD` section
   directly below a fresh, empty `[Unreleased]` heading. Use the release date in
   `YYYY-MM-DD` format.
2. Updates the link definitions at the bottom of `CHANGELOG.md` so `[Unreleased]`
   compares from the new tag to `HEAD`, and the new version links to the compare
   range from the previous tag.
3. Commits the finalized changelog together with the version bump and release
   notes.

## Release notes

Release notes are published on the GitHub Releases page for each tag. They are
derived from the matching `CHANGELOG.md` section, which is the source of truth.

### Preparation

- The reusable structure lives in
  [`docs/release-notes/TEMPLATE.md`](docs/release-notes/TEMPLATE.md).
- As soon as a release is being prepared, copy the template to
  `docs/release-notes/vX.Y.Z.md` and set the status to **Prepared**. The draft
  for the next release is prepared in
  [`docs/release-notes/v0.1.3.md`](docs/release-notes/v0.1.3.md).
- Fill the **Summary**, categorized change sections, **Upgrade notes**, and
  compatibility information from the changelog and merged pull requests. Keep
  the draft current while the release is open.
- Use English only, concise and user-facing language. Reference GitHub issues
  and pull requests exclusively (`#123`), never internal tracker identifiers or
  links. Do not include AI attribution or generated-by footers.
- Call out breaking changes, minimum and tested NetBox versions, new or changed
  plugin settings, database migrations, and required manual steps.

### Publishing

1. Finalize the version's release notes file from the `[X.Y.Z]` changelog
   section. Set the release date and status **Released** when published.
2. Create the GitHub Release with the tag `vX.Y.Z`, the title `vX.Y.Z`, and the
   finalized notes as the body. Keep the comparison link to the previous tag:
   `https://github.com/itambox-community/netbox-command-palette/compare/vPREVIOUS...vX.Y.Z`.
3. Publish the package to PyPI. The **Publish to PyPI** workflow
   (`.github/workflows/publish.yml`) runs when the GitHub Release is published
   or a `v*` tag is pushed. It verifies that the tag matches the package
   version, builds the sdist and wheel, checks the distribution metadata, and
   uploads both files to PyPI through Trusted Publishing (OIDC) in the `pypi`
   GitHub environment. If the version is already present on PyPI, the workflow
   finishes without uploading again. Re-run the failed workflow run from the
   Actions tab after the cause is fixed.
4. Verify the PyPI publication: in a fresh environment,
   `pip install netbox-command-palette==X.Y.Z` succeeds and installs the
   released version, and `https://pypi.org/pypi/netbox-command-palette/json`
   reports version `X.Y.Z` (the version also responds at
   `https://pypi.org/pypi/netbox-command-palette/X.Y.Z/json`).
5. Verify the published release page shows the expected tag, notes, and assets
   (if any).
6. Update the project website and announce the release through the project
   channels after publication.

### PyPI Trusted Publishing

The publish workflow uses PyPI Trusted Publishing with GitHub OIDC. No PyPI API
token is stored in the repository or in GitHub secrets.

One-time setup before the first publish (maintainer with access to the PyPI
project and the GitHub repository):

- Create the `netbox-command-palette` project on PyPI, or add a pending Trusted
  Publisher for a project that does not exist yet.
- Register a Trusted Publisher with owner `itambox-community`, repository
  `netbox-command-palette`, workflow filename `publish.yml`, and environment
  name `pypi`.
- The publish job runs in the `pypi` GitHub environment. Add protection rules
  such as required reviewers there when uploads should require approval.

The workflow pins `pypa/gh-action-pypi-publish` to a specific commit and
requests only the permissions it needs: `contents: read` for the build job and
`id-token: write` for the publish job. The `pypi` environment is the only place
where the short-lived OIDC token is issued.

## Release policy

- **Feature releases** ship user-visible features or compatibility updates.
- **Hygiene and security releases** follow directly after a feature release when
  packaging, documentation, CI, dependency, or security follow-ups are needed.
  They are released as a separate patch release instead of delaying the feature
  release.
- **No version bump while a known vulnerability is open.** Known vulnerabilities
  are fixed before a release is cut. Security reports are handled privately via
  GitHub Security Advisories as described in [`SECURITY.md`](SECURITY.md); the
  fix, advisory, and release are coordinated, with the changelog entry placed
  under **Security** and no details published before disclosure.
- Security fixes are provided for the latest released version.
- Pull requests merge only when all required checks are green.
- PyPI releases are uploaded through Trusted Publishing (OIDC) in the `pypi`
  environment. Never add a PyPI API token to the repository or GitHub secrets.
- Never commit secrets to the repository, release notes, or logs.

## Release checklist

- [ ] All intended changes are merged to `main` and required checks are green.
- [ ] No known vulnerability is open against the supported version.
- [ ] Version chosen according to Semantic Versioning.
- [ ] `CHANGELOG.md` finalized: `[Unreleased]` moved to `[X.Y.Z] - YYYY-MM-DD`,
      new empty `[Unreleased]` added, compare links updated.
- [ ] Release notes for `vX.Y.Z` finalized from the changelog section and saved
      under `docs/release-notes/`.
- [ ] Version bumped in both `pyproject.toml` and
      `netbox_command_palette/__init__.py`.
- [ ] Release preparation pull request opened and merged with green checks.
- [ ] Tag `vX.Y.Z` created on the release commit and pushed.
- [ ] GitHub Release published as `vX.Y.Z` with the finalized release notes.
- [ ] PyPI publish executed: the `publish.yml` workflow ran for `vX.Y.Z` and
      uploaded the sdist and wheel (or skipped because the version was already
      on PyPI).
- [ ] PyPI publication verified: `pip install netbox-command-palette==X.Y.Z`
      succeeds in a fresh environment, and
      `https://pypi.org/pypi/netbox-command-palette/json` reports version
      `X.Y.Z`.
- [ ] Compatibility matrix re-checked when NetBox support or packaging changed.
- [ ] Project website updated and release announced after publication.

## Commit and merge conventions

- Use the release commit message `Release X.Y.Z` for the version bump commit.
- Squash and merge commits carry the repository trailer:
  `Co-authored-by: René Rettig <rene@itambox.dev>`.
- Do not add AI attribution, bot signatures, or generated-by footers to commits,
  pull requests, comments, or release notes.
