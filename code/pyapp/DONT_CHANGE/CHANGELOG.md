# PyApp-Template launcher changelog

What changed for people who update their apps. [Versions](README.md#versions) explains the numbers.

## 1.0.0 - unreleased

First public release.

To update a copy from before 1.0.0, back up the project and run `update-launcher --allow-major` in the developer tools. Add `--zip PATH` for a downloaded launcher ZIP. Then:

- Rename `args_for_main_py` to `main_args` and `environment_for_main_py` to `main_environment` in `developer_settings.py`.
- Rename `help_url` to `help_url_or_path`.
- If you customized `taskbar_jump_list`, use a dictionary with numbered separators such as `SEPARATOR_1`. List entries, `START_MODES` and unnumbered separators are no longer accepted.
- Run Setup again. It removes the template's unchanged workflows and `.github/CONTRIBUTING.md` from your app. Your own files and the issue forms stay. It also updates the app checks workflow, which now skips checks that already passed with the same files and lists failed tests on the run's summary page, and the leak check workflow, which no longer mistakes the launcher's sample keys for secrets.

Settings for Ruff, Pyrefly and pytest are in `code/pyproject.toml`. If your project has its own `pyproject.toml` in the project folder, leave it there.
