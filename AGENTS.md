# AGENTS.md

How to work on this repository: the Cozify HUB integration for Home Assistant (domain `cozify_hub`),
published through the Home Assistant Marketplace. Read this before changing code or making a release.
Contributors' guidelines are in `.github/CONTRIBUTING.md`.

## Rules

- **Code is always English**: identifiers, comments, docstrings, file names, view paths, option and
  state values. User-facing text lives in `translations/` (en, fi, sv) and `strings.json`; word lists
  that match what users type in their own language are data.
- **This repository is public.** Never commit anything from a real home: serial numbers, hub ids, tokens,
  MAC or IP addresses, Wi-Fi names, people's or place names, appliance lists, dated measurements or
  screenshots of a real installation. Tests use placeholders (`SN-A01-0000`, `192.0.2.x`, `example.com`).
- **Commits, pull requests and release notes** describe the change. They do not name tools or
  assistants used to write it.
- Every change comes through a pull request to `main` (squash merge, one approval, checks green).
  Maintainers' branches are `feature/*`; they cannot be force-pushed.

## Development flow

- **This repository is the source.** Contributors fork it, work on a branch of their fork and open a
  pull request against `main`. A copy developed elsewhere is never exported over this repository:
  that would overwrite fixes made here.
- **`main` is where development happens, and every release is made from it**, release candidates
  included, whenever the maintainers decide. There are no release or hotfix branches: a fix, also one
  to a released version, goes to `main` through a pull request and the next release carries it.
  Maintainers' own branches in this repository are `feature/*`. This is enforced: the ruleset
  "Protect branches" lets only `feature/*` and `dependabot/*` be created, `Sanity` fails a pull request
  that does not target `main`, the "Release" workflow refuses a tag that is not on `main`, and releases
  are immutable.
- **Contributors do not change the version** in `manifest.json`; the release sets it. A development copy must never carry a version above the next release: the
  Marketplace would not offer the real release over it.
- **Versions:** semantic versioning, `X.Y.Z` (Z fixes, Y features, X needs action from users),
  release candidates `X.Y.Z-rcN`, tags without `v`.

## Quality scale

The target is the [Home Assistant integration quality scale](https://contributors.home-assistant.io/core/quality-scale/),
one tier at a time: **Bronze and Silver reached, Gold next**. Custom integrations get no tier
and the Marketplace shows none; the scale is our own bar. Every rule and its state is in
`custom_components/cozify_hub/quality_scale.yaml` (`done`, `todo`, or `exempt` with a reason).
hassfest does not read the file for custom integrations, so `tests/test_quality_scale.py` checks that
every rule is listed and that Bronze and Silver have no `todo` (extend the check to each tier as it is reached). A change that breaks a `done`
rule is a bug; a change that completes a rule updates the file in the same pull request.

**Bronze** (20 rules) is what it takes to be a sound integration: set up from the UI with a config
flow that tests the connection before creating the entry and allows one entry per hub; setup fails
cleanly (`ConfigEntryNotReady`) when the hub is unreachable; config-flow tests cover every path;
per-entry state in `entry.runtime_data`; a shared coordinator; entities with a unique id and
`has_entity_name`; polling at a sensible interval; brand images; README covering what it is,
installing and removing. Here it is reached; actions, conditions, triggers, entity event setup and
dependencies are exempt (there are none).

**Silver** (10 rules) is what makes it reliable in daily use, and it is reached:

- `action-exceptions`: entity actions count, not only registered ones. Every command goes through
  `send_command` in `entity.py`, which turns an API error into `HomeAssistantError`, so a command the
  hub does not take fails the action instead of disappearing into the log.
- `log-when-unavailable`: the coordinator raises `UpdateFailedUnreachable` (plain `UpdateFailed` before
  Home Assistant 2026.12) when the hub does not answer and `UpdateFailed` for an answer it cannot read,
  so the loss is logged once and the recovery once. Never log a failed poll yourself, and never let an
  unexpected exception out of `_async_update_data` (the coordinator logs those on every poll).
- `entity-unavailable`: `available` combines `super().available` with the device being in the hub's
  list and not reported unreachable; scenes are coordinator entities too.
- `test-coverage`: above 95 % for every module, in both test environments:
  `pytest --cov=custom_components.cozify_hub --cov-report=term-missing`. Commands are tested at the
  HTTP level (the `hub_http` fixture, on `aioclient_mock`), so a test asserts the exact body the hub
  receives; `hub_api` patches the client away and is for tests about Home Assistant's side only.
- Also: unloading, installation parameters (every setup field in the README under its form label),
  `PARALLEL_UPDATES` in every platform, re-authentication, an owner. Configuration parameters are
  exempt (no options).

**To Gold** (the best experience): `diagnostics` (redacted), `reconfiguration-flow` (change the
hub's address), `discovery` and `discovery-update-info` (find the hub on the network and follow its
address), `dynamic-devices` and `stale-devices` (devices added to or removed from the hub appear and
disappear), `entity-translations` with the entity-name language choice as in the HAN integration,
`exception-translations` (the `HomeAssistantError`s of `send_command` and the coordinator's
`UpdateFailed` get translation keys), `icon-translations`, `entity-disabled-by-default`,
`repair-issues`, and the README sections `docs-supported-devices`, `docs-examples`, `docs-use-cases`
and `docs-known-limitations`. Platinum adds `strict-typing`.

## Supported Home Assistant versions

The two latest monthly Home Assistant releases are **supported**: their checks block the merge, and a
break there is fixed. The four releases before them **work**: they are tested, and one that breaks
raises the minimum instead of being fixed. `hacs.json` `homeassistant` is the oldest of the six.

`.github/workflows/tests.yml` runs the tests on each of the six releases: up to 2026.10 with
`pytest-homeassistant-custom-component` (it stopped at 2026.10), from 2026.11 on with
`pytest-homeassistant`, which Home Assistant core publishes for every release. The two are never
installed together; `tests/common.py` and `tests/conftest.py` work with either.
`.github/workflows/ha-release-watch.yml` opens an issue when a new Home Assistant release
moves the window or the test package catches up. Moving the window means: the matrix in `tests.yml`,
`hacs.json`, the pin in `requirements_test.txt`, the supported versions in `README.md`, the required
checks on `main` (below), and a release. GitHub disables scheduled workflows in a public repository
after 60 days without activity; if the watch has stopped, enable it again under Actions.

## Checks

- `validate.yml`: `hacs/action` and `hassfest`.
- `tests.yml`: pytest per Home Assistant release.

**Required on `main`** (ruleset "Protect default branch"): `Hassfest`, `HACS`, `Sanity` and the pytest checks of
the two supported Home Assistant releases (now `pytest (HA 2026.11)` and `pytest (HA 2026.12)`). When
the window moves, change these names in the ruleset once the new checks have passed on that pull
request and before merging it: the pull request no longer runs the old check, so it would wait for it
for ever.

## Marketplace requirements

- `hacs.json` in the root, `name` and `homeassistant` (the minimum version) set.
- **The Marketplace installs a ZIP attached to the release** (`hacs.json`: `zip_release`, `filename`
  `cozify_hub.zip`), not the repository's files, so a release without the ZIP cannot be installed.
  Releases are published by the workflow "Release" when their tag is pushed (see Making a release): it builds the ZIP from
  `custom_components/cozify_hub/`, checks that the manifest version is the tag, attaches it to the draft
  and publishes it. The ZIP's downloads are the download counts the README shows.
- `manifest.json`: `domain`, `documentation`, `issue_tracker`, `codeowners`, `name`, `version`.
  `version` must equal the release tag. Versions sort in AwesomeVersion order:
  `0.1.2 < 0.2.0-rc1 < 0.2.0`.
- Brand images in `custom_components/cozify_hub/brand/`.
- **Users get the latest published GitHub release.** A tag alone is not shown. The release body is
  what Home Assistant shows as the update notes.
- The Marketplace catalog refreshes about every 4 hours and Home Assistant reads it about every 6
  hours, so a release reaches users within about 10 hours. An update needs a restart.

## Making a release

1. **Releases are made from `main` only.** Set the version in `manifest.json` through a pull request
   to `main` (with the change that needs it, or on its own) and merge it.
2. **Release candidate:** version `X.Y.Z-rcN`. Publish a GitHub **pre-release** with tag `X.Y.Z-rcN`
   on that `main` commit: create it as a **draft** (pre-release) with the release notes as its body (below), then
   push the tag `X.Y.Z-rcN` to that commit. The "Release" workflow runs on the tag, attaches the
   ZIP and publishes the draft. Never publish a release by hand: published releases are
   immutable, and one without the ZIP cannot be installed. Testers turn
   on the repository's Pre-release switch in the Marketplace; nobody else is offered it. Test on a
   real Cozify HUB, upgrading from the previous release: devices and entities, their names and
   history, controls.
3. **Final, only after the release candidate has been tested on a real Cozify HUB and a maintainer
   has said to release:** version `X.Y.Z` in `manifest.json` merged to `main`, then a regular GitHub
   release with tag `X.Y.Z` on that commit, as a draft with the release notes, and the tag pushed; the
   "Release" workflow publishes it as above. Tags have no `v` prefix.
4. Version tags cannot be changed or deleted except by organisation admins. Do not reuse a version.

Before tagging, check the diff for private details and non-English code (see Rules).

### Release notes

**The GitHub release is the only changelog.** There is no `CHANGELOG.md` or other notes file: the
Marketplace and Home Assistant show the release body, and nothing reads a file. Write the body in
English, in this shape:

```markdown
One or two sentences: what changes for the user.

**Do I need to do anything?** No. Update and restart Home Assistant. (Or exactly what to do.)

<details>
<summary>Technical details</summary>

- One line per technical change.

</details>
```

A final release's notes cover everything since the previous final release, not only the last
release candidate.

## Pull request checks

The workflow "Pull request checks" (job `Sanity`, `tools/pr_check.py`, also run by the tests on the
tree) refuses:

- a `CHANGELOG`, `CHANGES`, `HISTORY`, `NEWS` or `RELEASE_NOTES` file;
- build output, local state and secrets (`*.pyc`, `.coverage`, `tests/testing_config/.storage/`,
  virtual environments, `.env`, keys);
- files over 1 MiB;
- translations whose keys differ from `strings.json`;
- commit messages that name a tool or an assistant (`Co-Authored-By` of one, session links);
- a manifest version older than the base branch's;
- a pull request that does not target `main`.

Private details from a real home cannot be detected reliably: check the diff for them yourself.
