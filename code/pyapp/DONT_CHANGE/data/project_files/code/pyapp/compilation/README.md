# Compilation tools

Double-click **Compilation Tools.cmd** in this folder (or choose *compilation* in
`Open Developer Tools Menu.cmd`). Compilation is optional; normal app starts never use it.

This folder holds only settings: `settings.json` (which preset to build), `presets.json` (the
presets) and `linux_settings.json` (the Linux build). They belong to your app; commit them.
The builds go to `code/pyapp/compilation/output/windows/<preset>/` and `code/pyapp/compilation/output/linux/<preset>/`,
which Git ignores. Each build replaces the previous build of the same preset completely, so no
old file stays behind; `--keep` builds into a new folder with the date and time instead.

- [Nuitka or PyInstaller](#nuitka-or-pyinstaller)
- [Presets](#presets)
- [Settings to supply](#settings-to-supply)
- [Commands and precedence](#commands-and-precedence)
- [What happens](#what-happens)
- [Taskbar menu](#taskbar-menu)
- [Building on GitHub, with proof of origin](#building-on-github-with-proof-of-origin)
- [Repeated builds](#repeated-builds)
- [Logs and crash reports](#logs-and-crash-reports)
- [Version details and update check](#version-details-and-update-check)
- [Splash screen](#splash-screen)
- [License texts](#license-texts)
- [Where your app saves its files](#where-your-app-saves-its-files)
- [Installing packages while the program runs](#installing-packages-while-the-program-runs)
- [Uninstalling](#uninstalling)
- [Buttons for version, source code and help](#buttons-for-version-source-code-and-help)
- [Prerequisites and validation limits](#prerequisites-and-validation-limits)
- [Linux builds](LINUX.md)

## Nuitka or PyInstaller

Each preset names its compiler with `"backend"`: `"nuitka"` (the default when it is missing) or
`"pyinstaller"`.

| | Nuitka | PyInstaller |
| --- | --- | --- |
| How | Translates the code to C and compiles it | Bundles Python, the bytecode and the packages |
| Build time | Minutes; needs a C compiler (downloads one if missing) | Seconds; no C compiler |
| Program | Faster code, smaller with LTO; code is harder to read back | Same speed as Python; bytecode is easy to extract |
| Packages | Very good; some need Nuitka plugins | The widest support through its built-in hooks |
| Single `.exe` | Unpacks on start | Unpacks on start; antivirus false alarms are more common |

Try `pyinstaller` when a Nuitka build fails or takes too long; use Nuitka for the build you ship
when speed or keeping the code private matters. Linux builds (*compile-linux*) use Nuitka.

## Presets

Edit **settings.json** to choose the default; edit **presets.json** to customize/add presets.
Both belong to your app and survive replacing `DONT_CHANGE`. Preset names use lowercase
letters, numbers, hyphens or underscores.

What each choice means (*compilation-help* in the menu, and `h` where *compile-app* asks for the preset, show this too):

| Choice | Advantages | Disadvantages |
| --- | --- | --- |
| Folder | Starts fast; fewer virus scanner false alarms | Many files: people must copy or extract the whole folder |
| Single `.exe` (`onefile`) | One file to send and to start | Starts slower, because it unpacks itself each time; virus scanners complain more often |
| Console | Shows prints and errors; `input()` works | A black window beside a GUI |
| No console (`gui`) | Only the app's own window | Prints go only into the log; `input()` fails |
| Nuitka | Often faster code, harder to read back | Builds take minutes and need a C compiler (downloaded if missing) |
| PyInstaller (`pyinstaller`) | Builds in seconds; works with most packages without extra settings | Not faster than Python; the code is easy to extract |
| `small` | A smaller folder | No docstrings and asserts: a package that needs them fails |
| `release`, `release-gui` | Smaller and often faster | The slowest builds; without Nuitka's hints when something is missing |

Not sure? Try `pyinstaller-gui` (GUI app) or `pyinstaller` (console) first, because they build in seconds. To hand
over a GUI app as one file, use `onefile-gui` or `pyinstaller-onefile-gui`.

| Preset | Result | Use |
| --- | --- | --- |
| `development` | Console + standalone folder; unbuffered Python output | Integrating packages/resources and diagnosing failures |
| `standalone` | Console + standalone folder | Recommended first distribution; copy the **whole `.dist` folder** |
| `onefile` | Console + single executable | Convenience distribution after standalone works; extracts its payload on startup |
| `gui` | Standalone folder without a console | A GUI app |
| `onefile-gui` | Single executable without a console | The usual way to hand over a GUI app |
| `small` | Console + standalone folder without docstrings, asserts and test tools | A smaller folder |
| `release` | Console + standalone folder, `--deployment`, LTO where the C compiler supports it | The build you ship |
| `release-gui` | Like `release`, without a console | The build you ship for a GUI app |
| `pyinstaller` | PyInstaller: console + folder | Quick builds without a C compiler |
| `pyinstaller-gui` | PyInstaller: folder without a console | Quick GUI builds; fewer antivirus false alarms than one file |
| `pyinstaller-onefile-gui` | PyInstaller: single executable without a console | Quick GUI handover; antivirus may flag it |

Normal Python checks and Nuitka's standard compiler/cache choices stay enabled. These are not
antivirus-safe or performance guarantees. Cleanup removes marked project output and preserves
shared compiler caches.

## Settings to supply

| Setting | Value / when to change it |
| --- | --- |
| `preset` | Start with `"standalone"`; use `"gui"` for an app that needs no console |
| `backend` | `null` keeps the preset's compiler; `"nuitka"` or `"pyinstaller"` overrides it |
| `mode` | `null` keeps the preset; `"standalone"` or `"onefile"` overrides it |
| `variant` | `null` keeps the preset; `"terminal"` or `"no_terminal"` overrides it |
| `jobs` | `null` lets Nuitka choose parallelism; a positive integer caps build jobs (ignored by PyInstaller) |
| `unbuffered` | `null` keeps the preset; `true` writes Python stdout/stderr immediately (Nuitka only) |
| `plugins` | Nuitka plugins, e.g. `["pyside6"]` if the app uses PySide6; otherwise empty (PyInstaller finds its hooks itself) |
| `include_packages` | Packages whose modules are loaded by names put together at runtime, e.g. `["my_plugins"]`. Normal imports are found automatically, and so are your own modules whose full name is in the code, e.g. `import_module("src.fitting")`: *compile-app* lists them as "Loaded by name". |
| `include_package_data` | Package resource data not otherwise discovered, e.g. `["my_package"]` |
| `include_data_files` | File mappings, e.g. `["assets/defaults.json=assets/defaults.json"]` |
| `include_data_dirs` | Whole data directories, e.g. `["assets=assets"]` |
| `jump_list` | `true` (default) gives the program a right-click menu in the taskbar, see [below](#taskbar-menu); `false` leaves it out |
| `logs` | `true` (default) lets the program write logs and crash reports, see [below](#logs-and-crash-reports); `false` leaves them out |
| `also_folder` | Only for the GitHub build (`--release`): `true` builds a single `.exe` also as a folder, published as a `.zip`. It starts faster, because nothing is unpacked, and virus scanners complain less. |
| `start_test` | Only for the GitHub build (`--release`): `true` (default) starts the finished program once for up to 30 seconds. The build fails when it crashes or ends with an error. Use `false` if your app cannot start there, e.g. without its hardware. |
| `extra_args` | Additional arguments for the preset's compiler; leave empty until a specific need appears |

Resource source paths start at `code`; destinations are inside the distribution. With
PyInstaller, `include_packages` becomes `--collect-submodules`, `include_package_data`
`--collect-data`, and the data mappings `--add-data`; a data file keeps its name there, so both
sides of an `include_data_files` mapping must end in the same file name. Do not include
unused packages/plugins. Python files and DLLs are code, not data files. In onefile builds,
`__file__` points inside the extracted payload; `sys.argv[0]` identifies the executable.
Mutable user settings should usually remain outside the bundled payload.

A PySide6 GUI with an assets folder would change only these fields in the shipped settings:

```json
{
  "preset": "gui",
  "plugins": ["pyside6"],
  "include_data_dirs": ["assets=assets"]
}
```

Keep the other fields unchanged. Do not use the PySide6 plugin unless the app uses that toolkit.
The `.exe` is named after `program_name`. The icon comes from `pyapp/icons/icon.ico`, also for the
app's windows unless it sets one itself; entry script/Python version use normal developer
settings. Advanced metadata/compiler options can go in `extra_args`. Mode, console,
output/report paths and automatic execution flags are reserved by the tool.

## Commands and precedence

From the menu, *compile-app* asks which preset to build. From a terminal in `code/pyapp`:

```bat
"Open Developer Tools Menu.cmd" compilation-help
"Open Developer Tools Menu.cmd" compilation-presets
"Open Developer Tools Menu.cmd" validate-syntax
"Open Developer Tools Menu.cmd" compile-app --dry-run
"Open Developer Tools Menu.cmd" compile-app --preset development
"Open Developer Tools Menu.cmd" compile-app --preset gui --keep
"Open Developer Tools Menu.cmd" compile-app --release
"Open Developer Tools Menu.cmd" compile-app no_terminal --preset onefile
"Open Developer Tools Menu.cmd" clean-compilation
```

CLI mode/variant choices override settings, which override preset defaults. Extra arguments are
additive: preset, structured options, then the settings' extra arguments.
`--release` does what the GitHub build does, see `also_folder` and `start_test` above.
`--dry-run` prints the effective command without preparing/installing an environment or compiling.

## What happens

1. Read the selected preset/settings. Invalid settings stop before environment preparation.
2. Use the project's managed Python and `main_script_path` from `developer_settings.py`.
3. Check app source syntax without executing it. The separate *validate-syntax* tool stops here.
4. Make the preset's compiler available temporarily, then run it. Nuitka analyzes imports,
   generates native code and invokes a C compiler; PyInstaller analyzes imports and bundles them.
   Plugins and explicit inclusions help find dynamically loaded packages and resource files.
5. Write artifacts (with Nuitka also an XML report) to `code/pyapp/compilation/output/windows/<preset>/` (a changed mode
   or console is added to the folder name, e.g. `gui-onefile-terminal`).
   Remove temporary compiler packages on completion or failure. The app is **not launched**
   automatically; test it on a clean target machine.

This builds the **app entry script**, not the complete PyApp launcher. From the launcher, a Windows build gets
[logs and crash reports](#logs-and-crash-reports), the [splash screen](#splash-screen), the
[license texts](#license-texts), [version details and the update check](#version-details-and-update-check) and the
[taskbar menu](#taskbar-menu). Tray controls, the browser terminal, Stop shortcuts and developer settings are not part of it. Compilation does not protect embedded secrets.
`main_args` and `main_environment` are launch settings, not compiler options:
provide the required runtime arguments/environment when starting the executable.

## Taskbar menu

With `"jump_list": true` the program writes its own right-click menu (jump list) a few seconds after
each start. It takes the entries of `taskbar_jump_list` in `developer_settings.py` that work without
the launcher, with your `jump_list_labels` and jump list pictures (`icons/README.md`):

| Entry | In the compiled program |
| --- | --- |
| `logs`, `crash_logs` | Opens the folder of the program's [logs or crash logs](#logs-and-crash-reports), when it writes them |
| `project_folder` | Opens the folder of the `.exe` |
| `report_problem`, `request_feature` | Opens the issue form of `github_repository` in the browser |
| `check_for_updates` | Opens the newest release of `github_repository` in the browser |
| `help` | Opens `help_url_or_path` in the browser, when it is a web address (a file is not part of the build) |
| *GitHub page* | Opens `github_repository`; always above the last entry |
| *Version 1.2.0 and licenses* | Always the last entry; shows `app_version` and opens the [license texts](#license-texts) |

The GitHub entries need `github_repository` to be set: a repository only found through the git remote
could be private, so it is not built into a program you share. *compile-app* prints the entries.

Not in Nuitka's single `.exe` (it runs from a temporary folder, where Windows cannot keep a menu) and
not in Linux builds. In PyInstaller's single `.exe` the entries show the program's icon. Windows
Terminal shows its own menu; the classic console and GUI windows show the program's.

## Building on GitHub, with proof of origin

With `"compile-all"` in `github_actions` (`developer_settings.py`), Setup adds a workflow that builds
the app on GitHub's Windows runner with the preset in `settings.json`, on every pushed tag such as
`v1.2.0` and whenever you start it by hand (Actions tab → *Compile app* → *Run workflow*):

Use `"compile-main"` to build tags whose commits are in `main`'s history and allow manual branch
runs only on `main`. The original `"compile"` setting is an alias for `"compile-all"`.

1. Add your chosen compile option to `github_actions`, run Setup, commit `.github/workflows/pyapp-app-compile.yml`
   and push.
2. Tag a release and push the tag: `git tag v1.2.0` and `git push origin v1.2.0`.
3. The workflow builds, starts the finished program once (`start_test`), packs a folder build into
   `<repository>-v1.2.0-windows.zip` (a single-file build stays an `.exe`; `also_folder` publishes both), signs a build provenance attestation for it, keeps it as a workflow
   artifact and adds it to the release of that tag (created when missing).

Anyone can then check that a downloaded file was built from your repository by that workflow, and
from which commit:

```bat
gh attestation verify my-app-v1.2.0-windows.zip --repo you/my-app
```

The attestation proves where the file came from, not that its code is harmless, and it covers the
file as uploaded (an `.exe` signed afterwards changes and no longer matches). Attestations need a
public repository, or GitHub Enterprise Cloud for a private one. Nuitka builds take minutes on the
runner; in CI it may download its helpers without asking. Build with the preset locally first.

## Repeated builds

A rebuild is faster than the first build: Nuitka keeps compiled C objects in its cache
(`%LOCALAPPDATA%\Nuitka`), PyInstaller keeps its analysis of DLLs in its own cache, and uv keeps
the compiler packages in its download cache. Only the preset's output folder is emptied. To make
a rebuild faster still, use `standalone` or `pyinstaller` while trying things out (onefile packs
everything again each time, and `release` uses LTO), and leave `jobs` at `null` (all CPU cores).
If PyInstaller ever packs an outdated file, add `"--clean"` to `extra_args` once.

## Logs and crash reports

A compiled program runs without the launcher, so with `"logs": true` it writes its own files into
`Documents\<program_name>` (into `%LOCALAPPDATA%\<program_name>` when Windows blocks Documents):

| File | Content |
| --- | --- |
| `logs\log_<date>_<time>.txt` | Everything the program printed, and errors. Only for builds without a console; not kept when the program printed nothing. |
| `crash logs\crash_log_<date>_<time>.txt` | The log with the traceback, after an error that ended the program |
| `licenses.txt` | The [license texts](#license-texts) |

- **An error that ends the main script:** a message shows the error with a button that opens the crash log. With
  `github_repository` set, *Report the problem* opens a new issue with the traceback filled in (without home
  folders, names, e-mail addresses and secrets); nothing is sent before the person submits it there. With a
  console, the traceback and the path of the crash log are printed instead.
- **Errors in button clicks, threads etc.**, after which the program continues, are only in the log.
- **Hard crashes** (an access violation in a C extension) end the program at once, so the next start saves
  the crash log and shows the message.
- The newest 50 logs and 50 crash logs are kept.

If your app sets its own `sys.excepthook`, that one is used: call the previous hook in it to keep the crash
log. In console builds, `development` adds unbuffered output, so prints show at once.

## Version details and update check

Explorer shows the app's name, `app_version` and the first copyright line of your license file under
*Properties → Details* of the `.exe`. With Nuitka this needs `app_version`.

With `check_for_app_updates`, `app_version` and `github_repository` set, a program without a console asks GitHub
at most once a day for the newest release. It tells about each newer version once and offers to open the
release page; it never updates itself. Offline it shows nothing.

## Splash screen

A single `.exe` without a console unpacks itself at each start, which can take several seconds. Until
its first window opens (at most 30 seconds) it shows the splash screen of a normal start, as a
picture made during the build: icon, name, the first of your `splash_screen_messages` and
`app_version`. Turn it off with `show_splash_screen_for_no_terminal_start = False`.

With PyInstaller the loading bar moves, but there is no glow around the card; with Nuitka it is the other
way round. For a picture of your own, add `"--splash=assets/splash.png"` (PyInstaller, the path starts at
`code`) or `"--onefile-windows-splash-screen-image=assets/splash.png"` (Nuitka) to `extra_args`. It is
closed in the same way.

## License texts

A build contains other people's software, and most licenses ask you to pass their text on. *compile-app*
collects the texts of Python and of every package in the app's environment. The program saves them as
`licenses.txt` beside its logs, with the program's version and compiler at the top, and the last entry of
the taskbar menu opens them. Check the result: a
package without a text is listed with the name of its license only, and some licenses ask for more. For
example, the LGPL of PySide6 asks you to say that you use it and to let people replace it.

## Where your app saves its files

A single `.exe` runs from a temporary folder that is deleted when it ends, so files saved beside
`__file__` are lost. Use a folder of the Windows user, which also stays the same when the `.exe` is
moved or replaced:

```python
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False) or "__compiled__" in globals():  # PyInstaller or Nuitka
    SETTINGS = Path(os.environ["LOCALAPPDATA"]) / "My App"
else:
    SETTINGS = Path(__file__).parent / "local_data"
SETTINGS.mkdir(parents=True, exist_ok=True)
```

Files people want to find, such as measurements, fit better into Documents. Ask your GUI toolkit for that
folder (for example Qt's `QStandardPaths`), because `Path.home() / "Documents"` is wrong when OneDrive moved it.

## Installing packages while the program runs

For large or rarely needed packages, for example the one for a certain camera, the program can install them
itself. The PC needs internet access, but no Python:

```python
import pyapp_api

if pyapp_api.can_add_packages():
    ok = pyapp_api.add_packages("pypylon")  # takes a while: call it from a background thread
```

They can be imported right away and after every later start. They are in `%LOCALAPPDATA%\<program_name>\packages`,
together with Python's standard library (about 50 MB), because the program contains only the parts it uses itself.
Versions fit the packages the program was built with. A build with other versions ignores the folder; the next
`add_packages` installs everything again. Only packages with ready-made wheels work.

For a "Delete installed packages" button, `added_packages_size()` gives the bytes and `delete_added_packages()`
deletes them all. It returns `"next_start"` when some are in use: the next start deletes those.

## Uninstalling

For an "Uninstall…" button:

```python
if pyapp_api.can_uninstall():  # only in a compiled program
    if pyapp_api.uninstall(also=[SETTINGS / "settings.json"]):  # asks first
        window.close()  # it agreed: end the app now
```

It lists everything that will be deleted and asks; *No* is the default. Then the app ends, its `.exe` starts once
more, waits until every copy is closed, and moves the files to the Recycle Bin: the `.exe`, installed packages,
logs and licenses, and what you name in `also`. Name your app's settings there, but not people's own files. Other files in
`Documents\<program_name>`, such as measurements, stay, and the question says so. The folder of a folder build
also stays, because it could hold other files; the user gets it shown. A single `.exe` leaves a copy in the PC's
temporary folder, because Windows cannot delete a running program; people can delete it with Windows' disk cleanup.

Without the button, people delete these themselves; tell them in your README:

1. the `.exe`, or the folder of a folder build
2. `%LOCALAPPDATA%\<program_name>`: installed packages, and settings if your app saves them there
3. `Documents\<program_name>`: logs and crash logs, and whatever your app saves there

## Buttons for version, source code and help

```python
version = pyapp_api.runtime_info().app_version  # "1.2.0"; .build: "PyInstaller, single file, no console"
pyapp_api.open_github_page()  # for an "Open source" button: source code, README and license
pyapp_api.open_help()  # help_url_or_path, when it is a web address
```

They also work without compiling. People see the version without a button, too: in the last entry of the taskbar menu and in the
properties of the `.exe` (*Details*).

## Prerequisites and validation limits

The build automatically installs its compiler (Nuitka, ordered-set and zstandard, or PyInstaller)
into a disposable package directory in the PC's temp folder (`%TEMP%`; the compilation output
folder if that fails). It uses the managed app Python, with
installed app package versions constraining dependency resolution. The app's `.venv`, package
declarations and lock file are not modified. Existing build packages are reused when all of them
are already installed; those packages are never removed by the build tool.

Temporary packages are removed after success, installation/build failure or a handled Ctrl+C.
uv's download cache and shared compiler caches remain available for later builds. A forced
process kill can leave temporary files; *clean-compilation* deletes `code/pyapp/compilation/output`.
`--dry-run` and syntax validation do not install compiler packages. The first actual build
needs access to the package index unless downloads are already cached.

Nuitka still needs a supported C compiler; follow Nuitka's platform instructions (PyInstaller
needs none). This temporary
package lifecycle does not install or uninstall the system C compiler.

*compile-app* builds for Windows; *compile-linux* builds for Linux inside WSL, see the
[Linux compilation guide](LINUX.md) for setup, settings and commands.
Build on the target architecture. macOS builds are not provided.
A dry run or syntax check does not verify an executable, missing imports, runtime behavior or
packaged resources. Always test the distribution.

References: [Nuitka manual](https://nuitka.net/user-documentation/user-manual.html),
[standalone before onefile](https://nuitka.net/user-documentation/use-cases.html),
[resource paths/no-console diagnostics](https://nuitka.net/user-documentation/common-issue-solutions.html),
[compiler caching](https://nuitka.net/user-documentation/tips.html).
