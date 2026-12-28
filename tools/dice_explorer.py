"""Terminal controls for the existing OCP viewer. Import after project discovery."""

from functools import lru_cache
import json
from pathlib import Path

from tactile_dice.assessment import screen_die
from tactile_dice.blueprints.d6 import variations
from tactile_dice.blueprints.d6.body import resolve_body_spec
from tactile_dice.blueprints.d6.design import DesignSpec
from tactile_dice.blueprints.d6.parameters import SIZE


def describe(module, spec):
    body = resolve_body_spec(spec.body)
    return {
        trait: options[key][0]
        for trait, options, key in (
            ("base", module.BASE_OPTIONS, body.base),
            ("edge", module.EDGE_OPTIONS, body.edge),
            ("corner", module.CORNER_OPTIONS, body.corner),
            ("face", module.FACE_OPTIONS, body.face),
            ("texture", module.TEXTURE_OPTIONS, body.texture),
            ("size", module.SIZE_OPTIONS, spec.size),
            ("numbers", module.MARK_OPTIONS, spec.number_style),
            ("intensity", module.INTENSITY_OPTIONS, spec.intensity),
        )
    }


def summary(module, spec):
    values = describe(module, spec)
    return " · ".join(label for label in values.values() if label != "Plain")


def load_favorite(module, path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or set(data) - {"size"} != {"body", "number_style", "intensity"}
            or not all(isinstance(value, str) for value in data.values())):
        raise ValueError("Incomplete favorite")
    # Favorites saved before size selection were all 24 mm.
    data.setdefault("size", "24")
    return DesignSpec(**module.resolve_design("d6", data))


def save_favorite(path, spec):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(spec.as_dict(), indent=2), encoding="utf-8")
    pending.replace(path)


def explore(module, choose, handoff, *, back, favorite=None, show=None, initial=None):
    if show is None:
        from ocp_vscode import show
    favorite = favorite or Path.home() / ".tactile-dice" / "favorite.json"

    @lru_cache(maxsize=4)
    def shape(spec):
        print("Building", summary(module, spec), flush=True)
        die = module.build_design_spec(spec)["die"]
        return die, screen_die(die, int(spec.size))

    def display(spec, pinned):
        current, screen = shape(spec)
        if pinned is None:
            show(current, names=["Current"], port=3939)
        else:
            gap = SIZE * 0.7
            reference, reference_screen = shape(pinned)
            show(reference.translate((-gap, 0, 0)), current.translate((gap, 0, 0)),
                 names=["A - Reference", "B - Current"], port=3939)
            for note in reference_screen["quality_notes"]:
                print(f"  A · CAD quality: {note}")
        for note in screen["quality_notes"]:
            print(f"  {'B · ' if pinned else ''}CAD quality: {note}")

    def try_trait(original, pinned, trait):
        # Keep numbering stable while auditioning alternatives.
        variants = variations.variation_specs(original, trait)[1:]
        baseline = pinned or original
        trial = original
        while True:
            choices = [
                (str(i), describe(module, spec)[trait], "Showing" if trial == spec else "")
                for i, spec in enumerate(variants)
            ]
            if trial != original:
                choices.append(("keep", "Keep this change", "Back cancels all previews"))
            title = f"{variations.TRAIT_LABELS[trait]} · Started with {describe(module, original)[trait]}"
            if pinned or trial != original:
                title += f" · A: {summary(module, baseline)} · B: {summary(module, trial)}"
            try:
                selected = choose(
                    title, choices, allow_back=True, always_show=("keep",),
                    focus=next((str(i) for i, spec in enumerate(variants)
                                if spec == trial), None),
                )
            except (KeyboardInterrupt, EOFError):
                selected = None
            if selected in (None, back):
                if trial != original:
                    display(original, pinned)
                return original if selected == back else None
            if selected == "keep":
                return trial
            candidate = variants[int(selected)]
            if candidate != trial:
                display(candidate, baseline)
                trial = candidate

    current = initial or DesignSpec(**module.resolve_design("d6", {}))
    pinned = None
    history = []
    future = []
    refresh = True
    while True:
        if refresh:
            try:
                display(current, pinned)
            except Exception as error:
                print(f"Preview unavailable ({error}). Check the OCP viewer on port 3939.")
                if choose("Viewer", (("retry", "Try again", ""),), allow_back=False) is None:
                    return
                continue
            refresh = False
        if pinned:
            print("A · Pinned:", summary(module, pinned))
        print("B · Current:" if pinned else "Current:", summary(module, current))
        labels = describe(module, current)
        available = variations.available_traits(current)
        options = [(key, variations.TRAIT_LABELS[key], labels[key])
                   for key in available]
        if len(options) < len(labels):
            locked = [variations.TRAIT_LABELS[key] for key in labels
                      if key not in available]
            print("Fixed for this body:", ", ".join(locked))
        options.extend([
            ("preset", "Pick a shape", "Replace body traits, keep marks"),
            ("surprise", "Surprise me", "Change one thing"),
            ("compare", "Stop comparing" if pinned else "Pin for comparison",
             "Keep working on B" if pinned else "Keep A while changing B"),
        ])
        if pinned and pinned != current:
            options.append(("restore", "Use A", "Copy the pinned die to B"))
        if history:
            options.append(("undo", "Undo", summary(module, history[-1])))
        if future:
            options.append(("redo", "Redo", summary(module, future[-1])))
        options.append(("save", "Save favorite", "Replace saved die" if favorite.exists() else ""))
        if favorite.exists():
            options.append(("load", "Open favorite", ""))
        options.append(("export", "Make print files", "Current die only"))
        action = choose("What would you like to do?", options, allow_back=False)
        if action is None:
            return
        candidate, reference = current, pinned
        try:
            if action == "save":
                if favorite.exists():
                    decision = choose(
                        "Replace your saved favorite?",
                        (("cancel", "Keep saved favorite", ""),
                         ("replace", "Replace it with", summary(module, current))),
                        allow_back=True,
                    )
                    if decision is None:
                        return
                    if decision != "replace":
                        continue
                save_favorite(favorite, current)
                print("Saved", favorite)
                continue
            if action == "export":
                handoff(module, current.body, current.number_style, current.intensity,
                        size=current.size, prepared=shape(current))
                continue
            if action == "preset":
                body = choose("Pick a shape", module.body_options(), allow_back=True)
                if body is None:
                    return
                if body == back:
                    continue
                candidate = DesignSpec(**module.resolve_design("d6", {
                    **current.as_dict(), "body": body,
                }))
            elif action == "load":
                candidate = load_favorite(module, favorite)
            elif action == "compare":
                reference = None if pinned else current
            elif action == "restore":
                candidate = pinned
            elif action == "undo":
                candidate = history[-1]
            elif action == "redo":
                candidate = future[-1]
            elif action == "surprise":
                candidate = variations.surprise(current)
            else:
                candidate = try_trait(current, pinned, action)
                if candidate is None:
                    return
            if (candidate, reference) == (current, pinned):
                continue
            if not (action in available and pinned is not None):
                display(candidate, reference)
        except EOFError:
            return
        except Exception as error:
            print(f"Could not complete {action}: {error}. Current selection kept.")
            refresh = True
            continue
        if action == "undo":
            history.pop()
            future.append(current)
        elif candidate != current:
            history.append(current)
            if action == "redo":
                future.pop()
            else:
                future.clear()
        current, pinned = candidate, reference
