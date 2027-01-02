"""Friendly configurator/exporter for the Tactile Dice project."""

from __future__ import annotations

import json
from importlib import import_module
from pathlib import Path

from cadquery import exporters

from cad_workspace.export import export_design as export_resolved_design
from cad_workspace.export import export_parts, normalize_stl, repo_root



PROJECT_SLUG = "tactile-dice"
BACK = "__back__"

def handoff_api():
    """Load project-specific handoff helpers after project discovery sets sys.path."""
    return import_module("tactile_dice.handoff")


def manufacturing_api():
    """Load project-specific manufacturing helpers after project discovery."""
    return import_module("tactile_dice.manufacturing")


def export_showcase_stl(die, destination: Path, *, size: float, filename: str) -> Path:
    """Export the derived edge-down manufacturing model as one normalized STL."""
    api = manufacturing_api()
    model = api.build_showcase_print(die, size=size)
    print_dir = destination / "print"
    print_dir.mkdir(parents=True, exist_ok=True)
    path = print_dir / filename
    exporters.export(
        model,
        str(path),
        tolerance=0.03,
        angularTolerance=0.08,
    )
    normalize_stl(path)
    return path


def print_options(module) -> None:
    print("Tactile Dice")
    print()
    sections = (
        ("Starting designs", module.body_options()),
        ("Shape", module.base_options()),
        ("Edges", module.edge_options()),
        ("Corners", module.corner_options()),
        ("Faces", module.face_options()),
        ("Texture", module.texture_options()),
        ("Texture placement", tuple((k, *v) for k, v in module.COVERAGE_OPTIONS.items())),
        ("Texture depth", tuple((k, *v) for k, v in module.STRENGTH_OPTIONS.items())),
        ("Numbers", module.mark_options()),
        ("Sizes", tuple((key, *value) for key, value in module.SIZE_OPTIONS.items())),
        ("Number depth", module.intensity_options()),
    )
    width = max(len(label) for _, rows in sections for _, label, _ in rows)
    detail = max(len(desc) for _, rows in sections for _, _, desc in rows)
    for heading, rows in sections:
        if heading == "Shape":
            print("Build-your-own settings:")
        if heading == "Sizes":
            print("Sizes (mm):", ", ".join(module.SIZE_OPTIONS))
        else:
            print(f"{heading}:")
        for slug, label, description in rows:
            print(f"  {label:<{width}}  {description:<{detail}}  [id: {slug}]")
        print()
    print("For scripted use (omitted settings use their defaults):")
    print("  uv run cad export tactile-dice --size 20 --handoff")
    print("  uv run cad design tactile-dice --base balanced --texture woven")
    print("  uv run cad export tactile-dice --body mochi-soft --numbers paws --intensity bold")
    print("  uv run cad export tactile-dice --base balanced --edge channels --face nested --numbers paws")
    print("  uv run cad export tactile-dice --base faceted --corner pockets --numbers pips --handoff")
    print("  uv run cad export tactile-dice --body mochi-soft --numbers paws --intensity bold --handoff")


def choose(
    title: str,
    options: tuple[tuple[str, str, str], ...],
    *,
    allow_back: bool,
    always_show: tuple[str, ...] = (),
    focus: str | None = None,
    back_label: str = "go back",
    default: str | None = None,
    steps: tuple[tuple[str, str, str], ...] = (),
    on_view=None,
    search_terms=None,
    checked=None,
) -> str | None:
    # Small menus retain their ordinary numbered presentation. Large catalogues
    # offer search and paging with stable original choice numbers.
    rows = tuple(enumerate(options, start=1))
    page_size = 20
    paged = len(rows) > page_size
    fixed = tuple(row for row in rows if paged and row[1][0] in always_show)
    entries = tuple(row for row in rows if row not in fixed)
    matching = entries
    page = next((i // page_size for i, (_, option) in enumerate(entries)
                 if paged and option[0] == focus), 0)
    query = ""
    redraw = True

    commands = f"B to {back_label}, Q to quit" if allow_back else "Q to quit"
    if checked is not None:
        commands = f"Enter to keep selection, {commands}"
    if on_view:
        commands = f"V for view, {commands}"
    if steps:
        commands = f"G to go to a step (G2 or G shape), {commands}"
    if default is not None:
        commands = f"Enter to keep current, {commands}"
    shortcut_keys = {"new": "d", "surprise": "s", "history": "h", "reference": "r",
                     "clear": "c", "export": "e", "previous": "p", "next": "n", "view": "v"}
    shortcuts = {shortcut_keys[key]: key for key, _, _ in options
                 if key in shortcut_keys and not (paged and shortcut_keys[key] in {"n", "p"})}
    width = max((len(label) + (4 if shortcut_keys.get(key) in shortcuts else 0)
                 for key, label, _ in options), default=0)
    while True:
        pages = max(1, (len(matching) + page_size - 1) // page_size)
        visible = sorted((*matching[page * page_size:(page + 1) * page_size], *fixed))
        if redraw:
            print()
            print(title if title.endswith("?") else f"{title}:")
            if paged:
                suffix = f" matching {query!r}" if query else ""
                noun = "choice" if len(matching) == 1 else "choices"
                print(f"  {len(matching)} {noun}{suffix} · Page {page + 1}/{pages}")
            formatted = []
            for index, (key, label, description) in visible:
                shortcut = shortcut_keys.get(key)
                if shortcut and shortcut in shortcuts:
                    label = f"[{shortcut.upper()}] {label}"
                formatted.append((index, key, label, description))
            digits = len(str(len(options)))
            for index, key, label, description in formatted:
                mark = ("[x] " if key in checked else "[ ] ") if checked is not None else ""
                print(f"  {index:>{digits}}) {mark}{label:<{width}}  {description}".rstrip())
            if not matching:
                print("  No matching choices. Use / to clear the search.")
            redraw = False

        prompt = (
            f"Choose any number 1-{len(options)} (/search, N/P for pages, {commands}): "
            if paged else f"Choose 1-{len(options)} or a displayed shortcut ({commands}): "
        )
        if checked is not None:
            nav = "/search, N/P for pages, " if paged else ""
            prompt = f"Toggle numbers 1-{len(options)} (e.g. 1,3) · {len(checked)} checked ({nav}{commands}): "
        raw = input(prompt).strip().lower()
        if checked is not None and not raw:
            return "done"
        if not raw and default is not None:
            return default
        if on_view and raw == "v":
            if on_view() is None:
                return None
            redraw = True
            continue
        if steps and raw.startswith("g"):
            target = raw[1:].strip()
            if not target:
                key = choose("Go to step", steps, allow_back=True)
                if key is None:
                    return None
                if key == BACK:
                    redraw = True
                    continue
                return "goto:" + key
            for i, (key, label, _) in enumerate(steps, 1):
                if target in (str(i), key, label.lower()):
                    return "goto:" + key
            print("That step isn't available. Type G to see the steps.")
            continue
        if raw in {"q", "quit"}:
            return None
        if allow_back and raw in {"b", "back"}:
            return BACK
        if paged and raw.startswith("/"):
            query = raw[1:].strip()
            matching = tuple(
                row for row in entries
                if not query or query in " ".join((*row[1], (search_terms or {}).get(row[1][0], ""))).casefold()
            )
            page = 0
            redraw = True
            continue
        if paged and raw in {"n", "next", "p", "previous"}:
            target = page + (1 if raw in {"n", "next"} else -1)
            if 0 <= target < pages:
                page = target
                redraw = True
            else:
                print("No further page in that direction.")
            continue
        if checked is not None:
            values = raw.replace(",", " ").split()
            if not values or not all(v.isdecimal() and len(v) <= len(str(len(options)))
                                     and 1 <= int(v) <= len(options) for v in values):
                print("Enter one or more design numbers.")
                continue
            for index in dict.fromkeys(map(int, values)):
                key, label, _ = options[index - 1]
                if key in checked:
                    checked.remove(key)
                    print(f"Removed {label}")
                else:
                    checked.add(key)
                    print(f"Selected {label}")
            redraw = True
            continue
        if raw in shortcuts:
            return shortcuts[raw]
        if raw.isdecimal():
            index = int(raw)
            if 1 <= index <= len(options):
                key, label, _ = options[index - 1]
                print(f"Selected {label}", flush=True)
                return key
        print("That choice was not recognized.")


def option_by_slug(
    options: tuple[tuple[str, str, str], ...],
    slug: str,
) -> tuple[str, str, str]:
    for option in options:
        if option[0] == slug:
            return option
    raise ValueError(slug)


def design_ref(module, body: str, number_style: str, intensity: str, size: str, *, name=None):
    api = handoff_api()
    body_label = module.body_label(body)
    number_label = option_by_slug(tuple(module.mark_options()), number_style)[1]
    intensity_label = option_by_slug(tuple(module.intensity_options()), intensity)[1]
    return api.DesignRef(
        spec=module.DesignSpec(body, number_style, intensity, size),
        name=name,
        shape_label=body_label,
        number_label=number_label,
        intensity_label=intensity_label,
    )


def quality_screen(die, size):
    return import_module("tactile_dice.assessment").screen_die(die, int(size))


def print_quality_notes(screen, *, prefix="CAD check"):
    for note in screen["quality_notes"]:
        print(f"  {prefix}: {note}")


def export_design(
    module,
    body: str,
    number_style: str,
    intensity: str = "standard",
    *,
    size: str,
    announce: bool = True,
) -> Path:
    output = export_resolved_design(
        module, PROJECT_SLUG, "d6",
        module.DesignSpec(body, number_style, intensity, size).as_dict(),
    )
    report_path = output / "quality.json"
    if announce:
        design = design_ref(module, body, number_style, intensity, size)
        print()
        print(
            f"Created: {design.shape_label} + {design.number_label} + "
            f"{design.intensity_label} · {size} mm"
        )
        print()
        print("STL:")
        print(f"  {(output / 'stl' / 'die.stl').relative_to(repo_root())}")
        print()
        print("Editable CAD:")
        print(f"  {(output / 'step' / 'die.step').relative_to(repo_root())}")
        print()
        print(f"CAD check details: {report_path.relative_to(repo_root())}")
        print_quality_notes(json.loads(report_path.read_text(encoding="utf-8")))

    return output


def write_models(module, design, destination, prepared=None):
    size = design.spec.size
    if prepared is None:
        parts = module.build_design_spec(design.spec)
        screen = quality_screen(parts["die"], size)
        screen["quality_notes"].extend(import_module("tactile_dice.assessment").design_notes(design.spec))
    else:
        die, screen = prepared
        parts = {"die": die}
    export_parts({design.part_name: parts["die"]}, destination)
    showcase_path = export_showcase_stl(parts["die"], destination, size=int(size),
                                        filename=design.print_name)
    return showcase_path, screen


def create_handoff(
    module,
    body: str,
    number_style: str,
    intensity: str = "standard",
    *,
    size: str,
    output: Path | None = None,
    announce: bool = True,
    prepared=None,
    name: str | None = None,
) -> Path:
    api = handoff_api()
    design = design_ref(module, body, number_style, intensity, size, name=name)
    folder = design.part_name if name else design.slug
    destination = output or (repo_root() / "build" / PROJECT_SLUG / "handoffs" / folder)

    showcase_path, screen = write_models(module, design, destination, prepared)
    api.write_handoff_manifest(destination, design, screen)

    if announce:
        print()
        print(
            f"Created print handoff: {design.shape_label} + "
            f"{design.number_label} + {design.intensity_label} · {size} mm"
        )
        print(f"  {destination.relative_to(repo_root())}")
        print()
        print("Recommended print STL (1-2 edge down + breakaway rail):")
        print(f"  {showcase_path.relative_to(repo_root())}")
        print()
        print("Canonical STL:")
        print(f"  {(destination / 'stl' / (design.part_name + '.stl')).relative_to(repo_root())}")
        print()
        print("Editable CAD:")
        print(f"  {(destination / 'step' / (design.part_name + '.step')).relative_to(repo_root())}")
        print()
        print("Handoff manifest:")
        print(f"  {(destination / 'manifest.json').relative_to(repo_root())}")
        print_quality_notes(screen)

    return destination


def run_explorer(module, initial=None):
    from .explorer import explore
    return explore(module, choose, create_handoff, back=BACK, initial=initial) or 0


def parameters(module):
    """Flag names and choices derive from the blueprint's existing catalog."""
    return {
        "body": ("--body", None, "Named preset or custom body slug"),
        "base": ("--base", tuple(module.BASE_OPTIONS), "Shape"),
        "edge": ("--edge", tuple(module.EDGE_OPTIONS), "Edges"),
        "corner": ("--corner", tuple(module.CORNER_OPTIONS), "Corners"),
        "face": ("--face", tuple(module.FACE_OPTIONS), "Faces"),
        "texture": ("--texture", tuple(module.TEXTURE_OPTIONS), "Texture"),
        "coverage": ("--coverage", tuple(module.COVERAGE_OPTIONS), "Texture placement"),
        "strength": ("--strength", tuple(module.STRENGTH_OPTIONS), "Texture depth"),
        "number_style": ("--numbers", tuple(module.MARK_OPTIONS), "Numbers"),
        "intensity": ("--intensity", tuple(module.INTENSITY_OPTIONS), "Number depth"),
        "size": ("--size", tuple(module.SIZE_OPTIONS), "Nominal die size in mm (default 16)"),
    }


def export(module, blueprint, values, *, handoff=False):
    spec = module.DesignSpec(**module.resolve_design(blueprint, values))
    body = values.get("body", spec.body)
    create = create_handoff if handoff else export_design
    return create(module, body, spec.number_style, spec.intensity, size=spec.size)


def design(module, blueprint, values):
    initial = module.DesignSpec(**module.resolve_design(blueprint, values)) if values else None
    return run_explorer(module, initial=initial)


def activities(commands):
    return [("design", "Designer"), ("book", "Inspiration Book"),
            ("collection", "Print a collection")]


def interact(action, module, blueprint):
    if action == "design":
        return design(module, blueprint, {})
    if action == "book":
        from .book import browse
        folder = repo_root() / "build" / PROJECT_SLUG / "workshop"
        return browse(module, choose, create_handoff, BACK, folder)
    if action == "collection":
        from .collection import collect
        return collect(module, choose, BACK, repo_root() / "build" / PROJECT_SLUG / "collections")
    raise ValueError(f"Unknown activity: {action}")


def configure(command, parser):
    if command == "export":
        parser.add_argument("--handoff", action="store_true", help="Create a print-ready handoff")


def execute(args, module, blueprint, values):
    if args.command == "design":
        result = design(module, blueprint, values)
        return 0 if result == "back" else result
    elif args.command == "export":
        export(module, blueprint, values, handoff=args.handoff)
    else:
        raise ValueError(f"Unsupported command {args.command}")
    return 0
