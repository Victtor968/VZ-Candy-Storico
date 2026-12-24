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
`custom_components.candy` through the defaults in [`pytest.ini`](../pytest.ini).
Both jobs run with the checkout mounted
read-only and Docker networking disabled. Percentages can differ because
HA 2025.10.4 exercises the Voluptuous fallback and HA 2026.12.3 uses Probatio.

Download the HTML coverage reports from **Artifacts** at the bottom of the
GitHub Actions run page. Each job uploads its own report, named
`coverage-ha-2025.10.4` or `coverage-ha-2026.12.3`. Extract the ZIP and open
`index.html` to see the totals and the covered and missed lines by file.
The terminal coverage summary and the 99.50% threshold still apply in CI.

To run both suites, the static checks, the coverage gates, the ZIP smoke test
and Hassfest locally, use Docker Compose v2, Git and Python 3:

```sh
make ci
```

To run one full suite or a targeted selection:

```sh
docker compose build test
docker compose run --rm --no-deps -T test
docker compose run --rm --no-deps -T test python -m pytest --no-cov -p no:cacheprovider \
  tests/test_coordinator_resilience.py
```

A plain `python -m pytest` from the repository root, `make test`,
`make test-coverage`, `make check` and the Compose test command all use the
same gate. For a deliberately targeted run, `--no-cov` disables the coverage
report and threshold while keeping the Home Assistant preload. For
HA 2025.10.4, build and run `test-2025-10-4` instead.

### Pytest startup on HA 2026.12.3

On `b22c7e1`, collecting tests with `-p respx` reproduces an import-order
failure before test collection in the HA 2026.12.3 image. The error says
`httpx was already imported`. Commit `cb5dd44` adds `-p homeassistant` to
[`pytest.ini`](../pytest.ini) so Home Assistant can initialize its HTTP client
before third-party pytest plugins load. The Compose command keeps those
options, and normal plugin discovery remains enabled. Avoid clearing
`addopts` when reproducing test results on this version.

### Build reproducibility

The [test Dockerfile](../docker/Dockerfile) uses Debian-based Python images
by OCI digest. The compiler and operating-system libraries come from the
pinned image. The test image installs the versions and SHA-256 hashes in the
lock for [Python 3.13](../docker/requirements-3.13.lock) or
[Python 3.14](../docker/requirements-3.14.lock). These files record the full
Python package set for the matrix. [Build backends](../docker/build-backends.lock)
are pinned separately for the packages that compile from source. Pip
checks the installed dependency graph and verifies offline that the
development and test requirements are satisfied by the locks.

The local development requirements retain their compatibility ranges.
The Docker locks cover Linux x86-64 and ARM64 artifacts. A build still
requires access to the pinned images and Python artifacts. Builds on
different architectures can select different wheels and produce different
image bytes. Updating the matrix means resolving the development and test
requirements for each supported Python version, recording the new exact
versions and approved Linux artifact hashes, and rebuilding and testing
both environments.
See [Docker's guidance on base images](https://docs.docker.com/build/building/best-practices/#pin-base-image-versions)
and [pip's guide to repeatable installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/).

For a CI discrepancy, record the commit, architecture, image ID and
the pytest command. Run `make ci` from a clean checkout when comparing it
to GitHub. Tests see the mounted working tree and the ZIP uses committed
files from `HEAD`.

### Official Home Assistant image

The optional runtime check starts Home Assistant 2026.12.3 with simulated
device replies and networking disabled. It checks loading, restart,
unload, setup, reconfiguration and entity identity in the official image.
It is a separate smoke check from the pytest matrix.

```sh
docker compose run --rm --no-deps -T runtime
```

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
metadata. See the [CBDO485TWME/1-S hardware record](collaudo-cbdo.md) and
the [Marketplace migration status](distribution.md#marketplace-and-hacs)
for the remaining installation checks.

## Release gate

Before a maintainer pushes a release tag, verify the release candidate on the
target appliance and check the version in
[`custom_components/candy/manifest.json`](../custom_components/candy/manifest.json).
The automatic release accepts stable tags of the form `vMAJOR.MINOR.PATCH`.
The release upload requires successful matrix and package checks. The workflow
checks that the tag matches the manifest and still points at the tested commit. Existing release assets are protected from overwrites.

The release asset `candy-<version>.zip` contains `candy/` at its root for
manual installation. The license notice is copied with the integration.
Marketplace and HACS use `custom_components/candy/` from the repository
revision. [`hacs.json`](../hacs.json) declares Home Assistant 2025.10.4 as
the minimum for released versions. The [distribution guide](distribution.md)
explains how a revision is selected and what the package checks cover.
