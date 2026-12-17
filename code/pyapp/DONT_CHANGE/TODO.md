# TODO

can i add jumplist to compilation optionally default on?

should i have in releas the full template and DONT_CHANGE and always an upgrade notice?

how to tell AI/users how it should format the relaes note and how to update note of the template?

mention somwhere how long the tests roughly take. maybe even in gui when beig laiunched

when i open an app and it prompts me to start new or whatever. if it is minized to tray it should come foregorudn if i chose that button. what are options atm? i guess it should offer to shw old (working with system tray aswell)/open new/restart. right buttons for whta policy allows.

does the system tray work with my windwos "minimize to system try" on right click - button. can i recreate that actaully somehow?


## 0. Future

find bugs, problems and performance improvements. Suggest feature ideas and ways to improve the project

look at all dev setgins if prio is corret and order
improve developer settings

fix readme and suggested readme

add a way to jumplist and shrotctu start and other python script. maybe main2.py

- jump-list: help via help_url? And somehow at other places. Or a help md/txt?. re or abs path

shoudl i offer to take out dependencies for pyproject and move over to dev settings? maybe just smart enough to read always? but one should kind of commit to framework.
how can i make it standalone again wihtouit app after moveing over? 
ask AI how to deal with preexsiting pyrpject in code or root folder. if i should just read it and accept as input for eg name and pacakgs i guess. and it should then refer in dev setting to those as sometihn like app name = "see pyproject.toml" and so on for common files that do that
how to deal with pyreflyy and ruff needing changes if someone has them in tomls or pyprojects?
can i dissoble camacondas pyproject toml fully in dev settings. should i auto do that with a tool? should i prompt to dissoble?

## 1. Release validation and publishing

- Test update prompt for auto see new releease
- Check crash options
- I guess check all option menus. Ask AI to give do a showcase of all common interfaces
- Ask AI if it can improve presentation somewhere
- Ask AI if all tests are reasonable and if tests are missing
- Ask AI in end for big review
- Ask AI to remove backwards compatibility

**Manual tests that no automated test covers:**
- Test compilation
- Test auto update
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

- Have jump list as readme screenshot. Or I guess all in gif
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
