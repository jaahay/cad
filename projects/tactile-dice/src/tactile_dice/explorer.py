"""Explore valid designs, retain discoveries and display the finished die."""
from contextlib import contextmanager
from functools import lru_cache
import json
import os
import warnings
from dataclasses import replace
from cad_workspace.viewer import deliver_scene
from pathlib import Path

from tactile_dice.assessment import screen_die, design_notes
from tactile_dice.blueprints.d6 import variations
from tactile_dice.blueprints.d6.body import public_body_specs, resolve_body_spec, validate_body_spec
from tactile_dice.blueprints.d6.design import DesignSpec
from tactile_dice.blueprints.d6.texture import TextureFitError


def selection_options(module, spec):
    body = resolve_body_spec(spec.body)
    return {
        trait: options[key]
        for trait, options, key in (
            ("size", module.SIZE_OPTIONS, spec.size),
            ("base", module.BASE_OPTIONS, body.base),
            ("edge", module.EDGE_OPTIONS, body.edge),
            ("corner", module.CORNER_OPTIONS, body.corner),
            ("face", module.FACE_OPTIONS, body.face),
            ("numbers", module.MARK_OPTIONS, spec.number_style),
            ("intensity", module.INTENSITY_OPTIONS, spec.intensity),
            ("texture", module.TEXTURE_OPTIONS, body.texture),
            ("coverage", module.COVERAGE_OPTIONS, body.coverage),
            ("strength", module.STRENGTH_OPTIONS, body.strength),
        )
        if body.texture != "plain" or trait not in variations.FINISH_OPTIONS
    }


def describe(module, spec):
    return {key: label for key, (label, _) in selection_options(module, spec).items()}


def summary(module, spec):
    return " · ".join(describe(module, spec).values())


def aligned_summaries(module, designs):
    rows = [describe(module, spec) for spec in designs]
    widths = {}
    for row in rows:
        for key, value in row.items():
            widths[key] = max(widths.get(key, 0), len(value))
    return [" · ".join(value.ljust(widths[key]) for key, value in row.items()).rstrip()
            for row in rows]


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
        candidate = replace(spec, body=other.with_finish_of(body).slug)
        labels = describe(module, candidate)
        detail = ", ".join(f"{variations.TRAIT_LABELS[key]} → {labels[key]}" for key in changes)
        yield candidate, detail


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

    def display(spec, pinned, *, reset):
        names, objects, colors, notes = [], [], [], {}
        gap = (float(spec.size) + float(pinned.size)) / 4 + 2 if pinned else 0
        for design, label, offset in (
            ((pinned, "Reference", -gap), (spec, "Current", gap))
            if pinned else ((spec, "Current", 0),)
        ):
            # Set face-only rendering on each group directly. Nested assembly
            # children can otherwise inherit the viewer's edge display.
            _, groups, screen = shape(design)
            for name, group, color in groups:
                objects.append(group.translate((offset, 0, 0)))
                names.append(f"{label} {name}")
                colors.append(color)
            for note in screen["quality_notes"]:
                notes.setdefault(note, []).append(label)
        with warnings.catch_warnings():
            # Same-sized edits deliberately preserve the user's angle and zoom.
            warnings.filterwarnings("ignore", message=r"^reset_camera is set to KEEP\.",
                                    category=UserWarning)
            deliver_scene(show, status, objects, names=names, colors=colors,
                          modes=[Render.FACES] * len(objects),
                          axes=False, axes0=False, grid=False, metalness=0.0, roughness=0.65,
                          reset_camera=Camera.RESET if reset else Camera.KEEP, port=3939)
        print()
        for note, labels in notes.items():
            print(f"  {', '.join(labels) + ': ' if pinned else ''}{note}")

    def pick(spec, key, prefix="", back_label="go back", back_steps=0):
        if key in variations.BODY_TRAITS:
            edits = [(spec, ""), *compatible_edits(module, spec, key)]
            edits.sort(key=lambda item: bool(item[1]))
        elif key == "numbers":
            edits = [(replace(spec, number_style=style), "") for style in module.MARK_OPTIONS]
        else:
            edits = [(item, "") for item in variations.variation_specs(spec, key)]
            if key == "size":
                edits.sort(key=lambda item: int(item[0].size))
        rows = []
        default = None
        for i, (item, changes) in enumerate(edits):
            label, description = selection_options(module, item)[key]
            if item == spec:
                default = str(i)
                description = f"Keep current · {description}"
            if changes:
                description += f"  Also changes {changes}"
            rows.append((str(i), label, description))
        if prefix:
            rows.append(("finish", "Finish now", "Keep remaining settings"))
        elif any(not changes for _, changes in edits[1:]) or key not in variations.BODY_TRAITS:
            rows.append(("surprise", "Surprise me", "Change only this setting"))
        while True:
            selected = choose(prefix + variations.TRAIT_LABELS[key], tuple(rows),
                              allow_back=True, always_show=("surprise", "finish"),
                              back_label=back_label, back_steps=back_steps,
                              default=default if prefix else None)
            if selected in (None, back, "finish"):
                return selected
            if prefix and selected.startswith(back):
                return int(selected[len(back):])
            if selected == "surprise":
                return variations.surprise(spec, trait=key)
            item, changes = edits[int(selected)]
            if changes:
                requested = getattr(resolve_body_spec(item.body), key)
                try:
                    validate_body_spec(replace(resolve_body_spec(spec.body), **{key: requested}), public=True)
                except ValueError as reason:
                    print(reason)
                print(f"To use {describe(module, item)[key]}, also change {changes}.")
                current_row, next_row = aligned_summaries(module, (spec, item))
                print(f"Current  {current_row}")
                print(f"Next     {next_row}")
                answer = choose("Apply together", (("apply", "Apply changes", ""),),
                                allow_back=True)
                if answer is None:
                    return None
                if answer == back:
                    continue
            return item

    plain = DesignSpec(**module.resolve_design("d6", {"base": "balanced"}))

    def preview_choice(candidate, reference, *, reset):
        try:
            display(candidate, reference, reset=reset)
        except TextureFitError as error:
            print(error)
            answer = choose("Texture coverage", (("border", "Use border", "Keep the markings"),),
                            allow_back=True)
            if answer in (None, back):
                return answer
            body = replace(resolve_body_spec(candidate.body), coverage="border")
            candidate = replace(candidate, body=body.slug)
            display(candidate, reference, reset=reset)
        return candidate

    completed_steps = []

    def back_hint(previous):
        if not previous:
            return "leave the builder"
        key, _ = previous[-1]
        return f"redo {variations.TRAIT_LABELS[key]}"

    def guided(reference, *, resume_from=None, count=1):
        previous = completed_steps.copy() if resume_from is not None else []
        draft = plain
        if resume_from is not None:
            draft = previous[-count][1]
            del previous[-count:]
        display(draft, reference, reset=resume_from is None or resume_from.size != draft.size)
        while len(previous) < len(steps := tuple(selection_options(module, draft))):
            index = len(previous)
            result = pick(draft, steps[index], f"Step {index + 1} of {len(steps)} · ",
                          back_hint(previous), back_steps=index)
            if result is None:
                return None, []
            if result == "finish":
                break
            if result == back or isinstance(result, int):
                if not previous:
                    return back, []
                count = 1 if result == back else result
                _, result = previous[-count]
                del previous[-count:]
                if result != draft:
                    display(result, reference, reset=result.size != draft.size)
            else:
                if result != draft:
                    result = preview_choice(result, reference, reset=result.size != draft.size)
                    if result is None:
                        return None, []
                    if result == back:
                        continue
                previous.append((steps[index], draft))
            draft = result
        return draft, previous

    def select_design(*, startup):
        rows = [("new", "New design", "Build step by step")] if startup else []
        marker = "Last viewed" if startup else "Current"
        descriptions = aligned_summaries(module, history.designs)
        for i in reversed(range(len(history.designs))):
            label = f"Design {i + 1}"
            if i == history.index:
                label += f" · {marker}"
            rows.append((str(i), label, descriptions[i]))
        return choose("Start designing" if startup else "History", tuple(rows),
                      allow_back=True, always_show=("new",))

    current = initial
    pinned = None
    while True:
        try:
            if current is None:
                selection = select_design(startup=True) if history.designs else "new"
                if selection in (None, back):
                    return
                if selection == "new":
                    current, completed_steps = guided(None)
                    if current is None:
                        return
                    if current == back:
                        if not history.designs:
                            return
                        current = None
                        continue
                else:
                    current = preview_choice(history.designs[int(selection)], pinned, reset=True)
            else:
                current = preview_choice(current, pinned, reset=True)
            if current is None:
                return
            if current == back:
                current = None
                continue
            history.visit(current)
            break
        except (EOFError, KeyboardInterrupt):
            return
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
            rows = [("Characteristic", "Reference", "Current")]
            for key in dict.fromkeys((*labels, *reference_labels)):
                label = labels.get(key, "—")
                old = reference_labels.get(key, "—")
                rows.append((variations.TRAIT_LABELS[key], old, label + (" *" if old != label else "")))
            key_width = max(len(row[0]) for row in rows)
            ref_width = max(len(row[1]) for row in rows)
            for name, old, value in rows:
                print(f"{name:<{key_width}}  {old:<{ref_width}}  {value}")
        options = [(key, variations.TRAIT_LABELS[key], label)
                   for key, label in labels.items()]
        options.extend([
            ("new", "New design", "Build step by step"),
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
        options.append(("paper", "Print this design", "Paper PDF"))
        action = choose("Design options", options, allow_back=bool(completed_steps),
                        back_label=back_hint(completed_steps), back_steps=len(completed_steps))
        if action is None:
            return
        candidate, reference = current, pinned
        next_steps = completed_steps
        try:
            if action == "paper":
                from cad_workspace.export import repo_root
                from .printing import print_current, print_details
                details = print_details()
                if details is not None:
                    folder = repo_root() / "build" / "tactile-dice" / "workshop"
                    print_current(folder, current, shape(current)[1], **details)
                continue
            if action == "export":
                die, _, screen = shape(current)
                handoff(module, current.body, current.number_style, current.intensity,
                        size=current.size, prepared=(die, screen))
                continue
            if action == "new" or action.startswith(back):
                candidate, next_steps = guided(
                    pinned, resume_from=None if action == "new" else current,
                    count=int(action[len(back):]) if action.startswith(back) and action != back else 1,
                )
                if candidate is None:
                    return
                if candidate == back:
                    display(current, pinned, reset=True)
                    continue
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
                selected = select_design(startup=False)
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
            else:
                candidate = pick(current, action)
                if candidate is None:
                    return
                if candidate == back:
                    continue
            if action not in ("new", back):
                if (candidate, reference) == (current, pinned):
                    continue
                candidate = preview_choice(candidate, reference,
                                           reset=candidate.size != current.size or reference != pinned)
                if candidate is None:
                    return
                if candidate == back:
                    continue
            history.visit(candidate)
        except (EOFError, KeyboardInterrupt):
            return
        except Exception as error:
            print(f"Could not complete {action}: {error}. Current selection kept.")
            try:
                display(current, pinned, reset=True)
            except Exception:
                print("Could not restore the viewer. Check the connection.")
            continue
        if action not in ("new", back) and candidate != current:
            next_steps = []
        current, pinned, completed_steps = candidate, reference, next_steps
