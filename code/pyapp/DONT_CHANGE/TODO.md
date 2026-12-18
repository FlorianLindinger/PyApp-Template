# TODO

is start menu order working
is presentaion in setup nice. also titel and icon

make proper viedo of comparins of the tempate opening wiht splash scrwnn tasnd taskbbar and so on

Before the final check: please don't run Setup yet; I'll tell you when the rename is pushed. Then look at the Start Menu folder and type "PyApp" in Start to confirm the search still finds everything.

## 1. Before the 1.0.0 release

**README**

- Rework the text; the earlier version may have been better. Compare with `archive/README.md` and
  `archive/README_suggestion.md`.
- Redo the GIF, and show "Your\nIcon" in the icon.
- Review all other READMEs.
- Check that the points under [README points](#4-readme-points) are covered.

**Settings and interface**

- Check the priority and order of all developer settings, their appearance and what to improve.
- Go through all option menus and crash options. Ask AI for a showcase of all common interfaces and
  for presentation improvements.

**Publish**

- Ask AI which tests are missing.
- Ask AI for a final big review.
- Tag v1.0.0 on GitHub and update the repository description.

## 2. Manual tests that no automated test covers

**Updates and notifications**

- Auto update, including the prompt when a new release appears.
- `app_update_repository`: a real release newer than `app_version` shows one notification; its click
  opens the release page.

**Other PCs and folders**

- A new app made from the template, and its first use by someone else (a clean PC with the ZIP
  downloaded in Edge is covered by `test_clean_windows.bat`).
- A project inside a OneDrive-synced Documents folder (Files On-Demand, file locks during sync), and a
  copied project folder. The Windows VM test covers a moved folder and a user name with a space and "ü".
- A company-locked PC if you can get one: PowerShell Constrained Language Mode or blocked script
  execution (the notification helper and the toast fail), AppLocker, a proxy that needs
  `use_system_certificates`.
- Windows 10 (claimed to work, untested).

**Start, stop and crash**

- Setup, start twice (second start fast), Stop on the example window (closes by itself),
  Logs/Settings/Edit main.py shortcuts, the `status`, `change-python` and `make-self-contained` dev
  tools, a failing `main.py` (black window, traceback, "(no Terminal)" grouping).
- Pin a shortcut to the taskbar, crash the app, check it stays on the pin; then move the folder,
  run Setup, re-pin.
- Silent crash while minimized (no earlier prints, then an exception): `bring_to_front_after_failure`
  restores the window.
- Every error handling path (build errors into files), including no-terminal starts with a custom
  GUI and without a GUI.
- Ctrl+click a frame's `path:line` in a crash report in Windows Terminal (`traceback_link_editor`):
  does Windows Terminal open `vscode://` / `pycharm://` links, or only http, https and file? Also
  click a log path in a folder with "ü" in its name.

**Tools**

- Every browser-terminal button: labels, icons, order, touchpad resizing.
- Every dev and launcher tool.
- The Git report button.

## 3. Later: a second script (main2.py)

Start another Python script from a shortcut and the jump list. Proposed design, not built:

- Arguments via the jump list: i guess via windwow prompt
- **Settings:** `second_script_path = "..\\main2.py"`,
  `second_script_shortcut_name = f"{program_name} (Tool)"` and
  `second_script_launch_mode = "terminal"`. Nothing appears until the file exists.
- **Shortcut and menu:** Setup adds a shortcut and a `second_script` jump list entry. Its icon is the
  app icon with a replaceable `second_script_symbol.png`.
- **How it runs:** the same environment, packages, logs and crash handling as `main.py`, started
  through a new `B\T.bat`.
- **Risk:** it touches the instance registry, app IDs, Stop and the compiled builds, so a wrong guess
  could break the main app.
- **Open:** instance policy, logs, taskbar grouping, and whether compilation builds both scripts.

## 4. README points

- Workflows and tools; automatic package mapping for missing imports.
- Why no compilation: code can't be inspected or changed, antivirus triggers, slow start, hard to
  share in Git, licensing, large files to transfer, slow first run when compiling on the user's PC.
- No terminal needed for debug runs; log and crash log automatically.
- Quick installation with uv compared to classic pip.
- No Python or uv installation needed; fast Python version switch.
- Robust against global Python changes (own installation and local venv).
- Plug-and-play license and `.gitignore` rules.
- Small launcher; portable folder (including the local venv).
- Better tracebacks without the launcher's wrapper frames.
- `settings.py` with a shortcut to it.
- Automatic shortcuts, also on the desktop and in the Start Menu, with automatic icons; good icons
  from one PNG, including variants for the different shortcuts.
- Name and icon change on success and failure (terminal), with their own icons.
- As compatible as possible with restrictive company-managed Windows.
- Deliberately short launcher names against the Windows path length limit in deep folders.
- The icon on the opened terminal, which normally isn't possible when the terminal should stay
  open on a crash (shortcut to cmd).
- Invisible background app with log, crash log and Stop button.
- GUI windows grouped with the starter on the taskbar automatically; otherwise an app ID would
  have to be baked into the shortcut, which is not trivial.
- "Fully reviewable code, no black box"; uv (shared cache, portable mode).
