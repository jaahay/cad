"""Explore valid designs, retain discoveries and display the finished die."""
from contextlib import contextmanager
from functools import lru_cache
import json
import os
import warnings
from dataclasses import replace
from cad_workspace.viewer import deliver_scene
from pathlib import Path

from tactile_dice.preview import colors as view_colors, FOCUS
from tactile_dice.assessment import screen_die, design_notes
from tactile_dice.blueprints.d6 import variations
from tactile_dice.blueprints.d6.body import closest_bodies, resolve_body_spec, validate_body_spec
from tactile_dice.blueprints.d6.design import DesignSpec
from tactile_dice.blueprints.d6.texture import TextureFitError


QUESTIONS = {
    "size": "How big would you like your die?",
    "base": "What shape would you like?",
    "edge": "How should the edges feel?",
    "corner": "What would you like on the corners?",
    "face": "Would you like a frame around the numbers?",
    "numbers": "What would you like to count on each face?",
    "intensity": "How deep should the numbers be?",
    "texture": "Would you like a pattern you can feel?",
    "coverage": "Where should the pattern go?",
    "strength": "How deep should the pattern be?",
}


def menu_label(key, label):
    # The settings menu already names the part. History needs the full name.
    return "Smooth" if key in ("edge", "corner", "face") and label.startswith("Smooth ") else label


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
    for other in closest_bodies(body, trait):
        changes = [key for key in variations.BODY_TRAITS if key != trait
                   and getattr(body, key) != getattr(other, key)]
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

    view = "illustrated"
    highlighted = None

    def display(spec, pinned, *, reset, active=None):
        nonlocal highlighted
        names, objects, colors, notes = [], [], [], {}
        gap = (float(spec.size) + float(pinned.size)) / 4 + 2 if pinned else 0
        for design, label, offset in (
            ((pinned, "Reference", -gap), (spec, "Current", gap))
            if pinned else ((spec, "Current", 0),)
        ):
            # Set face-only rendering on each group directly. Nested assembly
            # children can otherwise inherit the viewer's edge display.
            _, groups, screen = shape(design)
            focus = active if label == "Current" else None
            for name, group, color in view_colors(groups, view, focus):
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
        highlighted = active if view == "illustrated" and any(
            name == FOCUS.get(active) for name, _, _ in groups) else None
        print()
        for note, labels in notes.items():
            print(f"  {', '.join(labels) + ': ' if pinned else ''}{note}")

    def change_view(spec, reference, active=None):
        nonlocal view
        selected = choose("View", (
            ("illustrated", "Illustrated", "Show each detail in colour"),
            ("natural", "Natural", "Colour just the numbers"),
            ("single", "Single colour", "See the whole die in ivory"),
        ), allow_back=True)
        if selected not in (None, back) and (selected != view or highlighted):
            old = view
            view = selected
            try:
                display(spec, reference, reset=False, active=active)
            except Exception as error:
                view = old
                print(f"Could not switch views. Keeping the previous view. {error}")
        return selected

    def step_menu(spec, active=None):
        return tuple((key, variations.TRAIT_LABELS[key],
                      menu_label(key, label) + (" · Current step" if key == active else ""))
                     for key, label in describe(module, spec).items())

    def compare(before, after):
        current_row, next_row = aligned_summaries(module, (before, after))
        print(f"Current  {current_row}")
        print(f"Next     {next_row}")

    def pick(spec, key, reference, prefix="", back_label="go back"):
        if (view == "illustrated" and key in FOCUS and FOCUS.get(highlighted) != FOCUS[key]
                and any(name == FOCUS[key] for name, _, _ in shape(spec)[1])):
            display(spec, reference, reset=False, active=key)
        if key in variations.BODY_TRAITS:
            edits = [(spec, ""), *compatible_edits(module, spec, key)]
            if key == "texture":
                # Keep the same numbers across pages even when revisiting a texture.
                order = {name: i for i, name in enumerate(module.TEXTURE_OPTIONS)}
                edits.sort(key=lambda item: order[resolve_body_spec(item[0].body).texture])
            else:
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
        elif any(not changes and item != spec for item, changes in edits):
            rows.append(("surprise", "Surprise me", "Change only this setting"))
        while True:
            title = prefix + variations.TRAIT_LABELS[key]
            if prefix:
                title += "\n" + QUESTIONS[key]
            selected = choose(title, tuple(rows),
                              allow_back=True, always_show=("surprise", "finish"),
                              back_label=back_label, steps=step_menu(spec, key) if prefix else (),
                              focus=default if key == "texture" else None,
                              default=default if prefix else None,
                              on_view=lambda: change_view(spec, reference, key))
            if selected in (None, back, "finish"):
                return selected
            if selected.startswith("goto:"):
                return selected
            if selected == "surprise":
                return variations.surprise(spec, trait=key)
            item, changes = edits[int(selected)]
            if changes:
                # Explain each extra change by trying to keep that setting.
                old, proposed = map(resolve_body_spec, (spec.body, item.body))
                reasons = []
                linked = [trait for trait in variations.BODY_TRAITS
                          if trait != key and getattr(old, trait) != getattr(proposed, trait)]
                for trait in linked:
                    restored = replace(proposed, **{trait: getattr(old, trait)})
                    try:
                        validate_body_spec(restored.with_finish_of(old), public=True)
                    except ValueError as reason:
                        reasons.append(str(reason))
                for reason in dict.fromkeys(reasons):
                    print(reason)
                if linked == ["base"]:
                    print(f"We can switch to {describe(module, item)['base']} for this design.")
                else:
                    print(f"These settings would also change: {changes}.")
                compare(spec, item)
                answer = choose("Would you like to make these changes?",
                                (("apply", "Yes, apply changes", ""),),
                                allow_back=True, back_label="keep my settings")
                if answer is None:
                    return None
                if answer == back:
                    continue
            return item

    plain = DesignSpec(**module.resolve_design("d6", {"base": "balanced"}))

    def preview_choice(candidate, reference, *, reset, active=None):
        try:
            display(candidate, reference, reset=reset, active=active)
        except TextureFitError as error:
            print(error)
            print("Putting the texture around the edges leaves room to feel the numbers.")
            body = replace(resolve_body_spec(candidate.body), coverage="border")
            border = replace(candidate, body=body.slug)
            compare(candidate, border)
            answer = choose("Texture placement", (("border", "Around the edges", "Keep the markings"),),
                            allow_back=True)
            if answer in (None, back):
                return answer
            candidate = border
            display(candidate, reference, reset=reset, active=active)
        return candidate

    last_step = None

    def guided(reference, *, resume_from=None, start="size"):
        draft = resume_from or plain
        if resume_from is None:
            display(draft, reference, reset=True)
        index = tuple(selection_options(module, draft)).index(start)
        while index < len(steps := tuple(selection_options(module, draft))):
            key = steps[index]
            hint = f"revisit {variations.TRAIT_LABELS[steps[index-1]]}" if index else "leave the builder"
            result = pick(draft, key, reference, f"Step {index + 1} · ", hint)
            if result is None:
                return None, None
            if result == "finish":
                break
            if result == back:
                if not index:
                    return back, None
                index -= 1
                continue
            if isinstance(result, str) and result.startswith("goto:"):
                index = steps.index(result.removeprefix("goto:"))
                continue
            if result != draft:
                result = preview_choice(result, reference, reset=result.size != draft.size, active=key)
                if result is None:
                    return None, None
                if result == back:
                    continue
                draft = result
            index += 1
        if highlighted:
            display(draft, reference, reset=False)
        return draft, steps[max(index - 1, 0)]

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
                    current, last_step = guided(None)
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

    print("V changes the preview colours. Print files keep the same shape.")
    print("Preview shows the finished die. Export adds a print-ready copy with a removable rail.")
    while True:
        labels = describe(module, current)
        reference_labels = describe(module, pinned) if pinned else None
        print(f"Design {history.index + 1} of {len(history.designs)}")
        if highlighted:
            print(f"Highlighting {variations.TRAIT_LABELS[highlighted]} · V to change view")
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
        options = [(key, variations.TRAIT_LABELS[key], menu_label(key, label))
                   for key, label in labels.items()]
        options.extend([
            ("new", "New design", "Build step by step"),
            ("preset", "Choose a starting design", "Keep size, numbers and number depth"),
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
        action = choose("Design your die", options, allow_back=bool(last_step),
                        back_label=f"revisit {variations.TRAIT_LABELS[last_step]}" if last_step else "go back",
                        steps=step_menu(current), on_view=lambda: change_view(current, pinned))
        if action is None:
            return
        candidate, reference = current, pinned
        next_step = last_step
        building = action in ("new", back) or action.startswith("goto:")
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
            if building:
                if action == "new":
                    candidate, next_step = guided(pinned)
                else:
                    start = last_step if action == back else action.removeprefix("goto:")
                    candidate, next_step = guided(pinned, resume_from=current, start=start)
                if candidate is None:
                    return
                if candidate == back:
                    display(current, pinned, reset=True)
                    continue
            elif action == "preset":
                body = choose("Choose a starting design", module.body_options(), allow_back=True)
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
                candidate = pick(current, action, pinned)
                if candidate is None:
                    return
                if candidate == back or candidate == current:
                    if highlighted:
                        display(current, pinned, reset=False)
                    continue
            if not building:
                if (candidate, reference) == (current, pinned):
                    continue
                candidate = preview_choice(candidate, reference, active=action,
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
        if not building and candidate != current:
            next_step = None
        current, pinned, last_step = candidate, reference, next_step
