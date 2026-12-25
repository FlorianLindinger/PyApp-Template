# Toolkit for PySide6 apps

Optional building blocks for a GUI: a window with a settings sidebar, widgets that remember their values,
dockable tabs, background threads and messages. Copied from
[Camaconda](https://github.com/FlorianLindinger/Camaconda), which uses them.

- An app that does not import the toolkit is not affected by it and needs no extra packages.
- It needs `PySide6` and `numpy` and runs on Python 3.8 and newer, as far as PySide6 supports your Python. On
  Python 3.8 you get PySide6 6.6, the last one for it. The launcher itself never loads the toolkit.
- `update-launcher` replaces this folder: never edit it in an app. See [Change a widget](#change-a-widget).
- It is new: names can still change in a minor version. The launcher's `CHANGELOG.md` says so.

## Start an app with it

1. Add `PySide6` and `numpy` to `packages` in `code/pyapp/developer_settings.py`.
2. Start with this `code/main.py`:

```python
import math
import sys
import time

import pyapp_api
from pyapp.DONT_CHANGE.toolkit.log import hide_harmless_qt_messages, setup_logging
from pyapp.DONT_CHANGE.toolkit.number_fields import FloatSelector
from pyapp.DONT_CHANGE.toolkit.sidebar import CollapsibleSection
from pyapp.DONT_CHANGE.toolkit.state_store import GuiStateStore
from pyapp.DONT_CHANGE.toolkit.threads import LoopThread
from pyapp.DONT_CHANGE.toolkit.utils import LockedValue
from pyapp.DONT_CHANGE.toolkit.windows import SidebarWindow
from PySide6.QtWidgets import QApplication, QLabel


class StateStore(GuiStateStore):
    APP_NAME = "My App"
    PROFILE_FORMAT = "my-app-settings"


class MainWindow(SidebarWindow):
    state_store_type = StateStore

    def __init__(self) -> None:
        super().__init__(title="My App", open_profile=pyapp_api.open_user_state)
        self.interval_s = LockedValue(0.2)
        self.interval = FloatSelector(
            self.interval_s.set, 0.2, 0.05, 2, label="Interval [s]"
        )
        self.interval.setObjectName("interval")  # only named widgets are saved
        self.sidebar.add(CollapsibleSection("Reading", self.interval))
        self.reading = QLabel("–")
        self.main_widget = self.reading
        self.threads.append(LoopThread(self.read, self.show_reading))

    def read(self) -> float:
        """Runs in its own thread: never touch a widget here."""
        time.sleep(self.interval_s.get())
        return math.sin(time.monotonic())

    def show_reading(self, reading: object) -> None:
        """Runs in the GUI thread."""
        self.reading.setText(f"{reading:+.2f}")


def main() -> int:
    setup_logging()
    hide_harmless_qt_messages()
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
```

Renaming a widget's object name forgets its saved value.

## Change a widget

Subclass it in your app and use your class instead. The toolkit still gets updates:

```py
from pyapp.DONT_CHANGE.toolkit.windows import SidebarWindow
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMessageBox


class MyWindow(SidebarWindow):
    """Asks before it closes."""

    def closeEvent(self, event: QCloseEvent) -> None:
        answer = QMessageBox.question(self, "Close", "Close the app?")
        if answer == QMessageBox.StandardButton.Yes:
            super().closeEvent(event)  # saves the widgets and stops the threads
        else:
            event.ignore()
```

Names that start with `_` can change in any update, so avoid them in your class.

If that is not enough, copy this folder to `code/toolkit` and import `toolkit.windows` and so on. You can edit the
copy freely, but it no longer gets updates. Fix bugs in PyApp-Template instead, so that every app gets the fix.

## What is in it

| Module | For |
| --- | --- |
| `windows.py`, `sidebar.py` | `SidebarWindow`, the usual start of an app, and its collapsible sections |
| `image_window.py` | `ImageWindow`: the same with a live image |
| `docks.py`, `layouts.py`, `splitters.py` | Tabs that can be moved, hidden and shown again, and rows that wrap |
| `buttons.py`, `choices.py`, `number_fields.py`, `toolbar.py`, `base.py` | Controls and rows of controls |
| `level_bar.py`, `live_label.py`, `item_order.py`, `report_dialog.py` | Other widgets and dialogs |
| `state_store.py`, `saved_profile.py` | Saves the named widgets and restores them at the next start |
| `threads.py`, `utils.py` | `LoopThread`, values shared between threads, worker processes |
| `log.py`, `terminal.py` | Log messages for the user, in the console and below the sidebar |

## Working on it (PyApp-Template only)

Import only the standard library, PySide6, NumPy and, relatively, files in this folder.
`pyapp_tools/checks/single/test_toolkit.bat` runs its tests on Python 3.8 and 3.13 and Pyrefly, with
temporary packages. `verify_launcher.bat` runs Ruff.
