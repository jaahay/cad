# CAD

Design printable objects from parametric CadQuery models. Preview a design, generate STEP and STL files, or compare physical prototypes.

## Getting started

Install [uv](https://docs.astral.sh/uv/) and open a terminal at the repository root. The workspace uses Python 3.12 or 3.13. Run each command separately in PowerShell, macOS or Linux.

```sh
uv sync
uv run cad
```

Choose a project and then an activity. You can make print files without opening a viewer. For 3D viewing, follow [the VS Code setup](#live-cad-preview-in-vs-code) first.

## Projects

- [Tactile Dice](projects/tactile-dice/) — configure a six-sided die, compare designs, prepare print files and summarize roll tests.
- [Weekly Pill Organizer](projects/weekly-pill-organizer/) — preview or export the four parts of the Rotary Vault prototype.

## Interactive designer

Run `uv run cad` or choose **CAD: Open Designer** from **Tasks: Run Task** in VS Code. Enter the number beside a choice. At the activity menu, **B** returns to project selection and **Q** quits. A project with a single blueprint skips the blueprint prompt.

For a first die, select **Tactile Dice → Design in 3D**. Change a trait and inspect the result. **Set reference** keeps one die visible while you edit the current one. **Export print files** exports only the current die. To work without a viewer, choose **Make print files** directly from the project menu.

## Previewing and printing

| Operation | Result |
| --- | --- |
| Design in 3D | Colored dice, comparison and saved design history. Printing requires an explicit export. |
| Preview in 3D or `cad preview` | Canonical geometry in the viewer with no manufacturing supports or file export. |
| `cad export PROJECT` | STEP and STL parts plus `design.json` under `build/<project>/<blueprint>/`. Parameterized designs have a design ID subdirectory. Dice also include `quality.json`. |
| Dice **Make print files** or `--handoff` | Canonical parts, `manifest.json` and a supported `print/showcase.stl` under `build/tactile-dice/handoffs/`. |
| Dice **Create prototype batch** | A `batch.json` summary, individual handoffs and separate STLs in `plate/` under `build/tactile-dice/prototype-batches/`. |
| Organizer **Make print files** | The same four-part export as `uv run cad export weekly-pill-organizer`. |

For dice, see the [printing and finishing instructions](projects/tactile-dice/README.md#make-print-files) before slicing. Viewer colors and comparison positions stay out of the exported geometry.

## Command reference

Run individual commands as needed. Use `uv run cad --help` for the command list and `uv run cad export tactile-dice --help` for project options.

```sh
uv run cad list
uv run cad list tactile-dice
uv run cad design tactile-dice --size 20
uv run cad export tactile-dice --size 20
uv run cad export tactile-dice --size 20 --handoff
uv run cad batch tactile-dice --vary size
uv run cad rolls tactile-dice 30 30 30 30 30 30 --cocked 2 --off-tray 1
uv run cad preview weekly-pill-organizer
uv run cad export weekly-pill-organizer
uv run cad export --all
uv run cad validate
```

The single blueprint is selected automatically. You can specify it with `--blueprint d6` or `--blueprint rotary-vault` after the corresponding project name. Dice design, export, batch and preview share named options such as `--numbers paws` and `--size 20`. Opening the designer without traits resumes the last viewed design when history exists.

`export --all` builds one default design per blueprint. `validate` checks existing STL files for watertightness, consistent winding and one connected component per file. It defaults to `build/` and accepts a file or directory, for example `uv run cad validate build/tactile-dice`.

## Live CAD preview in VS Code

Install the [OCP CAD Viewer extension](https://github.com/bernhard-42/vscode-ocp-cad-viewer)
matching the workspace's `ocp-vscode` 4.4.x dependency, run `uv sync`, and select the
workspace `.venv` Python interpreter. Start the viewer from its Viewer Manager (port 3939).

**PowerShell users** can open the repository with `code cad-powershell.code-workspace`
from the repository root, then start the viewer in that window. This workspace adds
the PowerShell call operator (`& `) before the extension's quoted Python path.
For an existing workspace, set `"OcpCadViewer.advanced.shellCommandPrefix": "& "`
in its VS Code settings instead. Use this setting only with PowerShell.

If you see `Unexpected token '-m'`, the extension opened the viewer but PowerShell
could not launch its measurement backend. You can still rotate the model and edit
designs. To restore measurements and properties in the current session, keep the
viewer open and run **Tasks: Run Task → CAD: Start Viewer Backend** once.
Skip this task if the backend is already running.

The designer keeps your zoom and viewing angle when editing the same size.
If the die moves out of view, use **Resize** and select a view in the viewer toolbar.
When a treatment needs other changes, the menu suggests one compatible setup.
Open the treatment to see the changes for each choice. Press **B** to cancel.

### Watching blueprint changes

Choose **CAD: Preview Blueprint Changes** and select a blueprint by number, or run a specific configuration.

```sh
uv run cad preview tactile-dice --body corner-pocket --watch
```

Use `--port` for a different viewer port in developer preview. Omit `--watch` for a single update. Saving project Python sources or `cad.toml` triggers a rebuild with the same options. A failed geometry build leaves the previous model visible. Fix the source and save again to retry. Stop the watcher with Ctrl+C before opening the interactive designer in the same viewer. Stop the backend separately.

## Repository architecture and extending the application

A project groups related blueprints. A design is a blueprint with resolved parameters, and a build returns one or more named parts. Each project uses one modeling backend.

- `projects/<slug>/cad.toml` declares the project slug, display name, backend and Python module. The slug must match the directory.
- `projects/<slug>/src/<package>/project.py` supplies `blueprints()`, `validate_project()`, `resolve_design()` and `build()`. Keep geometry and manufacturing details inside the project.
- `src/cad_workspace/` handles discovery, navigation, shared export, preview and mesh validation. A fixed blueprint needs only the project contract. For specialized commands, declare names and descriptions in the manifest’s `[commands]` table and implement `cli_extension()`. See [Tactile Dice](projects/tactile-dice/src/tactile_dice/application.py) for parameter definitions, menu activities and command handlers.
- Tests live in `tests/` and each project’s `tests/`. Run `uv run pytest` for the suite. CI also exports all defaults and validates generated meshes.

Parametric source is canonical. Keep generated files under the ignored `build/` directory. Raw design IDs are SHA-256 digests of the resolved parameters serialized as sorted, compact JSON. Equivalent configurations share an output directory.
