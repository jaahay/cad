"""Explore valid designs, retain discoveries and display the finished die."""
from contextlib import contextmanager
from functools import lru_cache
import json
import os
import warnings
from dataclasses import replace
from cad_workspace.viewer import deliver_scene
from pathlib import Path

import cadquery as cq

from tactile_dice.assessment import screen_die, design_notes
from tactile_dice.blueprints.d6 import variations
from tactile_dice.blueprints.d6.body import public_body_specs, resolve_body_spec
from tactile_dice.blueprints.d6.design import DesignSpec


def selection_options(module, spec):
    body = resolve_body_spec(spec.body)
    return {
        trait: options[key]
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


def describe(module, spec):
    return {key: label for key, (label, _) in selection_options(module, spec).items()}


def summary(module, spec):
    body = resolve_body_spec(spec.body)
    return " · ".join(label for key, label in describe(module, spec).items()
                      if getattr(body, key, None) != "plain")


def compatible_edits(module, spec, trait):
    """One closest valid body per alternative, with every side effect disclosed."""
    body = resolve_body_spec(spec.body)
    best = {}
    for other in public_body_specs():
        value = getattr(other, trait)
        if value == getattr(body, trait):
            continue
        changes = [key for key in variations.BODY_TRAITS if key != trait
                   and getattr(body, key) != getattr(other, key)]
        if value not in best or len(changes) < len(best[value][1]):
            best[value] = (other, changes)
    for other, changes in best.values():
        candidate = replace(spec, body=other.slug)
        labels = describe(module, candidate)
        detail = ", ".join(f"{variations.TRAIT_LABELS[key]} → {labels[key]}" for key in changes)
        yield candidate, labels[trait], detail


@contextmanager
def history_lock(path):
    """One explorer per shared history, with an OS-released lock on exit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("Another design session may already be open") from error
        yield


def decode_design(module, item, *, favorite=False):
    keys = {"body", "number_style", "intensity", "size"}
    if favorite and isinstance(item, dict) and "size" not in item:
        item = {**item, "size": "24"}
    if (not isinstance(item, dict) or set(item) != keys
            or any(not isinstance(value, str) for value in item.values())):
        raise ValueError("Invalid saved design")
    return DesignSpec(**module.resolve_design("d6", item))


class History:
    """Unique designs in discovery order; navigation never deletes later designs."""
    def __init__(self, module, path):
        self.module = module
        self.path = path
        self.designs = []
        self.index = -1
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if (not isinstance(data, dict) or set(data) != {"designs", "current"}
                    or not isinstance(data["designs"], list)
                    or type(data["current"]) is not int
                    or not 0 <= data["current"] < len(data["designs"])):
                raise ValueError("Invalid design history")
            self.designs = [decode_design(module, item) for item in data["designs"]]
            self.index = data["current"]
            if len(set(self.designs)) != len(self.designs):
                raise ValueError("Duplicate saved designs")
        else:
            old = path.with_name("favorite.json")
            if old.exists():
                try:
                    data = json.loads(old.read_text(encoding="utf-8"))
                    self.designs.append(decode_design(module, data, favorite=True))
                    self.index = 0
                except (ValueError, TypeError, OSError):
                    print("Could not import the previous favorite. Its file is unchanged.")

    def visit(self, spec):
        designs = list(self.designs)
        if spec not in designs:
            designs.append(spec)
        index = designs.index(spec)
        if self.path.exists() and designs == self.designs and index == self.index:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        pending = self.path.with_suffix(".tmp")
        pending.write_text(json.dumps({
            "designs": [design.as_dict() for design in designs], "current": index,
        }, indent=2), encoding="utf-8")
        pending.replace(self.path)
        self.designs, self.index = designs, index


def explore(module, choose, handoff, *, back, history_path=None, show=None,
            status=None, initial=None):
    path = history_path or Path.home() / ".tactile-dice" / "history.json"
    try:
        with history_lock(path):
            return _explore(module, choose, handoff, back=back, path=path, show=show, status=status, initial=initial)
    except (ValueError, OSError) as error:
        print(f"Cannot open design session ({error}). Existing history preserved.")
        return 1


def _explore(module, choose, handoff, *, back, path, show, status, initial):
    from ocp_vscode import Camera, Render
    if show is None:
        from ocp_vscode import show
    if status is None:
        from ocp_vscode import send_command
        status = lambda: send_command("status", port=3939)
    try:
        history = History(module, path)
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(f"Cannot open design history ({error}). Existing file preserved.")
        return 1

    @lru_cache(maxsize=4)
    def shape(spec):
        print("Building", summary(module, spec), flush=True)
        die, groups = module.build_preview_spec(spec)
        screen = screen_die(die, int(spec.size))
        screen["quality_notes"].extend(design_notes(spec))
        return die, groups, screen

    def assembly(spec, label, offset):
        die, groups, screen = shape(spec)
        model = cq.Assembly(name=label)
        for name, group, color in groups:
            model.add(group.translate((offset, 0, 0)), name=name, color=cq.Color(*(int(color[i:i+2], 16)/255 for i in (1, 3, 5))))
        return model, screen

    def display(spec, pinned, *, reset):
        names, objects, notes = [], [], {}
        gap = (float(spec.size) + float(pinned.size)) / 4 + 2 if pinned else 0
        for design, label, offset in (
            ((pinned, "Reference", -gap), (spec, "Current", gap))
            if pinned else ((spec, "Current", 0),)
        ):
            obj, screen = assembly(design, label, offset)
            objects.append(obj)
            names.append(label)
            for note in screen["quality_notes"]:
                notes.setdefault(note, []).append(label)
        with warnings.catch_warnings():
            # Same-sized edits deliberately preserve the user's angle and zoom.
            warnings.filterwarnings("ignore", message=r"^reset_camera is set to KEEP\.",
                                    category=UserWarning)
            deliver_scene(show, status, objects, names=names, modes=[Render.FACES] * len(objects),
                          axes=False, axes0=False, grid=False, metalness=0.0, roughness=0.65,
                          reset_camera=Camera.RESET if reset else Camera.KEEP, port=3939,
                          progress=None)
        for note, labels in notes.items():
            print(f"  {', '.join(labels) + ': ' if pinned else ''}{note}")

    def commit(spec, reference, *, reset=False):
        display(spec, reference, reset=reset)
        history.visit(spec)

    current = initial or (history.designs[history.index] if history.designs else
                          DesignSpec(**module.resolve_design("d6", {})))
    pinned = None
    while True:
        try:
            commit(current, pinned, reset=True)
            break
        except Exception as error:
            print(f"Preview or history unavailable ({error}). Check the viewer on port 3939.")
            if choose("Viewer", (("retry", "Try again", ""),), allow_back=False) is None:
                return 1

    print("Preview shows the finished die. Export adds a print-ready copy with a removable rail.")
    while True:
        labels = describe(module, current)
        reference_labels = describe(module, pinned) if pinned else None
        print(f"Design {history.index + 1} of {len(history.designs)}")
        if pinned:
            print(f"{'Characteristic':<20} {'Reference':<24} Current")
            for key, label in labels.items():
                old = reference_labels[key]
                print(f"{variations.TRAIT_LABELS[key]:<20} {old:<24} {label}"
                      f"{' *' if old != label else ''}")
        available = variations.available_traits(current)
        options = []
        linked = {}
        for key, label in labels.items():
            detail = "" if label == "Plain" else label
            if key not in available:
                edits = tuple(compatible_edits(module, current, key))
                if not edits:
                    continue
                linked[key] = edits
                hint = f"Try {edits[0][2]}"
                detail = f"{detail}  ({hint})" if detail else hint
            options.append((key, variations.TRAIT_LABELS[key], detail))
        options.extend([
            ("new", "New design", "Start with defaults"),
            ("preset", "Pick a shape", "Replace body traits, keep markings"),
            ("surprise", "Surprise me", "Generate a new design"),
            ("history", "History", "Browse all discovered designs"),
        ])
        if history.index > 0:
            options.append(("previous", "Previous design", ""))
        if history.index + 1 < len(history.designs):
            options.append(("next", "Next design", ""))
        options.append(("reference", "Replace reference" if pinned else "Set reference", ""))
        if pinned:
            options.extend([("clear", "Clear reference", ""), ("restore", "Restore reference", "")])
        options.append(("export", "Export print files", "Current die only"))
        action = choose("Design options", options, allow_back=False)
        if action is None:
            return
        candidate, reference = current, pinned
        try:
            if action == "export":
                die, _, screen = shape(current)
                handoff(module, current.body, current.number_style, current.intensity,
                        size=current.size, prepared=(die, screen))
                continue
            if action == "new":
                candidate = DesignSpec(**module.resolve_design("d6", {}))
            elif action == "preset":
                body = choose("Pick a shape", module.body_options(), allow_back=True)
                if body is None:
                    return
                if body == back:
                    continue
                candidate = DesignSpec(**module.resolve_design("d6", {
                    **current.as_dict(), "body": body}))
            elif action == "surprise":
                candidate = variations.surprise(current)
            elif action == "history":
                rows = [(str(i), summary(module, spec),
                         f"Design {i+1}" + (" · Current" if i == history.index else ""))
                        for i, spec in reversed(list(enumerate(history.designs)))]
                selected = choose("History", tuple(rows), allow_back=True)
                if selected is None:
                    return
                if selected == back:
                    continue
                candidate = history.designs[int(selected)]
            elif action in ("previous", "next"):
                candidate = history.designs[history.index + (-1 if action == "previous" else 1)]
            elif action == "reference":
                reference = current
            elif action == "clear":
                reference = None
            elif action == "restore":
                candidate = pinned
            elif action in linked:
                edits = linked[action]
                rows = tuple((str(i), label, detail)
                             for i, (_, label, detail) in enumerate(edits))
                selected = choose(f"{variations.TRAIT_LABELS[action]} (also applies the changes shown)",
                                  rows, allow_back=True)
                if selected is None:
                    return
                if selected == back:
                    continue
                candidate = edits[int(selected)][0]
            else:
                # Include the current selection for stable, ascending size numbering.
                variants = variations.variation_specs(current, action)
                if action == "size":
                    variants = tuple(sorted(variants, key=lambda spec: int(spec.size)))
                choices = []
                for i, spec in enumerate(variants):
                    label, description = selection_options(module, spec)[action]
                    if spec == current:
                        description += " · Current"
                    choices.append((str(i), label, description))
                choices.append(("surprise", "Surprise me", "Randomize this characteristic"))
                selected = choose(variations.TRAIT_LABELS[action], tuple(choices), allow_back=True,
                                  always_show=("surprise",))
                if selected is None:
                    return
                if selected == back:
                    continue
                candidate = (variations.surprise(current, trait=action)
                             if selected == "surprise" else variants[int(selected)])
            if (candidate, reference) == (current, pinned) and action != "new":
                continue
            commit(candidate, reference, reset=(action == "new" or
                   candidate.size != current.size or reference != pinned))
        except (EOFError, KeyboardInterrupt):
            return
        except Exception as error:
            print(f"Could not complete {action}: {error}. Current selection kept.")
            try:
                display(current, pinned, reset=True)
            except Exception:
                print("Could not restore the viewer. Check the connection.")
            continue
        current, pinned = candidate, reference
