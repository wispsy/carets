# Public API reference

## Top-level `carets` exports

| API | Contract |
| --- | --- |
| `Program.run/dispatch/post/stop` | Serial model messages; explicit application lifetime |
| `Program.schedule/cancel/add_cleanup/idle` | Owned command IDs, cleanup and current-delivery draining |
| `Command/CommandErrorMsg` | Sync/async producers, delays/ticks and explicit background failures |
| `TerminalSession/Options/Capabilities` | Scoped modes/signals, resize and conservative fallbacks |
| `KeyMsg/MouseMsg/FocusMsg/ProtocolMsg/WindowSizeMsg/BatchMsg` | Typed application input and flattened batches |
| `AnsiInputParser.feed/finish` | Incremental UTF-8, CSI/SS3/Kitty, mouse, focus and paste decoding |
| `CellDiffRenderer/ScreenBuffer/Cursor` | Screen cells, explicit cursor state and diff rendering |
| `Style/Border/visual_width/truncate_ansi` | Styled display text and grapheme width helpers |
| `Layout/LayoutResult/Constraints/Insets/Length/Rect/Size` | Immutable constraint layout geometry and hit testing |
| `Leaf/Row/Column/Stack/Overlay/Split/fixed/weighted/percent/content` | Layout tree constructors and sizing helpers |
| `Theme/AppShell/ShellCommand/ShellFrame` | Style tokens and bounded application shell regions |
| `ZoneManager/ZoneInfo` | Caller-owned component rectangles and hit testing |
| `FocusManager/FocusComponent/FocusEvent` | Scoped navigation and capture/target/bubble routing |
| `Form/Group/TypedField/FormResult` | Typed data, validation timing and explicit outcome states |
| `InputField/SelectField/ConfirmField` | Existing declarative field schemas |
| `ApplicationContext/load_config` | Explicit services/config and external diagnostics |

## `carets.components` exports

| API | Role |
| --- | --- |
| `Component/ComponentState/ComponentAdapter` | Structural protocol, state flags and adapter for legacy models |
| `Label/Button/Checkbox/Progress` | Basic display and action controls |
| `TextInput/TextArea` | Single-line and multi-line grapheme-safe editors |
| `ListModel/Viewport/Spinner` | Existing list, scrolling viewport and tick-driven spinner models |
| `RichText/TextSpan` | Theme-styled rich text with grapheme wrapping and scrolling |
| `RadioGroup/SelectMenu` | Single-choice radio list and dropdown menu controls |
| `CommandPalette/CommandItem` | Filterable command picker with disabled items and activation receipts |
| `Tree/TreeNode` | Expandable hierarchy with unique IDs and bounded scrolling |
| `Tabs/TabItem` | Horizontal tabs skipping disabled entries with narrow-width windowing |
| `Dialog/Notification` | Reusable confirmation dialog and dismissible severity banner |
| `FilePicker/FileEntry/list_directory` | Pure picker over caller-supplied entries plus bounded directory helper |
| `SplitPane` | Interactive horizontal/vertical split pane over layout primitives |
| `TableModel/TableSelection` | Optional read-only Headless Spreadsheets snapshot table (`carets[tables]`) |

## `carets.testing` exports

`FakeTerminal`, `ManualClock`, `SnapshotRenderer`, `TestProgram` and
`assert_layout` provide deterministic headless application tests.

See the linked lifecycle, terminal, focus, layout, design-system, components,
tables, forms/services, testing and tutorial guides for examples and behavioral
limits. The toolkit does not parse or execute workflow documents; application
libraries supply that behavior.

## Managed streams

`Command.stream(factory)` consumes asynchronous `Msg` producers with cancellation
and iterator closure. `Program(..., stream_buffer=64)` bounds stream deliveries;
ordinary `post()` remains compatible. See [streaming](streaming.md) for lifecycle,
error and buffering semantics.