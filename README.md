<table>
  <tr>
    <td><img src="https://raw.githubusercontent.com/wispsy/carets/main/docs/assets/carets-avatar.png" width="75" alt="" /></td>
    <td>
      <h1>carets</h1>
      <a href="https://github.com/wispsy/carets/commits/main/"><img src="https://img.shields.io/github/checks-status/wispsy/carets/main?label=CI%20%F0%9F%8D%91" alt="CI 🍑" /></a>
      <a href="https://pypi.org/project/carets/"><img src="https://img.shields.io/pypi/v/carets?label=pypi" alt="pypi" /></a>
      <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.10%2B-blue" alt="python 3.10+" /></a>
    </td>
  </tr>
</table>

Read the [API reference](https://github.com/wispsy/carets/blob/main/docs/api.md), [application tutorials](https://github.com/wispsy/carets/blob/main/docs/tutorials.md),
[testing guide](https://github.com/wispsy/carets/blob/main/docs/testing.md) and [compatibility matrix](https://github.com/wispsy/carets/blob/main/docs/compatibility.md)
for application composition. See [components](https://github.com/wispsy/carets/blob/main/docs/components.md),
[themes and shells](https://github.com/wispsy/carets/blob/main/docs/design-system.md), [layout](https://github.com/wispsy/carets/blob/main/docs/layout.md),
[optional tables](https://github.com/wispsy/carets/blob/main/docs/tables.md) and [release notes](https://github.com/wispsy/carets/blob/main/docs/releases.md).

Carets 0.3 is a dependency-free Python 3.10+ asyncio terminal UI toolkit.
The core widget library is complete; APIs may still evolve before 1.0.

Carets provides incremental ANSI input parsing, immutable components,
ANSI-aware styling, named zones, forms, and a cell-diffing renderer with DEC
synchronized output.

## Quickstart

In a compatible [Evok](https://github.com/wispsy/evok) project, run
`ev add carets` followed by `ev install`.

```sh
python -m pip install carets==0.3.0
```

An input component can handle a key before a program owns the terminal.

```python
from carets import KeyMsg
from carets.components import TextInput

field = TextInput(placeholder="Name")
assert field.update(KeyMsg(key="a", text="a")).value == "a"
```

One Program owns input, commands, frames and terminal cleanup. Application
models can be mutable or return new immutable models from `update`. Theme and
AppShell compose shared regions; component protocols and adapters keep widgets
independent of terminal ownership. The core widget library includes labels,
buttons, checkboxes, progress bars, rich text, radio groups, select menus,
command palettes, trees, tabs, dialogs, notifications, text inputs, text areas,
file pickers and interactive split panes. The optional read-only snapshot table
adapter uses the released `carets[tables]` extra on Python 3.14+.

```python
import asyncio
from carets import KeyMsg, Program
from carets.components import TextInput


async def main():
    model = TextInput(placeholder="Type here")
    await Program(model).run()


asyncio.run(main())
```

The package lives under `src/carets`; runnable Python files belong under
`examples/` (including `examples/widgets.py` for the full widget showcase).
See [the architecture guide](https://github.com/wispsy/carets/blob/main/docs/architecture.md) for the
module boundaries and naming rationale.

The longer-term roadmap is documented in
[IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

## Development

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
python -m compileall -q src tests examples
```

Managed async message producers use `Command.stream(factory)`. See the
[streaming guide](https://github.com/wispsy/carets/blob/main/docs/streaming.md) and `examples/streaming.py` for bounded live
updates, cooperative cancellation and cleanup.
