# CI and release pipeline

GitHub Actions runs the checks below. [Contributing](../CONTRIBUTING.md)
describes the local development setup.

| Workflow | Trigger | Required work |
| --- | --- | --- |
| [Lint](../.github/workflows/lint.yml) | Push to or pull request into `main` or `develop`, plus manual dispatch | Both Home Assistant test jobs, Hassfest, HACS, and a manual ZIP smoke test |
| [Validate](../.github/workflows/validate.yml) | Saturdays at 03:00 UTC, plus manual dispatch | Hassfest, HACS and the ZIP smoke test |
| [Release](../.github/workflows/release.yml) | Push of a matching `v*.*.*` tag | Both test jobs and package checks, then a verified manual-install ZIP attached to the release |

On a pull request, the workflows check the revision GitHub prepares for that
PR. On a tag push, they check the tagged commit. HACS fetches the exact commit
checked out for validation. Its GitHub token has read-only repository access.
The job that uploads release assets has write access.

## Test matrix

| Home Assistant | Python | Docker Compose service |
| --- | --- | --- |
| 2025.10.4 | 3.13.11 | `test-2025-10-4` |
| 2026.12.3 | 3.14.10 | `test` |

The [matrix workflow](../.github/workflows/test-matrix.yml) verifies the
installed Home Assistant and Python versions before running Ruff lint,
Ruff formatting, ty and pytest. Each job requires **99.50% line coverage** for
`custom_components.candy`. Coverage is checked per environment. Both jobs run
with the checkout mounted read-only and Docker networking disabled. Percentages can differ
because HA 2025.10.4 exercises the Voluptuous fallback and HA 2026.12.3
uses Probatio. Pytest loads Home Assistant before third-party plugins so
Core can initialize its HTTP client. The normal plugin discovery remains enabled.

To run both suites, the static checks, the coverage gates, the ZIP smoke test
and Hassfest locally, use Docker Compose v2, Git and Python 3:

```sh
make ci
```

To run one full suite or a targeted selection:

```sh
docker compose build test
docker compose run --rm --no-deps -T test
docker compose run --rm --no-deps -T test python -m pytest -p no:cacheprovider \
  tests/test_coordinator_resilience.py
```

The targeted command overrides the Compose test command and omits the coverage
gate. Substitute `test-2025-10-4` to run the same check in the older environment.

## Package checks

The [package workflow](../.github/workflows/package-validation.yml) runs
Hassfest and HACS using the official images fixed by digest in
[`compose.yaml`](../compose.yaml). Hassfest checks the local integration.
HACS checks GitHub repository metadata and the files at the checked commit.

```sh
docker compose run --rm --no-deps -T hassfest
python3 scripts/package_release.py --output-dir /tmp/vz-candy-package
```

The second command reads the committed files from `HEAD` and creates a local
ZIP. The full HACS check runs on GitHub because it needs repository metadata
and an accessible commit. A passing package check covers package structure and
metadata. Hardware and Marketplace installation results are tracked
separately in the [Italian validation record](VZ-Candy-IT.md).

## Release gate

Before a maintainer pushes a release tag, verify the release candidate on the
target appliance and check the version in
[`custom_components/candy/manifest.json`](../custom_components/candy/manifest.json).
The automatic release accepts stable tags of the form `vMAJOR.MINOR.PATCH`.
The release upload requires successful matrix and package checks. The workflow
checks that the tag matches the manifest and still points at the tested commit. Existing release assets are protected from overwrites.

The release asset `candy-<version>.zip` contains `candy/` at its root for
manual installation. The license notice is copied with the integration.
Marketplace and HACS use `custom_components/candy/` from
the repository version because [`hacs.json`](../hacs.json) uses the source
layout. It sets Home Assistant 2025.10.4 as the minimum release version.
