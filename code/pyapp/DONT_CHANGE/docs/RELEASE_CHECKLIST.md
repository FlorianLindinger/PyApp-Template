# Launcher release checklist

Keep release guidance in `docs`, linked from the launcher README: it describes the release process;
`pyapp_tools` contains the commands that perform it. Copy this checklist into the release notes
or an issue for each candidate. Record **passed**, **failed**, or **not run** with evidence;
an automated pass does not replace the desktop checks below.

Candidate commit: __________  Version: __________  Date/tester: __________
Windows version: __________  Python versions: __________  WT/browser versions: __________
Evidence (command output, logs, screenshots): __________

Run commands from the repository root in PowerShell. Use the project's configured environment:

```powershell
$releasePython = '.\code\pyapp\generated\.venv\Scripts\python.exe'
$releaseTools = '.\code\pyapp\DONT_CHANGE\pyapp_tools\src'
```

## 1. Prepare the candidate

- [ ] Review the diff, intentional default changes in both developer-settings files, and
  `CHANGELOG.md`. Check compatibility registrations and the protected baseline.
- [ ] Commit the intended files. Record `git rev-parse HEAD` and `git status --short`.
  Run the release checks from a clean checkout of that commit, so local preferences cannot
  affect the evidence. Keep experimental settings changes in a disposable copy.
- [ ] Set `$env:PYAPP_STARTUP_BASELINE` to the last release's `windows\online\startup.json`
  on the same VM if available. For the first release save the measured baseline.
- [ ] Run `& $releasePython "$releaseTools\check_all.py"` and save the complete HTML report
  directory. Require no failed or omitted stages.
  This includes Ruff lint/format, strict Pyrefly, repository/leak/changelog checks, regressions,
  the slow tests, `test_all_pythons`, `test_fresh_clone`, `test_new_app`, `test_update`, the [Windows 11 VM](../pyapp_tools/README.md#clean-windows-11)
  and all compilation presets. Prepare the VM snapshot before the first full check.

## 2. Validate installation and supported Pythons

- [ ] From the `check_all` output, record the Python versions `test_all_pythons` used and any
  platform skips. `test_fresh_clone` must pass the fresh Setup, hidden launch/output log, Python
  error, hard crash, offline restart, moved-folder restart and refreshed shortcuts; it tests
  committed files in a temporary clone.
- [ ] Check the online and offline guest logs for successful dependency recovery, portable
  Setup with all adapters disabled, concurrent starts, Stop and child process cleanup.
  Review the screenshots for window layout, grouping, the jump list, notifications and Windows'
  security warning for the downloaded Setup.

## 3. Check the desktop

Use a small probe that prints, waits, and can finish successfully, raise an exception or receive
Ctrl+C. Follow [window lifecycle rules](WINDOW_LIFECYCLE.md); record unsupported options separately.

| Host | Required manual check | Result/evidence |
| --- | --- | --- |
| Classic console | Normal and maximized minimize-to-tray cycles; restore removes icon and preserves placement; start minimized; allowed/hidden caption buttons and close policy | |
| Dedicated Windows Terminal | Same tray/placement checks; no other WT window/tab affected; configured alpha and always-on-top | |
| Both native hosts | Finish while hidden: success/failure with foreground off/on, Ctrl+C, automatic close, missing-module recovery; animation clears, green/red highlight and flash match settings | |
| Both native hosts | Restart Explorer while hidden in a disposable desktop/session (the Windows VM test does this for the app GUI); window becomes accessible and no stale tray icon remains | |
| Browser terminal | Input, Ctrl+C, resize, logs, completion title/icon, close/prompt/hide policies and browser notification permission | |
| No terminal / app GUI | Logs, failure report, Stop and configured completion notifications; native terminal controls do not alter the app GUI | |

- [ ] Check notification text, tray recovery instructions and repeated minimize notices with
  Windows notifications enabled. With Do not disturb/notifications disabled, verify recovery
  still works and diagnostics explain blocked completion notifications.
- [ ] Check multi-monitor placement/DPI and keyboard restore/focus. A simulated `TaskbarCreated`
  regression is useful evidence, but does not replace the real Explorer restart above.

## 4. Build and verify the release artifact

- [ ] Run `& $releasePython "$releaseTools\release.py" patch` (or the intended `minor`, `major`,
  or explicit version). Use the full checks; `--quick` is for iteration. The tool changes the
  version, changelog and protected baseline, creates a ZIP, and does not commit or publish.
- [ ] Review and commit those release changes. Record the final commit, rerun sections 1 and 2
  on it, and repeat desktop checks if anything besides release metadata changed.
- [ ] Save the clean Windows evidence directory printed by the versioned release run.
  Compare its SHA-256 with `Get-FileHash` on the ZIP you plan to publish.
- [ ] From a clean checkout of that final commit, compare the ZIP with all tracked launcher files.
  Run `& $releasePython "$releaseTools\release.py" --verify-zip $zip` with `$zip` set to the
  full path of the candidate. Install it into a disposable
  existing project, run Setup and verify its code, settings, environment and shortcuts survive.
- [ ] Test the published ZIP on a fresh Windows 11 VM with **Smart App Control on** (Windows
  Security, App & browser control; it can only be turned on in a new installation). The Windows
  VM test covers the same steps in Edge without it, from a local server. Download the ZIP from
  GitHub with a browser, extract it with Explorer and record what Windows shows for
  `Setup - run first and after moving folder.cmd` (SmartScreen, a security warning, or blocked).
  After Setup, `code/pyapp/Open Developer Tools Menu.cmd`, `code/pyapp/icons/regenerate icons.cmd`
  and `code/pyapp/fallback_start/Start without launcher.cmd` must open without a warning (Setup
  removed the download mark), and every shortcut must start.
- [ ] Write the release text with [RELEASE_NOTES.md](RELEASE_NOTES.md): the update steps belong into every
  release. Attach the launcher ZIP and the full template ZIP.
- [ ] Record remaining limitations and every **not run** item before publishing the exact
  tested commit and artifact. Any subsequent code change creates a new candidate.
