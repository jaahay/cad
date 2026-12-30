"""Prepare printable CAD sheets for the Tactile Dice menus."""
from pathlib import Path
from . import project
from .print_drawings import drawing, groups
from .portrait import render
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.utils import ImageReader
from .explorer import describe
from .blueprints.d6.variations import TRAIT_LABELS
import tomllib
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit

ROOT = Path(__file__).resolve().parents[2] / "workshop"
INK = "#203D3B"
W, H = 792, 612


def book(path):
    pdf = Canvas(str(path), pagesize=(W, H), invariant=True)
    pdf.setTitle(path.stem.replace("-", " "))
    return pdf


def label(pdf, x, y, text, size=11, font="Helvetica", color=INK):
    pdf.setFillColor(HexColor(color))
    pdf.setFont(font, size)
    pdf.drawString(x, y, text)


def header(pdf, page, section):
    label(pdf, 34, 572, "T H E   L I T T L E   D I C E   W O R K S H O P", 10, "Helvetica-Bold")
    pdf.setFillColor(HexColor(INK))
    pdf.drawRightString(758, 572, f"{section}    /    {page:02}")
    pdf.setStrokeColor(HexColor("#B8C7BC"))
    pdf.setLineWidth(.65)
    pdf.line(34, 560, 758, 560)


def symbol(pdf, lines, x, y, width):
    xs, ys = zip(*(pt for line in lines for pt in line))
    scale = width / max(max(xs)-min(xs), max(ys)-min(ys))
    cx, cy = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
    path = pdf.beginPath()
    for line in lines:
        for j, (u, v) in enumerate(line):
            draw = path.lineTo if j else path.moveTo
            draw(x+(u-cx)*scale, y+(v-cy)*scale)
    pdf.setStrokeColor(HexColor("#24777C"))
    pdf.setLineWidth(1.5)
    pdf.drawPath(path)


def picture(pdf, surfaces, x, y, width, direction=(1, 1.45, 1.25)):
    image = render(surfaces, pixels=width*3, direction=direction)
    pdf.drawImage(ImageReader(image), x-width/2, y-width/2, width, width)


def pages():
    with (ROOT / "book.toml").open("rb") as source:
        return tomllib.load(source)["page"]


def recipe(entry):
    choices = {k: v for k, v in entry.items() if k not in ("name", "caption", "numbers")}
    choices["number_style"] = entry["numbers"]
    return project.DesignSpec(**project.resolve_design("d6", choices))


def portraits(path, selected, current=None):
    pdf = book(path)
    for page, spread in enumerate(selected, 1):
        header(pdf, page, "CAD PORTRAITS")
        title = spread["title"]
        if current is not None:
            pdf.setTitle(title)
        size = min(32, 724 / stringWidth(title, "Times-Bold", 1))
        label(pdf, 34, 514, title, size, "Times-Bold")
        single = len(spread["designs"]) == 1
        for i, entry in enumerate(spread["designs"]):
            x = 34 + i * 246
            if current is None:
                spec = recipe(entry)
                print("Drawing", entry["name"], flush=True)
                _, surfaces = project.build_preview_spec(spec)
            else:
                spec, surfaces = current
            picture(pdf, surfaces, 535 if single else x+111,
                    292 if single else 372, 390 if single else 213)
            y = 438 if single else 246
            label(pdf, x, y, entry["name"], 20, "Times-Bold", "#A34030")
            lines = caption_lines(entry["caption"], 274 if single else 221)
            for j, line in enumerate(lines):
                label(pdf, x, y-21-16*j, line, 13, "Times-Italic")
            y -= 16 * max(0, len(lines)-2)
            for key, value in describe(project, spec).items():
                y -= 15
                label(pdf, x, y-43, TRAIT_LABELS[key], 9)
                label(pdf, x+94, y-43, value, 10, "Helvetica-Bold")
        pdf.showPage()
    pdf.save()


def reference_sheets(path, trait_filter=None):
    pdf = book(path)
    page = 0
    for title, trait, choices, hint in groups():
        if trait_filter and trait != trait_filter:
            continue
        items = list(choices.items())
        for start in range(0, len(items), 15):
            page += 1
            header(pdf, page, "CAD REFERENCE")
            label(pdf, 34, 519, title, 28, "Times-Bold")
            label(pdf, 35, 496, hint, 12)
            print("Drawing", title, start + 1, flush=True)
            for index, (key, (name, _)) in enumerate(items[start:start+15]):
                x, y = 106 + index%5*145, 419 - index//5*140
                sample = drawing(trait, key)
                if trait == "numbers":
                    symbol(pdf, sample, x, y, 58)
                elif trait == "texture":
                    picture(pdf, sample, x, y, 100, (0, 0, 1))
                else:
                    picture(pdf, sample, x, y, 96, (1, -1.5, 1.3))
                pdf.setFont("Helvetica-Bold", 10)
                pdf.drawCentredString(x, y-65, name)
            if trait == "corner":
                pdf.showPage()
                page += 1
                header(pdf, page, "SIZE REFERENCE")
                label(pdf, 35, 494, "How big?", 22, "Times-Bold")
                label(pdf, 35, 461, "Print at actual size (100%). Measure a square before comparing widths.", 12)
                for i, mm in enumerate((16, 20, 24)):
                    width = mm * 72 / 25.4
                    x = 182+i*214
                    pdf.rect(x-width/2, 280, width, width, fill=1)
                    pdf.drawCentredString(x, 254, f"{mm} mm")
            pdf.showPage()
    pdf.save()


def show_pdf(path):
    """Open the local PDF for review. Leave printer selection to the reader."""
    import os
    import webbrowser

    print(f"PDF saved to {path}")
    print("Choose Print in your PDF viewer. For size comparisons use Actual size.")
    try:
        if os.name == "nt":
            os.startfile(str(path))
        else:
            webbrowser.open(path.resolve().as_uri())
    except OSError:
        print("Open the saved file in your PDF viewer.")


def caption_lines(text, width):
    """Split unusually long words as well as ordinary prose."""
    words = []
    for word in text.split():
        part = ""
        for char in word:
            if stringWidth(part + char, "Times-Italic", 13) > width:
                words.append(part)
                part = ""
            part += char
        words.append(part)
    return simpleSplit(" ".join(words), "Times-Italic", 13, width)


def print_details():
    values = {}
    for field, prompt, limit in (("name", "Design name", 40), ("description", "Short description", 160)):
        while True:
            value = input(f"{prompt} (Enter to skip, /back to cancel): ").strip()
            if value.lower() == "/back":
                return None
            if len(value) <= limit:
                values[field] = value
                break
            print(f"Please use up to {limit} characters.")
    return values


def print_current(folder, spec, surfaces, *, name="", description=""):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{spec.slug}.pdf"
    spread = {"title": name or "My little die", "designs": [
        {"name": "My choices", "caption": description}]}
    portraits(path, [spread], current=(spec, surfaces))
    show_pdf(path)


def workshop(folder, choose, back):
    spreads = pages()
    options = [(str(i), item["title"], "One page · three designs")
               for i, item in enumerate(spreads)]
    options += [("all", "Inspiration book", "All portrait pages"),
                ("choices", "Pick and choose", "CAD selection sheets"),
                ("one", "One design", "Choose a single portrait")]
    while True:
        answer = choose("Print on paper", options, allow_back=True)
        if answer is None:
            return "quit"
        if answer == back:
            return "back"
        folder.mkdir(parents=True, exist_ok=True)
        if answer == "choices":
            rows = [(key, title, "One category") for title, key, _, _ in groups()]
            rows.append(("all", "All categories", "All selection sheets"))
            trait = choose("Choose sheets", rows, allow_back=True)
            if trait is None:
                return "quit"
            if trait == back:
                continue
            path = folder / f"Pick-Your-Die-{trait}.pdf"
            reference_sheets(path, None if trait == "all" else trait)
            show_pdf(path)
            return "back"
        if answer == "one":
            entries = [(page["title"], item) for page in spreads for item in page["designs"]]
            rows = [(str(i), item["name"], title) for i, (title, item) in enumerate(entries)]
            choice = choose("Choose a design", rows, allow_back=True)
            if choice is None:
                return "quit"
            if choice == back:
                continue
            title, item = entries[int(choice)]
            selected = [{"title": title, "designs": [item]}]
            name = item["name"]
        elif answer == "all":
            selected = spreads
            name = "The Little Dice Workshop"
        else:
            selected = [spreads[int(answer)]]
            name = selected[0]["title"]
        path = folder / (name.replace(" ", "-") + ".pdf")
        portraits(path, selected)
        show_pdf(path)
        return "back"
