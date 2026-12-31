"""Friendly configurator/exporter for the Tactile Dice project."""

from __future__ import annotations

import json
from importlib import import_module
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from cadquery import exporters

from cad_workspace.export import export_design as export_resolved_design
from cad_workspace.export import export_parts, normalize_stl, repo_root



PROJECT_SLUG = "tactile-dice"
BACK = "__back__"

BODY_SOURCE_OPTIONS = (
    ("preset", "Choose a starting design", "Start with a shape and matching details."),
    ("custom", "Build your own", "Pick the shape, edges, corners, faces and texture."),
)

BATCH_TRAIT_OPTIONS = (
    ("base", "Shape", "Compare shapes."),
    ("edge", "Edges", "Compare grooves, ribs and other edge details."),
    ("corner", "Corners", "Compare the details at each tip."),
    ("face", "Faces", "Compare the frames around the numbers."),
    ("texture", "Texture", "Compare patterns you can feel."),
    ("coverage", "Texture placement", "Compare Whole face and Around the edges."),
    ("strength", "Texture depth", "Compare Light, Medium and Deep."),
    ("numbers", "Numbers", "Compare dots, pictures and symbols."),
    ("size", "Size", "Compare 16, 20 and 24 mm."),
    ("intensity", "Number depth", "Compare Shallow, Medium, and Deep."),
    ("surprise", "Surprise me", "Let the designer choose what to vary."),
)


def handoff_api():
    """Load project-specific handoff helpers after project discovery sets sys.path."""
    return import_module("tactile_dice.handoff")


def variations():
    return import_module("tactile_dice.blueprints.d6.variations")


def manufacturing_api():
    """Load project-specific manufacturing helpers after project discovery."""
    return import_module("tactile_dice.manufacturing")


def export_showcase_stl(die, destination: Path, *, size: float) -> Path:
    """Export the derived edge-down manufacturing model as one normalized STL."""
    api = manufacturing_api()
    model = api.build_showcase_print(die, size=size)
    print_dir = destination / "print"
    print_dir.mkdir(parents=True, exist_ok=True)
    path = print_dir / "showcase.stl"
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
    print("Batch settings:", ", ".join(key for key, _, _ in BATCH_TRAIT_OPTIONS))
    print("For scripted use (omitted settings use their defaults):")
    print("  uv run cad export tactile-dice --size 20 --handoff")
    print("  uv run cad batch tactile-dice --vary size")
    print("  uv run cad design tactile-dice --base balanced --texture woven")
    print("  uv run cad export tactile-dice --body mochi-soft --numbers paws --intensity bold")
    print("  uv run cad export tactile-dice --base balanced --edge channels --face nested --numbers paws")
    print("  uv run cad export tactile-dice --base faceted --corner pockets --numbers pips --handoff")
    print("  uv run cad export tactile-dice --body mochi-soft --numbers paws --intensity bold --handoff")
    print("  uv run cad batch tactile-dice --base balanced --edge channels --numbers paws --vary corner")
    print("  uv run cad batch tactile-dice --body mochi-soft --numbers paws --vary intensity")
    print("  uv run cad batch tactile-dice --body mochi-soft --numbers paws --vary surprise")
    print("  uv run cad rolls tactile-dice 30 30 30 30 30 30 --cocked 0 --off-tray 0")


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
    if on_view:
        commands = f"V for view, {commands}"
    if steps:
        commands = f"G to go to a step (G2 or G shape), {commands}"
    if default is not None:
        commands = f"Enter to keep current, {commands}"
    shortcut_keys = {"new": "d", "surprise": "s", "history": "h", "reference": "r",
                     "clear": "c", "export": "e", "previous": "p", "next": "n"}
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
                formatted.append((index, label, description))
            digits = len(str(len(options)))
            for index, label, description in formatted:
                print(f"  {index:>{digits}}) {label:<{width}}  {description}".rstrip())
            if not matching:
                print("  No matching choices. Use / to clear the search.")
            redraw = False

        prompt = (
            f"Choose any number 1-{len(options)} (/search, N/P for pages, {commands}): "
            if paged else f"Choose 1-{len(options)} or a displayed shortcut ({commands}): "
        )
        raw = input(prompt).strip().lower()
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
                if not query or query in " ".join(row[1]).casefold()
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
        if raw in shortcuts:
            return shortcuts[raw]
        if raw.isdecimal():
            index = int(raw)
            if 1 <= index <= len(options):
                key, label, _ = options[index - 1]
                print(f"Selected {label}", flush=True)
                return key
        print("That choice was not recognized.")


def choose_custom_body(module) -> str | None:
    """Interactively compose one public body specification."""
    steps = ("base", "edge", "corner", "face", "texture", "coverage", "strength")
    titles = {
        "base": "Choose a shape",
        "edge": "Choose edges",
        "corner": "Choose corners",
        "face": "Choose faces",
        "texture": "Choose a texture",
        "coverage": "Choose texture placement",
        "strength": "Choose texture depth",
    }
    selected: dict[str, str] = {}
    index = 0

    while index < len(steps):
        trait = steps[index]
        if trait == "base":
            options = tuple(module.base_options())
        elif trait == "edge":
            options = tuple(module.edge_options(selected["base"]))
        elif trait == "corner":
            options = tuple(module.corner_options(selected["base"], selected["edge"]))
        elif trait in ("coverage", "strength"):
            if selected["texture"] == "plain":
                break
            options = tuple((k, *v) for k, v in variations().FINISH_OPTIONS[trait].items())
        elif trait == "texture":
            options = module.texture_options(**selected)
            if len(options) == 1:
                selected[trait] = "plain"
                break
        elif trait == "face":
            options = tuple(module.face_options(selected["base"], selected["edge"]))
        else:
            raise AssertionError(trait)

        choice = choose(titles[trait], options, allow_back=True)
        if choice is None:
            return None
        if choice == BACK:
            if index == 0:
                return BACK
            index -= 1
            for later_trait in steps[index:]:
                selected.pop(later_trait, None)
            continue

        selected[trait] = choice
        index += 1

    return module.make_custom_body_slug(**selected)


def choose_body(module) -> str | None:
    while True:
        source = choose("Choose how to start", BODY_SOURCE_OPTIONS, allow_back=True)
        if source is None or source == BACK:
            return source

        if source == "preset":
            body = choose(
                "Choose a starting design",
                tuple(module.body_options()),
                allow_back=True,
            )
        elif source == "custom":
            body = choose_custom_body(module)
        else:
            raise AssertionError(source)

        if body == BACK:
            continue
        return body


def confirm_design(
    body_label: str,
    number_label: str,
    intensity_label: str,
    prompt: str,
) -> str:
    print()
    print("Your die:")
    print(f"  Shape:         {body_label}")
    print(f"  Numbers:       {number_label}")
    print(f"  Number depth:  {intensity_label}")
    print()

    while True:
        raw = input(f"{prompt} [Y] Yes  [B] Back  [Q] Quit: ").strip().lower()
        if raw in {"", "y", "yes"}:
            return "create"
        if raw in {"b", "back"}:
            return "back"
        if raw in {"q", "quit"}:
            return "quit"
        print("Enter Y, B, or Q.")


def option_by_slug(
    options: tuple[tuple[str, str, str], ...],
    slug: str,
) -> tuple[str, str, str]:
    for option in options:
        if option[0] == slug:
            return option
    raise ValueError(slug)


def design_ref(module, body: str, number_style: str, intensity: str, size: str):
    api = handoff_api()
    body_label = module.body_label(body)
    number_label = option_by_slug(tuple(module.mark_options()), number_style)[1]
    intensity_label = option_by_slug(tuple(module.intensity_options()), intensity)[1]
    return api.DesignRef(
        spec=module.DesignSpec(body, number_style, intensity, size),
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
) -> Path:
    api = handoff_api()
    design = design_ref(module, body, number_style, intensity, size)
    destination = output or (repo_root() / "build" / PROJECT_SLUG / "handoffs" / design.slug)

    if prepared is None:
        parts = module.build_design_spec(design.spec)
        screen = quality_screen(parts["die"], size)
        screen["quality_notes"].extend(import_module("tactile_dice.assessment").design_notes(design.spec))
    else:
        die, screen = prepared
        parts = {"die": die}
    export_parts(parts, destination)
    showcase_path = export_showcase_stl(parts["die"], destination, size=int(size))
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
        print(f"  {(destination / 'stl' / 'die.stl').relative_to(repo_root())}")
        print()
        print("Editable CAD:")
        print(f"  {(destination / 'step' / 'die.step').relative_to(repo_root())}")
        print()
        print("Handoff manifest:")
        print(f"  {(destination / 'manifest.json').relative_to(repo_root())}")
        print_quality_notes(screen)

    return destination


def create_prototype_batch(
    module,
    body: str,
    number_style: str,
    intensity: str,
    requested_trait: str,
    *,
    size: str,
    resolved_trait: str | None = None,
    announce: bool = True,
) -> Path:
    api = handoff_api()
    baseline = design_ref(module, body, number_style, intensity, size)
    varied_trait = resolved_trait or variations().resolve_trait(baseline.spec, requested_trait)
    specs = variations().variation_specs(baseline.spec, varied_trait)
    output = (repo_root() / "build" / PROJECT_SLUG / "prototype-batches"
              / f"{baseline.slug}--vary-{varied_trait}")

    # A late candidate can fail its geometry checks. Publish only completed
    # batches, keeping the previous one intact during generation.
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".batch-") as temp:
        staged = Path(temp) / "new"
        staged.mkdir()
        candidates = _write_candidates(module, api, staged, specs, baseline,
                                       requested_trait, varied_trait)
        # Keep the backup outside temporary cleanup if restoration itself fails.
        backup = Path(temp + "-previous")
        if output.exists():
            output.rename(backup)
        try:
            staged.rename(output)
        except BaseException:
            if backup.exists():
                backup.rename(output)
            raise
        if backup.exists():
            shutil.rmtree(backup)

    if announce:
        print()
        print(
            f"Created prototype batch: {len(candidates)} candidates, "
            f"varying {variations().TRAIT_LABELS[varied_trait].lower()}."
        )
        if requested_trait == "surprise":
            print(f"Surprise chose: {variations().TRAIT_LABELS[varied_trait]}")
        print(f"  {output.relative_to(repo_root())}")
        print()
        print("Drop all STL files from this folder into Bambu Studio:")
        print(f"  {(output / 'plate').relative_to(repo_root())}")
        print()
        for candidate in candidates:
            print(
                f"  {candidate.label}) "
                f"{candidate.design.shape_label} + "
                f"{candidate.design.number_label} + "
                f"{candidate.design.intensity_label} · {candidate.design.spec.size} mm"
            )
            print_quality_notes({"quality_notes": candidate.quality_notes})

    return output


def _write_candidates(module, api, output, specs, baseline, requested_trait, varied_trait):
    candidates = []
    for index, candidate_spec in enumerate(specs):
        label = api.candidate_label(index)
        design = design_ref(
            module,
            candidate_spec.body,
            candidate_spec.number_style,
            candidate_spec.intensity, candidate_spec.size,
        )
        candidate_dir = output / "candidates" / label

        create_handoff(
            module,
            candidate_spec.body,
            candidate_spec.number_style,
            candidate_spec.intensity,
            size=candidate_spec.size,
            output=candidate_dir,
            announce=False,
        )
        screening = json.loads((candidate_dir / "manifest.json").read_text(encoding="utf-8"))
        plate_stl = api.copy_plate_stl(
            candidate_dir / "print" / "showcase.stl",
            output / "plate",
            label,
        )
        candidates.append(
            api.BatchCandidate(
                label=label,
                design=design,
                handoff_dir=f"candidates/{label}",
                plate_stl=f"plate/{plate_stl.name}",
                quality_notes=tuple(screening["quality_screen"]["quality_notes"]),
            )
        )

    api.write_batch_summary(
        output,
        baseline,
        requested_trait,
        varied_trait,
        tuple(candidates),
    )
    return candidates


def run_single_interactive(module) -> str:
    number_styles = tuple(module.mark_options())
    intensities = tuple(module.intensity_options())

    while True:
        body = choose_body(module)
        if body is None:
            return "quit"
        if body == BACK:
            return "back"

        while True:
            number_style = choose(
                "Choose numbers",
                number_styles,
                allow_back=True,
            )
            if number_style is None:
                return "quit"
            if number_style == BACK:
                break

            while True:
                intensity = choose(
                    "Choose number depth",
                    intensities,
                    allow_back=True,
                )
                if intensity is None:
                    return "quit"
                if intensity == BACK:
                    break
                size = choose("Choose die size", tuple(
                    (key, *info) for key, info in module.SIZE_OPTIONS.items()
                ), allow_back=True)
                if size is None:
                    return "quit"
                if size == BACK:
                    continue

                body_label = f"{module.body_label(body)} · {size} mm"
                number_label = option_by_slug(number_styles, number_style)[1]
                intensity_label = option_by_slug(intensities, intensity)[1]
                action = confirm_design(
                    body_label,
                    number_label,
                    intensity_label,
                    "Create print handoff?",
                )
                if action == "quit":
                    return "quit"
                if action == "back":
                    continue

                create_handoff(module, body, number_style, intensity, size=size)
                return "created"


def run_batch_interactive(module) -> str:
    number_styles = tuple(module.mark_options())
    intensities = tuple(module.intensity_options())

    while True:
        body = choose_body(module)
        if body is None:
            return "quit"
        if body == BACK:
            return "back"

        while True:
            number_style = choose(
                "Choose numbers for the starting die",
                number_styles,
                allow_back=True,
            )
            if number_style is None:
                return "quit"
            if number_style == BACK:
                break

            while True:
                intensity = choose(
                    "Choose number depth for the starting die",
                    intensities,
                    allow_back=True,
                )
                if intensity is None:
                    return "quit"
                if intensity == BACK:
                    break
                size = choose("Choose die size", tuple(
                    (key, *info) for key, info in module.SIZE_OPTIONS.items()
                ), allow_back=True)
                if size is None:
                    return "quit"
                if size == BACK:
                    continue

                baseline = design_ref(module, body, number_style, intensity, size)
                available = variations().available_traits(baseline.spec)
                options = tuple(
                    option for option in BATCH_TRAIT_OPTIONS
                    if option[0] in (*available, "surprise")
                )
                while True:
                    requested_trait = choose(
                        "What should change?",
                        options,
                        allow_back=True,
                    )
                    if requested_trait is None:
                        return "quit"
                    if requested_trait == BACK:
                        break

                    varied_trait = variations().resolve_trait(baseline.spec, requested_trait)
                    specs = variations().variation_specs(baseline.spec, varied_trait)

                    print()
                    print("Prototype batch:")
                    print(
                        f"  Starting die: {baseline.shape_label} + "
                        f"{baseline.number_label} + {baseline.intensity_label}"
                    )
                    if requested_trait == "surprise":
                        print(f"  Surprise:     {variations().TRAIT_LABELS[varied_trait]}")
                    else:
                        print(f"  Change:       {variations().TRAIT_LABELS[varied_trait]}")
                    print(f"  Pieces:       {len(specs)}")

                    action = confirm_design(
                        f"{baseline.shape_label} · {size} mm",
                        baseline.number_label,
                        baseline.intensity_label,
                        "Create prototype batch?",
                    )
                    if action == "quit":
                        return "quit"
                    if action == "back":
                        continue

                    create_prototype_batch(
                        module,
                        body,
                        number_style,
                        intensity,
                        requested_trait,
                        size=size, resolved_trait=varied_trait,
                    )
                    return "created"


def run_explorer(module, initial=None) -> int:
    from .explorer import explore
    return explore(module, choose, create_handoff, back=BACK, initial=initial) or 0


def print_roll_summary(report):
    print(f"Readable rolls: {report['readable_rolls']} of {report['attempts']}")
    print(f"Unclear top face: {report['cocked']} · Off tray: {report['off_tray']}")
    print()
    print(f"{'Face':<6}{'Rolls':>8}{'Share':>12}{'Approx. 95% range':>24}")
    for row in report["faces"]:
        share = "-" if row["fraction"] is None else f"{row['fraction']:.1%}"
        interval = row["wilson_95"]
        bounds = "-" if interval is None else f"{interval[0]:.1%}–{interval[1]:.1%}"
        print(f"{row['face']:<6}{row['count']:>8}{share:>12}{bounds:>24}")
    print()
    print(report["limitations"])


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


def batch(module, blueprint, values, trait):
    spec = module.DesignSpec(**module.resolve_design(blueprint, values))
    varied = variations().resolve_trait(spec, trait)
    create_prototype_batch(module, values.get("body", spec.body), spec.number_style,
                           spec.intensity, trait, size=spec.size, resolved_trait=varied)


def batch_traits():
    return tuple(key for key, _, _ in BATCH_TRAIT_OPTIONS)


def add_roll_arguments(parser):
    parser.add_argument("counts", type=int, nargs=6, metavar="COUNT")
    parser.add_argument("--cocked", type=int, default=0)
    parser.add_argument("--off-tray", type=int, default=0)


def rolls(args):
    api = import_module("tactile_dice.assessment")
    print_roll_summary(api.summarize_rolls(args.counts, cocked=args.cocked, off_tray=args.off_tray))


def activities(commands):
    return [("design", commands["design"]), ("export", "Make print files"),
            ("batch", commands["batch"]), ("rolls", commands["rolls"]),
            ("paper", "Print The Little Dice Workshop (PDF)")]


def interact(action, module, blueprint):
    if action == "paper":
        from .printing import workshop
        try:
            return workshop(repo_root() / "build" / PROJECT_SLUG / "workshop", choose, BACK)
        except Exception as error:
            print(f"Could not prepare the PDF ({error}).")
            return "back"
    if action == "design":
        return design(module, blueprint, {})
    if action == "export":
        return run_single_interactive(module)
    if action == "batch":
        return run_batch_interactive(module)
    while True:
        entry = input("Counts for faces 1–6, unclear rolls and off-tray rolls (B back, Q quit): ").strip()
        if entry.lower() in ("b", "q"):
            return "back" if entry.lower() == "b" else "quit"
        try:
            counts = list(map(int, entry.split()))
            if len(counts) not in (6, 8):
                raise ValueError("Enter six face counts, optionally followed by both extra counts.")
            extra = counts[6:] or [0, 0]
            api = import_module("tactile_dice.assessment")
            print_roll_summary(api.summarize_rolls(counts[:6], cocked=extra[0], off_tray=extra[1]))
            return 0
        except ValueError as error:
            print(error)


def uses_design(command):
    return command != "rolls"


def configure(command, parser):
    if command == "rolls":
        add_roll_arguments(parser)
    elif command == "batch":
        parser.add_argument("--vary", required=True, choices=batch_traits(), help="Change one setting")
    elif command == "export":
        parser.add_argument("--handoff", action="store_true", help="Create a print-ready handoff")


def execute(args, module, blueprint, values):
    if args.command == "rolls":
        rolls(args)
    elif args.command == "design":
        return design(module, blueprint, values)
    elif args.command == "batch":
        batch(module, blueprint, values, args.vary)
    elif args.command == "export":
        export(module, blueprint, values, handoff=args.handoff)
    else:
        raise ValueError(f"Unsupported command {args.command}")
    return 0
