# PyApp-Template launcher changelog

What changed for people who update their apps. [Versions](README.md#versions) explains the numbers.

## unreleased

Only `DONT_CHANGE` needs replacing. To get the new icons, run `code/pyapp/icons/regenerate icons.cmd`
and then Setup.

- All shortcut icons now share one style: the generator puts every symbol on the same dark tile, the Help
  symbol and your own `*_symbol.png` files included. It also centers and scales them. A symbol of yours
  that already has a background now gets the tile behind it; use one with a transparent background.
- New optional file `code/pyapp/icons/symbol_tile.png`: replace it to change the tile of all icons.
- New setting `icon_symbol_tile` (default `True`): `False` shows the symbols without a tile.
- New setting `icon_symbol_tile_fill` (default `0.9`): how much of the tile the symbol fills.
- VS Code no longer reports problems in the launcher's copies of your app files (only new apps get this;
  for an existing one copy `files.associations` from the template's `.vscode/settings.json`).

## 1.0.0 - 2026-12-18

First public release.
