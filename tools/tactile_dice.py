#!/usr/bin/env python3
"""Friendly configurator/exporter for the Tactile Dice project."""

from __future__ import annotations

import argparse
import json
from importlib import import_module
from pathlib import Path
import shutil
import sys

from cadquery import exporters

from export_project import export_design as export_resolved_design
from export_project import export_parts, normalize_stl, repo_root
from project_registry import discover_projects, load_project_module


PROJECT_SLUG = "tactile-dice"
BACK = "__back__"

WORKFLOW_OPTIONS = (
    ("single", "Make one die", "Create a neutral print handoff."),
    ("batch", "Prototype batch", "Compare one controlled change on one plate."),
    ("explore", "Explore in 3D", "Try changes in the VS Code OCP viewer."),
)

BODY_SOURCE_OPTIONS = (
    ("preset", "Start from a preset", "Pick one of the familiar named bodies."),
    ("custom", "Build your own", "Compose base, edge, corner, face and texture traits."),
)

BATCH_TRAIT_OPTIONS = (
    ("base", "Base character", "Compare foundational silhouettes."),
    ("edge", "Edge treatment", "Compare edge treatments."),
    ("corner", "Corner treatment", "Compare corner treatments."),
    ("face", "Face treatment", "Compare face treatments."),
    ("texture", "Surface texture", "Compare surface textures."),
    ("numbers", "Number style", "Keep the other traits fixed and compare number styles."),
    ("size", "Size", "Compare 24, 20 and 16 mm."),
    ("intensity", "Tactile intensity", "Compare Gentle, Standard, and Bold."),
    ("surprise", "Surprise one trait", "Pick one trait for us to explore."),
)


def load_dice_project():
    projects = discover_projects()
    try:
        spec = projects[PROJECT_SLUG]
    except KeyError as exc:
        raise SystemExit(f"CAD project {PROJECT_SLUG!r} was not discovered") from exc
    return spec, load_project_module(spec)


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
    print("Presets:")
    for slug, label, description in module.body_options():
        print(f"  {label:<18} {description}  [id: {slug}]")
    print()
    print("Build-your-own traits:")
    for heading, options in (
        ("Base character", module.base_options()),
        ("Edge treatment", module.edge_options()),
        ("Corner treatment", module.corner_options()),
        ("Face treatment", module.face_options()),
        ("Surface texture", module.texture_options()),
    ):
        print(f"  {heading}:")
        for slug, label, description in options:
            print(f"    {label:<18} {description}  [id: {slug}]")
    print()
    print("Number styles:")
    for slug, label, description in module.mark_options():
        print(f"  {label:<18} {description}  [id: {slug}]")
    print()
    print("Sizes (mm):", ", ".join(module.SIZE_OPTIONS))
    print("Tactile intensity:")
    for slug, label, description in module.intensity_options():
        print(f"  {label:<18} {description}  [id: {slug}]")
    print()
    print("For scripted use:")
    print("  ./dice --body mochi-soft --numbers paws --intensity bold")
    print("  ./dice --base balanced --edge channels --face nested --numbers paws")
    print("  ./dice --base faceted --corner pockets --numbers pips --handoff")
    print("  ./dice --body mochi-soft --numbers paws --intensity bold --handoff")
    print("  ./dice --base balanced --edge channels --numbers paws --batch corner")
    print("  ./dice --body mochi-soft --numbers paws --batch intensity")
    print("  ./dice --body mochi-soft --numbers paws --batch surprise")


def choose(
    title: str,
    options: tuple[tuple[str, str, str], ...],
    *,
    allow_back: bool,
    always_show: tuple[str, ...] = (),
    focus: str | None = None,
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

    commands = "B to go back, Q to quit" if allow_back else "Q to quit"
    while True:
        pages = max(1, (len(matching) + page_size - 1) // page_size)
        visible = (*matching[page * page_size:(page + 1) * page_size], *fixed)
        if redraw:
            print()
            print(f"{title}:")
            if paged:
                suffix = f" matching {query!r}" if query else ""
                noun = "choice" if len(matching) == 1 else "choices"
                print(f"  {len(matching)} {noun}{suffix} · Page {page + 1}/{pages}")
            for index, (_, label, description) in visible:
                print(f"  {index}) {label:<20} {description}")
            if not matching:
                print("  No matching choices. Use / to clear the search.")
            redraw = False

        prompt = (
            f"Choose a number (/search, N/P for pages, {commands}): "
            if paged else f"Choose 1-{len(options)} ({commands}): "
        )
        raw = input(prompt).strip().lower()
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
        if raw.isdigit():
            index = int(raw)
            for number, option in visible:
                if number == index:
                    return option[0]
        print("That choice was not recognized.")


def choose_custom_body(module) -> str | None:
    """Interactively compose one public body specification."""
    steps = ("base", "edge", "corner", "face", "texture")
    titles = {
        "base": "Choose a base character",
        "edge": "Choose an edge treatment",
        "corner": "Choose a corner treatment",
        "face": "Choose a face treatment",
        "texture": "Choose a surface texture",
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
            options = tuple(module.corner_options(selected["base"]))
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

    return module.make_custom_body_slug(
        selected["base"],
        selected["edge"],
        selected["corner"],
        selected["face"], selected["texture"],
    )


def choose_body(module) -> str | None:
    while True:
        source = choose("Choose how to start", BODY_SOURCE_OPTIONS, allow_back=True)
        if source is None or source == BACK:
            return source

        if source == "preset":
            body = choose(
                "Choose a preset",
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
    print(f"  Shape:     {body_label}")
    print(f"  Numbers:   {number_label}")
    print(f"  Intensity: {intensity_label}")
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


def print_quality_notes(screen, *, prefix="CAD quality"):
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
    screen = {}

    def inspect(parts):
        screen.update(quality_screen(parts["die"], size))

    output = export_resolved_design(
        module, PROJECT_SLUG, "d6",
        module.DesignSpec(body, number_style, intensity, size).as_dict(),
        inspect_parts=inspect,
    )
    (output / "quality.json").write_text(json.dumps(screen, indent=2) + "\n", encoding="utf-8")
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
        print_quality_notes(screen)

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

    if output.exists():
        shutil.rmtree(output)

    candidates = []
    for index, candidate_spec in enumerate(specs):
        label = api.candidate_label(index)
        design = design_ref(
            module,
            candidate_spec.body,
            candidate_spec.number_style,
            candidate_spec.intensity, candidate_spec.size,
        )
        candidate_name = f"{label}-{design.slug}"
        candidate_dir = output / "candidates" / candidate_name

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
            design,
        )
        candidates.append(
            api.BatchCandidate(
                label=label,
                design=design,
                handoff_dir=f"candidates/{candidate_name}",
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
                "Choose the number style",
                number_styles,
                allow_back=True,
            )
            if number_style is None:
                return "quit"
            if number_style == BACK:
                break

            while True:
                intensity = choose(
                    "Choose the tactile intensity",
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
                "Choose the baseline number style",
                number_styles,
                allow_back=True,
            )
            if number_style is None:
                return "quit"
            if number_style == BACK:
                break

            while True:
                intensity = choose(
                    "Choose the baseline tactile intensity",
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
                        f"  Baseline: {baseline.shape_label} + "
                        f"{baseline.number_label} + {baseline.intensity_label}"
                    )
                    if requested_trait == "surprise":
                        print(f"  Surprise: {variations().TRAIT_LABELS[varied_trait]}")
                    else:
                        print(f"  Change:   {variations().TRAIT_LABELS[varied_trait]}")
                    print(f"  Pieces:   {len(specs)}")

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


def run_explorer(module) -> int:
    from dice_explorer import explore
    try:
        explore(module, choose, create_handoff, back=BACK)
    except (EOFError, KeyboardInterrupt):
        print("Explorer closed.")
    return 0


def run_interactive(module) -> int:
    print("Tactile Dice")
    print("Make one die, compare variants or explore in 3D.")

    while True:
        workflow = choose(
            "What would you like to make?",
            WORKFLOW_OPTIONS,
            allow_back=False,
        )
        if workflow is None:
            print("No files created.")
            return 0

        if workflow == "explore":
            return run_explorer(module)
        if workflow == "single":
            result = run_single_interactive(module)
        elif workflow == "batch":
            result = run_batch_interactive(module)
        else:
            raise AssertionError(workflow)

        if result == "quit":
            print("No files created.")
            return 0
        if result == "created":
            return 0


def export_size_trial(module) -> Path:

    api = manufacturing_api()
    output = repo_root() / "build" / PROJECT_SLUG / "prototype-batches" / "mochi-pips-size"
    plate = output / "plate"
    plate.mkdir(parents=True, exist_ok=True)
    candidates = []
    for index, key in enumerate(("24", "20", "16")):
        size = int(key)
        name = f"{handoff_api().candidate_label(index)}-{size:g}mm"
        folder = output / "candidates" / name
        die = module.build_design("mochi-soft", "pips", size=key)["die"]
        screen = quality_screen(die, size)
        print_quality_notes(screen, prefix=name)
        export_parts({"die": die}, folder)
        path = export_showcase_stl(die, folder, size=size)
        shutil.copy2(path, plate / f"{name}.stl")
        candidates.append({
            "name": name, "nominal_body_size_mm": size,
            "volume_mm3": screen["finished_volume_mm3"], "showcase": api.showcase_manifest(size),
            "quality_screen": screen,
        })
    manifest = {"body": "mochi-soft", "number_style": "pips", "varied_trait": "size",
                "candidates": candidates}
    (output / "batch.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Size trial ready in {plate}")
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create tactile d6 designs, print handoffs, and prototype batches."
    )
    parser.add_argument("--body", help="Named preset or custom body slug to use")
    parser.add_argument("--base", help="Build-your-own base-character id")
    parser.add_argument("--edge", help="Build-your-own edge-treatment id")
    parser.add_argument("--corner", help="Build-your-own corner-treatment id")
    parser.add_argument("--texture", help="Build-your-own surface texture id")
    parser.add_argument("--face", help="Build-your-own face-treatment id")
    parser.add_argument("--numbers", help="Number-style id to use")
    parser.add_argument("--intensity", help="Tactile-intensity id to use")
    parser.add_argument("--list", action="store_true", help="Show available choices")
    parser.add_argument(
        "--handoff",
        action="store_true",
        help="Create a neutral single-design print handoff",
    )
    parser.add_argument(
        "--batch",
        choices=tuple(option[0] for option in BATCH_TRAIT_OPTIONS),
        help="Create a baseline-first prototype batch changing one trait",
    )
    parser.add_argument("--size", choices=("16", "20", "24"), help="Nominal die size in mm (default 16)")
    parser.add_argument("--size-trial", action="store_true",
                        help="Compare 24, 20 and 16 mm Mochi dice with recessed pips")
    parser.add_argument("--assess", action="store_true",
                        help="Report ideal mass balance and sampled rests as JSON; no exports")
    parser.add_argument("--roll-counts", type=int, nargs=6, metavar="COUNT",
                        help="Summarize observed counts for faces 1 through 6")
    parser.add_argument("--cocked", type=int, help="Number of cocked rolls")
    parser.add_argument("--off-tray", type=int, help="Number of off-tray rolls")
    parser.add_argument("--explore", action="store_true", help="Design in the OCP viewer")
    args = parser.parse_args(argv)
    if args.roll_counts is not None:
        if any(value is not None and value is not False for key, value in vars(args).items()
               if key not in {"roll_counts", "cocked", "off_tray"}):
            parser.error("--roll-counts is independent of design options")
        load_dice_project()
        api = import_module("tactile_dice.assessment")
        try:
            result = api.summarize_rolls(args.roll_counts, cocked=args.cocked or 0,
                                         off_tray=args.off_tray or 0)
        except ValueError as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2))
        return 0
    if args.cocked is not None or args.off_tray is not None:
        parser.error("--cocked and --off-tray require --roll-counts")
    if args.explore:
        if any(value is not None and value is not False
               for key, value in vars(args).items() if key != "explore"):
            parser.error("Start --explore on its own and choose traits in the viewer session")
        _, module = load_dice_project()
        return run_explorer(module)
    if args.size_trial:
        if any(value is not None and value is not False
               for key, value in vars(args).items() if key != "size_trial"):
            parser.error("--size-trial is a fixed comparison and takes no other options")
        _, module = load_dice_project()
        export_size_trial(module)
        return 0

    _, module = load_dice_project()
    number_styles = tuple(module.mark_options())
    intensities = tuple(module.intensity_options())
    base_names = {slug for slug, _, _ in module.base_options()}
    edge_names = {slug for slug, _, _ in module.edge_options()}
    corner_names = {slug for slug, _, _ in module.corner_options()}
    face_names = {slug for slug, _, _ in module.face_options()}
    number_names = {slug for slug, _, _ in number_styles}
    intensity_names = {slug for slug, _, _ in intensities}
    custom_args = (args.base, args.edge, args.corner, args.face, args.texture)
    uses_custom_body = any(value is not None for value in custom_args)

    if args.list:
        if (
            args.body
            or uses_custom_body
            or args.numbers
            or args.size
            or args.intensity
            or args.handoff
            or args.batch
            or args.assess
        ):
            parser.error(
                "--list cannot be combined with body/custom-body arguments, "
                "--numbers, --intensity, --size, --handoff, --assess, or --batch"
            )
        print_options(module)
        return 0

    if args.body and uses_custom_body:
        parser.error("--body cannot be combined with --base/--edge/--corner/--face/--texture")
    if args.body and not module.is_body_name(args.body):
        parser.error(
            f"unknown body {args.body!r}; choose a named preset or valid custom body"
        )
    if args.base and args.base not in base_names:
        parser.error(f"unknown base character {args.base!r}")
    if args.edge and args.edge not in edge_names:
        parser.error(f"unknown edge treatment {args.edge!r}")
    if args.corner and args.corner not in corner_names:
        parser.error(f"unknown corner treatment {args.corner!r}")
    if args.face and args.face not in face_names:
        parser.error(f"unknown face treatment {args.face!r}")
    if args.numbers and args.numbers not in number_names:
        parser.error(
            f"unknown number style {args.numbers!r}; choose from: "
            f"{', '.join(slug for slug, _, _ in number_styles)}"
        )
    if args.intensity and args.intensity not in intensity_names:
        parser.error(
            f"unknown tactile intensity {args.intensity!r}; choose from: "
            f"{', '.join(slug for slug, _, _ in intensities)}"
        )

    if args.assess and args.handoff:
        parser.error("--assess reports geometry without exporting a handoff")
    if args.handoff and args.batch:
        parser.error("--handoff and --batch are separate output modes")

    if (
        not args.body
        and not uses_custom_body
        and not args.numbers
        and not args.size
        and not args.intensity
        and not args.handoff
        and not args.batch
        and not args.assess
    ):
        return run_interactive(module)

    interactive = sys.stdin.isatty()
    if uses_custom_body:
        try:
            body = module.make_custom_body_slug(
                args.base or "balanced",
                args.edge or "plain",
                args.corner or "plain",
                args.face or "plain",
                args.texture or "plain",
            )
        except ValueError as exc:
            parser.error(str(exc))
    elif args.assess and not args.body:
        body = "mochi-soft"
    elif not args.body:
        if not interactive:
            parser.error("--body or build-your-own traits are required in non-interactive mode")
        body = choose_body(module)
        if body is None:
            print("No files created.")
            return 0
        if body == BACK:
            print("No files created.")
            return 0
    else:
        body = args.body

    if args.assess and not args.numbers:
        number_style = "pips"
    elif not args.numbers:
        if not interactive:
            parser.error("--numbers is required in non-interactive mode")
        number_style = choose(
            "Choose the number style",
            number_styles,
            allow_back=False,
        )
        if number_style is None:
            print("No files created.")
            return 0
    else:
        number_style = args.numbers

    size = args.size or module.DEFAULT_SIZE
    intensity = args.intensity or "standard"

    if args.assess:
        baseline = module.DesignSpec(body, number_style, intensity, size)
        trait = None
        specs = (baseline,)
        if args.batch:
            try:
                trait = variations().resolve_trait(baseline, args.batch)
                specs = variations().variation_specs(baseline, trait)
            except ValueError as exc:
                parser.error(str(exc))
        api = import_module("tactile_dice.assessment")
        # Reuse identical unmarked bodies in mark/intensity comparisons.
        references = {}
        results = []
        for spec in specs:
            key = (spec.body, spec.size)
            if key not in references:
                references[key] = module.build_body(*key)
            die = module.build_design_spec(spec)["die"]
            results.append({"design": spec.as_dict(),
                            **api.assess_die(die, references[key], int(spec.size))})
        print(json.dumps({"varied_trait": trait, "candidates": results}, indent=2))
        return 0

    if args.batch:
        try:
            varied_trait = variations().resolve_trait(
                module.DesignSpec(body, number_style, intensity, size), args.batch
            )
        except ValueError as exc:
            parser.error(str(exc))
        create_prototype_batch(
            module,
            body,
            number_style,
            intensity,
            args.batch,
            size=size, resolved_trait=varied_trait,
        )
    elif args.handoff:
        create_handoff(module, body, number_style, intensity, size=size)
    else:
        export_design(module, body, number_style, intensity, size=size)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
