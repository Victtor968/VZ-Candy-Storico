# Contributing

Thanks for helping with this integration! Every bug report, test on a new appliance and pull request is welcome.

## Before you start

- For a bug or a new appliance, please open an issue first using one of the issue forms. This way we can agree on the fix before you write code.
- For small fixes (typos, docs, an obvious one-line bug), you can open a pull request directly.

## Development setup

The [CI and release guide](docs/ci.md) lists the versions, checks, coverage
gate and release conditions. For the Docker-based checks, run `make ci`.

For a local virtual environment, use Python 3.13 or 3.14. `make setup`
installs development and test dependencies and enables pre-commit hooks.

```bash
make setup
make check
```

If `python3` points at a different version, select the interpreter explicitly
when you create the environment, for example `VZ_CANDY_PYTHON=python3.14 make setup`.
`make check` runs linting, formatting checks, type checking and tests in that
environment. `make test` and `make test-coverage` both report and enforce
coverage. `make ci` runs the full checks in both Docker environments
and includes Hassfest.

`make develop` starts a local Home Assistant instance on
`127.0.0.1:8123` using this checkout's `config/` folder. Use a separate
development instance and test data. `make clean` also removes the local `venv/`;
run `make setup` again after cleaning.

## Pull requests

- Keep each pull request small and about one thing.
- Explain what you changed and why, in simple words.
- Record the commit and Home Assistant version. Identify simulated checks,
  observations on hardware and the specific appliance model. For a delayed
  program, report whether the request was confirmed, cancelled or ran to completion.

## Appliance compatibility changes

Keep firmware-specific settings in
[model_profiles.py](custom_components/candy/model_profiles.py) and document the
exact model and interface. The CBDO485TWME/1-S profile controls telemetry units,
delayed-start timing, polling, error and statistics reporting, and combined-cycle
drying targets. Telemetry can use exact appliance metadata or the eligible
local read-only option. The command builder requires exact metadata and checks
that the selected program and drying target support the combined cycle.

Test the matched model, a different model with the same interface, and
the local read-only selection. Use the appliance's confirmed state to
validate a programming change. [CBDO test record](docs/collaudo-cbdo.md)

For changes shared across appliances, list the affected families in the
pull request. For command availability, cover the allowed path, rejection
and recovery after a fresh poll for each affected family. Record which
cases used simulated replies and which ran on physical hardware.
[Shared command checks](docs/remote-control.md#telemetry-and-command-failures)

## Using AI tools

**Using AI assistants (Claude, Copilot, ChatGPT and others) is absolutely allowed.** Use them as much as you like.

It's only a matter of responsibility: **the author of a commit or a pull request is the only one responsible for it**, not the tool that helped write it. So:

1. **You must understand every line you send.** You should be able to answer questions about your change during the review.
2. **You must test it.** Run the checks and the tests, and if possible try the change on your appliance.
3. **No AI signatures in commits or pull requests.** Please remove lines like `Co-Authored-By: Claude ...`, links to AI sessions, or "Generated with ..." before you push. An AI can't be responsible for a change, so only the people who are should sign it.

Pull requests that look generated and never tested may be closed without a full review. Again, this is not about the tool: it's about who takes responsibility for the change.

## Questions

If something is not clear, just ask in an issue. Thanks again!
