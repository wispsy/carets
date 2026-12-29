# Authoring and composing components

`carets.components.Component` is a structural protocol: immutable `state`,
`update(message)`, intrinsic `measure() -> Size`, `view() -> str`, and a textual
`accessibility()` description. A component never creates a `Program`, terminal,
renderer, event loop or background task. The application owns those resources.
Return a new value from `update` and let the application interpret activation
counters, selected values, `last_command_id`, `result` or `opened_directory` as
domain actions. Measurement includes terminal cell widths; layout and the shell
own available space and clipping.

`ComponentState` carries stable identity, accessible label, focus, disabled and
read-only flags. Register the same identity with `FocusManager`; bind its focus
into state before rendering. Disabled controls cannot act. Read-only controls
remain focusable; navigation is allowed while edits and mutating actions are
blocked. State markers, prefixes and percentages remain visible without color.
These are terminal text conventions, not a claim of a platform screen-reader
accessibility API.

## Standard widget inventory

All controls satisfy `Component` (legacy models via `ComponentAdapter`):

| Control | Interaction summary |
| --- | --- |
| `Label`, `Button`, `Checkbox`, `Progress` | Display text, Enter/Space activation counter, toggle and bounded percentage bar. |
| `TextInput`, `TextArea` | Grapheme-safe single-line and multi-line editing, scrolling and read-only cursor navigation. |
| `ListModel`, `Viewport`, `Spinner` | Existing update/view models adapted with `ComponentAdapter`. |
| `RichText` (`TextSpan`) | Role-styled spans, grapheme-safe wrapping, scrolling (`up`/`down`/`pageup`/`pagedown`/`home`/`end`). |
| `RadioGroup` | `up`/`down`/`home`/`end` move cursor; Enter/Space commits selection. |
| `SelectMenu` | Enter/Space opens/commits; arrows/page keys highlight; Escape cancels. |
| `CommandPalette` (`CommandItem`) | Grapheme-safe query filtering, ranked matches, arrow/page navigation, Enter executes enabled command, Escape closes. |
| `Tree` (`TreeNode`) | Arrows expand/collapse/move; Enter activates enabled node; Space toggles branch. Unique node IDs, depth/count bounded. |
| `Tabs` (`TabItem`) | `left`/`right`/`home`/`end` skip disabled tabs; narrow widths keep the active tab visible. |
| `Dialog` | Action selection with `left`/`right`/`home`/`end`; Enter/Space sets `result`; Escape sets `result="dismiss"`. |
| `Notification` | Color-independent severity prefix (`[INFO]`/`[OK]`/`[WARN]`/`[ERROR]`), `theme_role`, optional dismiss on Enter/Space/Escape. |
| `FilePicker` (`FileEntry`) | Pure navigation over caller-supplied entries; `.` toggles hidden files; `with_entries` loads results of `list_directory`. |
| `SplitPane` | Horizontal or vertical layout over two `Component` panes; `tab`/`shift-tab` cycle panes and divider; arrows/mouse drag resize divider. |
| `TableModel` (`TableSelection`) | Optional read-only Headless Spreadsheets snapshot viewport via `carets[tables]` on Python 3.14+. |

`TextInput` and `TextArea` retain character-offset cursors normalized to
Unicode grapheme boundaries. `FilePicker` performs no filesystem I/O inside
`update` or `view`; call `list_directory(path, include_hidden=..., limit=...)`
explicitly from the application or a `Command`. Animation still needs an
application-owned tick. Key release never activates controls.

See `examples/widgets.py` for composition of the widget library in one
`AppShell` and `Program`, and `tests/test_widget_contracts.py` for the shared
contract conformance checks.