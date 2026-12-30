"""Prepare printable CAD sheets for the Tactile Dice menus."""
from pathlib import Path
from . import project
from .print_drawings import drawing, groups, project_lines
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


def picture(pdf, projection, x, y, width):
    lines, guides = projection
    xs, ys = zip(*(pt for line in lines + guides for pt in line))
    scale = width / max(max(xs)-min(xs), max(ys)-min(ys))
    cx, cy = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
    for strokes, color, weight in ((guides, "#94A6A4", .45), (lines, INK, .8)):
        path = pdf.beginPath()
        for line in strokes:
            for j, (u, v) in enumerate(line):
                draw = path.lineTo if j else path.moveTo
                draw(x+(u-cx)*scale, y+(v-cy)*scale)
        pdf.setStrokeColor(HexColor(color))
        pdf.setLineWidth(weight)
        pdf.drawPath(path)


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
        label(pdf, 34, 514, spread["title"], 32, "Times-Bold")
        for i, entry in enumerate(spread["designs"]):
            x = 34 + i * 246
            if current is None:
                spec = recipe(entry)
                print("Drawing", entry["name"], flush=True)
                die = project.build_design_spec(spec)["die"]
            else:
                spec, die = current
            picture(pdf, project_lines(die), x+111 if current is None else 535,
                    372 if current is None else 292, 213 if current is None else 390)
            y = 246 if current is None else 438
            label(pdf, x, y, entry["name"], 20, "Times-Bold", "#A34030")
            for j, line in enumerate(simpleSplit(entry["caption"], "Times-Italic", 13, 221)):
                label(pdf, x, y-21-16*j, line, 13, "Times-Italic")
            for key, value in describe(project, spec).items():
                y -= 15
                label(pdf, x, y-43, TRAIT_LABELS[key], 9)
                label(pdf, x+94, y-43, value, 10, "Helvetica-Bold")
        label(pdf, 34, 28, "Enlarged views of finished geometry. Ink color and paper size do not specify filament or print scale.", 10)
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
                picture(pdf, drawing(trait, key), x, y, 58 if trait == "numbers" else 96)
                pdf.setFont("Helvetica-Bold", 10)
                pdf.drawCentredString(x, y-65, name)
            if trait == "corner":
                label(pdf, 35, 283, "How big?", 22, "Times-Bold")
                label(pdf, 35, 260, "Print at actual size (100%). Measure a square before comparing widths.", 12)
                for i, mm in enumerate((16, 20, 24)):
                    width = mm * 72 / 25.4
                    x = 106+i*145
                    pdf.rect(x-width/2, 143, width, width, fill=1)
                    pdf.drawCentredString(x, 120, f"{mm} mm")
            label(pdf, 35, 34, "Enlarged CAD drawings from 16 mm designs. Only the size squares are life-size.", 10)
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


def print_current(folder, spec, die):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{spec.slug}.pdf"
    spread = {"title": "My little die", "designs": [
        {"name": "My choices", "caption": "What would you change next?"}]}
    portraits(path, [spread], current=(spec, die))
    show_pdf(path)


def workshop(folder, choose, back):
    spreads = pages()
    options = [(str(i), item["title"], "One page · three designs")
               for i, item in enumerate(spreads)]
    options += [("all", "Inspiration book", "All portrait pages"),
                ("choices", "Pick and choose", "CAD selection sheets")]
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
            return "back"
        path = folder / f"Pick-Your-Die-{trait}.pdf"
        reference_sheets(path, None if trait == "all" else trait)
    else:
        selected = spreads if answer == "all" else [spreads[int(answer)]]
        name = "The-Little-Dice-Workshop" if answer == "all" else selected[0]["title"].replace(" ", "-")
        path = folder / (name + ".pdf")
        portraits(path, selected)
    show_pdf(path)
    return "back"
