# CAD

Source-controlled parametric CAD projects and the tooling used to build and validate them.

## Model

The repository is organized as:

```text
repository
  project family
    blueprint
      printable part(s)
```

A **project** represents a product or design family. A **blueprint** is a parametric construction model. A **design** combines a blueprint with resolved parameters. A blueprint may be a single simple model or a multi-part mechanical assembly.

Each project declares one modeling backend in `cad.toml`. Current projects use CadQuery; blueprints within a project do not mix CAD backends.

## Projects

- [`projects/tactile-dice`](projects/tactile-dice/) — tactile d6 design family with one d6 blueprint and six body presets.
- [`projects/weekly-pill-organizer`](projects/weekly-pill-organizer/) — weekly pill-organizer design family; currently contains the Rotary Vault blueprint.

## Repository structure

```text
projects/<project>/
  cad.toml
  README.md
  src/<python_package>/
    project.py
    blueprints/
    common/              # only when multiple blueprints genuinely share domain geometry
  tests/

src/cad_workspace/
  cli.py
  registry.py
  export.py
  preview.py
  mesh.py

build/<project>/<blueprint>/[<design-id>/]
  step/
  stl/
```

`project.py` is the stable repository-facing contract. Each project exposes its blueprint names, validates its project-level invariants, resolves design parameters, and builds one requested blueprint. Projects declare specialized command names and descriptions in the manifest’s `[commands]` table. The CLI loads the selected project’s `cli_extension()` for its parameters, menu activities and command handlers; fixed blueprints need no extension. The extension is part of the project, not a separate executable. Internal module layout may grow with the design: a simple blueprint can be one module while a mechanical assembly can be a package containing several physical parts.

Text-based parametric source is canonical. Generated manufacturing/interchange files such as STL, STEP, and 3MF are written under `build/` and are not committed. Exact prototype or print-ready binaries can be attached to tagged GitHub releases when useful for handoff.

## Environment

The workspace uses Python 3.12 or 3.13 and declares repository tooling dependencies once in the root `pyproject.toml`.

With `uv`:

```sh
uv sync
uv run pytest
uv run cad list
uv run cad export tactile-dice
uv run cad export weekly-pill-organizer --blueprint rotary-vault
uv run cad export --all
uv run cad validate build
```

Run `uv run cad` to choose a project and activity interactively. The same command
works in PowerShell, macOS and Linux. For scripted workflows:

```sh
uv run cad list tactile-dice
uv run cad design tactile-dice
uv run cad export tactile-dice --size 20
uv run cad export tactile-dice --size 20 --handoff
uv run cad batch tactile-dice --vary size
uv run cad preview weekly-pill-organizer --watch
uv run cad validate
```

Use `uv run cad --help` or `uv run cad export tactile-dice --help` for command
and project-specific options. The project selector exposes only supported
activities; fixed blueprints need no design parameters. Delete the generated
`build/` directory to clean exports.

Adding a future project should normally require only a new `projects/<project>/` tree and its `cad.toml`; CI and build tooling discover projects rather than maintaining a hard-coded project list.

## Live CAD preview in VS Code

Install the [OCP CAD Viewer extension](https://github.com/bernhard-42/vscode-ocp-cad-viewer)
matching the workspace's `ocp-vscode` 4.4.x dependency, run `uv sync`, and select the
workspace `.venv` Python interpreter. Start the viewer from its Viewer Manager (port 3939).
If the extension starts a PowerShell terminal but its quoted Python command fails with
`Unexpected token '-m'`, keep the viewer open and run **Tasks: Run Task → CAD: Start Viewer Backend**
instead. This process task bypasses shell quoting. Do not start a second backend if one
is already running. If needed, retry the Viewer Manager action to establish the extension
listener first. The backend flag is for the VS Code extension, not a standalone viewer.

Preview and export accept repeated `--name value` options with an explicit blueprint. Each project resolves defaults and validates its own parameters. Change options by restarting the command. Watch mode preserves them on each source rebuild. Repository `cad export --all` exports one default design per blueprint. Each export records its resolved parameters in `design.json`. Parameterized designs use the SHA-256 digest of the sorted compact JSON parameters under the blueprint directory.

Use **Tasks: Run Task → CAD: Open Designer** for the interactive project menu.
Run **Tasks: Run Task → CAD: Preview Blueprint Changes** and choose the project/blueprint by number
in the terminal. Or run a specific blueprint directly:

```sh
uv run cad list
uv run cad preview tactile-dice --blueprint d6 --body corner-pocket --watch
```

Omit `--watch` for a single preview; use `--port` if the extension uses a different port.
Save changes to the selected project's Python sources or `cad.toml` to refresh its named
parts in the viewport. Enable VS Code Auto Save (After Delay, e.g. 1500 ms) if desired;
no global settings changes are required. Rebuilds are serialized and coalesced; a failed
geometry build leaves the previous successful preview in place. Fix and save again to retry.
Stop the preview with Ctrl+C in its terminal (or terminate the task) and select a different
blueprint by restarting it. Stop the backend separately when done.

The developer preview shows canonical parts; Tactile Dice’s interactive designer adds colored marks, history and reference comparison. Preview uses the same canonical blueprint builders as export; it writes no STEP/STL
files and does not include manufacturing-only supports. Multi-part blueprints are shown
with their part names and original coordinates. The viewer normally retains its camera
orientation between updates. Export and mesh validation remain separate, explicit steps.
