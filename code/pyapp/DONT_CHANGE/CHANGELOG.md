# PyApp-Template launcher changelog

What changed for people who update their apps. [Versions](README.md#versions) explains the numbers.

## unreleased

## 1.0.0 - 2026-12-18

First public release.

To update a copy from before 1.0.0, back up the project and run `update-launcher --allow-major` in the developer tools. Add `--zip PATH` for a downloaded launcher ZIP. Then:

- Rename `args_for_main_py` to `main_args` and `environment_for_main_py` to `main_environment` in `developer_settings.py`.
- If you customized `taskbar_jump_list`, use a dictionary with numbered separators such as `SEPARATOR_1`. List entries, `START_MODES` and unnumbered separators are no longer accepted.
- Run Setup again. It removes the template's unchanged workflows and `.github/CONTRIBUTING.md` from your app. Your own files and the issue forms stay.

Settings for Ruff, Pyrefly and pytest are in `code/pyproject.toml`. If your project has its own `pyproject.toml` in the project folder, leave it there.
