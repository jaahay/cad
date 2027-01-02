"""Illustrate the finished boundary without changing the manufactured solid."""

import cadquery as cq
from OCP.BRep import BRep_Tool
from OCP.TopLoc import TopLoc_Location

# Normal ink, focused ink, quiet ink. Preserve numbers for orientation.
PALETTE = {
    "Body": ("#E8E1D3", "#E8E1D3", "#E8E1D3"),
    "Edges": ("#B76A42", "#D25118", "#D4B39B"),
    "Corners": ("#95618F", "#902777", "#CBB3C6"),
    "Faces": ("#7196BC", "#2566AC", "#B3C6D6"),
    "Texture": ("#C49A4C", "#B77B08", "#D8C6A4"),
    "Markings": ("#397B80", "#00616A", "#397B80"),
    "Marking floors": ("#72A5A4", "#369494", "#72A5A4"),
}
FOCUS = {"edge": "Edges", "corner": "Corners", "face": "Faces",
         "texture": "Texture", "coverage": "Texture", "strength": "Texture",
         "numbers": "Markings", "impression": "Markings", "intensity": "Markings"}


def colors(groups, view, active=None):
    focus = FOCUS.get(active)
    def family(name):
        return "Markings" if name == "Marking floors" else name
    if not any(family(name) == focus for name, _, _ in groups):
        focus = None
    for name, shape, original in groups:
        if view == "single" or (view == "natural" and family(name) != "Markings"):
            color = PALETTE["Body"][0]
        elif view == "illustrated" and focus:
            color = PALETTE[name][1 if family(name) == focus else 2]
        else:
            color = original
        yield name, shape, color


def surface(face):
    # Request the underlying geometry and location separately. The one-argument
    # overload can create a transformed copy, losing identity across cuts.
    return BRep_Tool.Surface_s(face.wrapped, TopLoc_Location())


class Illustration:
    def __init__(self):
        self.source = {}
        self.body = None

    def record(self, name, body):
        # Trimming a face can split it. Its pieces retain the supporting
        # surface. Keep the handles alive until the last cut, before scaling.
        self.body = body
        for face in body.Faces():
            self.source.setdefault(surface(face), name)

    def groups(self, scale, *, sculpted=False):
        buckets = {name: [] for name in PALETTE}
        for face in self.body.Faces():
            name = self.source[surface(face)]
            if sculpted and name == "Markings":
                # Floors and inward-facing slopes are lighter than steep
                # walls. Keep support-surface ownership and geometry exact.
                center = face.Center().toTuple()
                axis = max(range(3), key=lambda i: abs(center[i]))
                normal = face.normalAt().toTuple()
                if abs(normal[axis]) >= .72:
                    name = "Marking floors"
            buckets[name].append(face)
        groups = []
        for name, faces in buckets.items():
            if faces:
                part = cq.Compound.makeCompound(faces)
                groups.append((name, part if scale == 1 else part.scale(scale), PALETTE[name][0]))
        return tuple(groups)
