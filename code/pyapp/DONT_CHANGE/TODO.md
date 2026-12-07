# TODO

i guess project layouit is still nice in root readme

- How would the app create a shortcut to, e.g., a captures folder? A system to add shortcuts with
  the default icon. also as jumplist in rightclick in taskbar.

- is it collecting as much useufl for issue report as resonable.
- can it also report issuse for problems in pyapp template? hwo hhould i implement this? auto offer if detects problem but backend is unlikely to break i guess? i should add a batch to pyapp folder to report problem or feature requiest. one for the pyapp tempalte and one for the app built on it

add: "Let apps declare folder shortcuts and jump-list entries. The existing TODO suggests a captures folder. A label and path in developer settings could expose “Open captures” or “Open exports” through the same shortcut lifecycle Setup already manages. Existing proposal"

## 1. Release validation and publishing

**Manual tests that no automated test covers:**
- Click a Windows notification and its "Open log" / "Open crash log" buttons (only checked as XML
  that Windows accepted).
- A clean PC: Windows Sandbox (built into Windows 11 Pro; on Home use a VM) has no Python, uv or Git.
  Download the zip, run Setup, start every shortcut. Also a new app made from the template and
  first use by someone else.
- A user name with non-ASCII characters or a space, a project inside a OneDrive-synced Documents
  folder (Files On-Demand, file locks during sync), and a moved and a copied project folder.
- A company-locked PC if you can get one: PowerShell Constrained Language Mode or blocked script
  execution (the notification helper and the toast fail), AppLocker, a proxy that needs
  `use_system_certificates`.
- Windows 10 (claimed to work, untested).
- Pin a shortcut to the taskbar, crash the app, check it stays on the pin; then move the folder,
  run Setup, re-pin.
- Silent crash while minimized (no earlier prints, then an exception): `bring_to_front_after_failure`
  restores the window.
- Setup, start twice (second start fast), Stop on the example window (closes by itself),
  Logs/Settings/Edit main.py shortcuts, the `status`, `change-python` and `make-self-contained` dev
  tools, a failing `main.py` (black window, traceback, "(no Terminal)" grouping).
- The developer settings' appearance.
- Every browser-terminal button: labels, icons, order, touchpad resizing.
- Every dev and launcher tool.
- Linux (WSL: the test suite, and "Start without launcher --LINUX.sh").
- Every error handling path (build errors into files), including no-terminal starts with a custom
  GUI and without a GUI.
- The Git report button.
- Ctrl+click a frame's `path:line` in a crash report in Windows Terminal (`traceback_link_editor`):
  does Windows Terminal open `vscode://` / `pycharm://` links, or only http, https and file?
- `app_update_repository`: a real release newer than `app_version` shows one notification; its click
  opens the release page.

**Before tagging:**
- Review all READMEs.
- Fix the cut-off home folder path in the "Before" row of `taskbar-comparison.png`.
- Reset `CHANGELOG.md`.
- Tag the release on GitHub (v1.0.0, semantic versioning), update the repository description

## 2. Documentation & READMEs

- Trim the README: move most of "Common settings" (taskbar, minimize-to-tray and notification
  paragraphs) to `docs/RUNTIME_OPTIONS.md`; cut the long "Building your app" paragraph about working
  folders and the second traceback image; trim the comparison table to about 10 rows.
- Screenshots/GIF: shortcut icons, terminal appearance, taskbar grouping, colored traceback.
- Comparison image: launcher batch, terminal and Tkinter default icon and name, versus only my app
  on the taskbar.
- README mentions:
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
