"""Pick saved and authored dice, then export the set without changing either source."""
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import application, book, explorer
from .handoff import handoff_record


def source_rows(module, source):
    if source == "book":
        entries, rows, terms = book.catalogue(module)
        return [spec for _, _, spec in entries], rows, terms
    path = Path.home() / ".tactile-dice" / "history.json"
    history = explorer.History(module, path)
    specs = list(reversed(history.designs))
    descriptions = explorer.aligned_summaries(module, specs)
    rows = [(str(i), f"Design {len(specs)-i}", description)
            for i, description in enumerate(descriptions)]
    return specs, rows, {}


def export_collection(module, selected, root):
    """Write one die at a time. Publish only after the last file succeeds."""
    root.mkdir(parents=True, exist_ok=True)
    records = []
    with TemporaryDirectory(dir=root, prefix=".preparing-") as temp:
        destination = root / datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
        folder = Path(temp) / "files"
        folder.mkdir()
        names = set()
        for i, (spec, (source, label)) in enumerate(selected.items(), 1):
            design = application.design_ref(module, spec.body, spec.number_style, spec.intensity,
                                            spec.size, name=label)
            if design.part_name in names:
                raise ValueError(f"Duplicate filename for {label}")
            names.add(design.part_name)
            print(f"Preparing {i} of {len(selected)} · {label} · {spec.size} mm", flush=True)
            try:
                _, screen = application.write_models(module, design, folder)
            except Exception as error:
                raise RuntimeError(f"{label} could not be exported ({error}).") from error
            application.print_quality_notes(screen)
            records.append({"source": source, **handoff_record(design, screen)})
        (folder / "collection.json").write_text(
            json.dumps({"designs": records}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        folder.rename(destination)
    return destination


def collect(module, choose, back, root):
    selected = {}
    sources = {"history": "History", "book": "Inspiration Book"}
    while True:
        rows = [(key, label, "Choose designs") for key, label in sources.items()]
        if selected:
            rows.append(("export", "Export collection", "Print-ready STLs and editable STEP files"))
            descriptions = explorer.aligned_summaries(module, selected)
            rows.extend((str(i), label, description) for i, ((_, label), description)
                        in enumerate(zip(selected.values(), descriptions)))
        title = f"Print a collection · {len(selected)} selected"
        if selected:
            title += "\nChoose a selected die to remove it"
        action = choose(title, rows, allow_back=True, always_show=(*sources, "export"),
                        back_label="leave collection")
        if action is None:
            return "quit"
        if action == back:
            if selected:
                answer = choose("Leave without exporting?",
                                (("leave", "Discard selection", "Keep saved designs and files"),),
                                allow_back=True, back_label="keep choosing")
                if answer is None:
                    return "quit"
                if answer == back:
                    continue
            return "back"
        if action == "export":
            try:
                destination = export_collection(module, selected, root)
            except (RuntimeError, OSError, ValueError) as error:
                print(f"Could not finish the collection. {error} Your selection is unchanged.")
                continue
            print(f"Collection saved to {destination}")
            print(f"Import these STLs as separate objects in your slicer: {destination / 'print'}")
            print("Use auto-arrange at 100% scale. Keep the rails on the bed.")
            return "back"
        if action not in sources:
            spec = list(selected)[int(action)]
            print(f"Removed {selected.pop(spec)[1]}")
            continue
        try:
            specs, choices, terms = source_rows(module, action)
        except (OSError, ValueError, TypeError, KeyError) as error:
            print(f"Could not read {sources[action]} ({error}). Your selection is unchanged.")
            continue
        if not choices:
            print(f"{sources[action]} is empty.")
            continue
        checked = {key for (key, _, _), spec in zip(choices, specs) if spec in selected}
        answer = choose(f"{sources[action]} · Each design prints once", choices,
                        allow_back=True, back_label="cancel changes", checked=checked,
                        search_terms=terms)
        if answer is None:
            return "quit"
        if answer == back:
            continue
        keep = {spec for (key, _, _), spec in zip(choices, specs) if key in checked}
        for spec in set(specs) - keep:
            selected.pop(spec, None)
        for (key, label, _), spec in zip(choices, specs):
            if key in checked:
                selected.setdefault(spec, (action, label))
