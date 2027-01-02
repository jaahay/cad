"""Browse authored recipes without opening a personal design session."""
from random import randrange

from . import explorer, printing
from .blueprints.d6.variations import TRAIT_LABELS


def catalogue(module):
    # Only the text and immutable specs are needed for browsing and search.
    entries = [(page["title"], item, printing.recipe(item))
               for page in printing.pages() for item in page["designs"]]
    rows = []
    terms = {}
    descriptions = [explorer.describe(module, spec) for _, _, spec in entries]
    title_width = max(len(title) for title, _, _ in entries)
    shape_width = max(len(labels["base"]) for labels in descriptions)
    for i, (title, item, _) in enumerate(entries):
        labels = descriptions[i]
        detail = f'{title:<{title_width}} · {labels["base"]:<{shape_width}} · {labels["numbers"]}'
        rows.append((str(i), item["name"], detail))
        terms[str(i)] = " ".join((item["caption"], *labels.values()))
    return entries, rows, terms


def browse(module, choose, handoff, back, folder):
    entries, rows, terms = catalogue(module)
    rows.extend([("surprise", "Surprise me", "Pick a design from the book"),
                 ("paper", "Print on paper", "Pages, complete book and selection sheets")])
    models = explorer.model_cache(module)
    focus = None
    while True:
        key = choose("Inspiration Book · Search by name, collection or detail", rows,
                     allow_back=True, always_show=("surprise", "paper"), focus=focus,
                     search_terms=terms)
        if key is None:
            return "quit"
        if key == back:
            return "back"
        if key == "paper":
            try:
                if printing.workshop(folder, choose, back) == "quit":
                    return "quit"
            except Exception as error:
                print(f"Could not prepare the PDF ({error}).")
            continue
        index = randrange(len(entries)) if key == "surprise" else int(key)
        while True:
            title, item, spec = entries[index]
            focus = str(index)
            print(f'\n{item["name"]} · {title} · {index + 1} of {len(entries)}')
            print(item["caption"])
            labels = explorer.describe(module, spec)
            width = max(len(TRAIT_LABELS[k]) for k in labels)
            for trait, value in labels.items():
                print(f"  {TRAIT_LABELS[trait]:<{width}}  {value}")
            options = [
                ("view", "View in 3D", "Open in OCP CAD Viewer"),
                ("export", "Export print files", "Print-ready STL and editable STEP"),
                ("edit", "Make it my own", "Open a personal copy in Designer"),
                ("portrait", "Print this design", "Paper PDF"),
                ("previous", "Previous design", entries[index - 1][1]["name"]),
                ("next", "Next design", entries[(index + 1) % len(entries)][1]["name"]),
            ]
            action = choose("What would you like to do?", options, allow_back=True,
                            back_label="browse the book")
            if action is None:
                return "quit"
            if action == back:
                break
            if action in ("next", "previous"):
                index = (index + (1 if action == "next" else -1)) % len(entries)
                continue
            if action == "edit":
                result = explorer.explore(module, choose, handoff, back=back, initial=spec,
                                          models=models, origin="the Inspiration Book")
                if result is None:
                    return "quit"
                continue
            try:
                die, groups, screen = models(spec)
            except Exception as error:
                print(f'Could not build {item["name"]} ({error}).')
                continue
            try:
                if action == "view":
                    names, objects, colors = zip(*groups)
                    explorer.show_scene(list(objects), list(names), list(colors))
                    for note in screen["quality_notes"]:
                        print(f"  {note}")
                elif action == "export":
                    handoff(module, spec.body, spec.number_style, spec.intensity,
                            size=spec.size, impression=spec.impression, prepared=(die, screen), name=item["name"])
                elif action == "portrait":
                    printing.print_portrait(folder, title, item, spec, groups)
            except explorer.ViewerError as error:
                print(error, "You can still export print files with E.")
            except Exception as error:
                print(f'Could not complete {action} for {item["name"]} ({error}).')
