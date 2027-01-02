"""Recess profiles as depth fields clipped to the existing count footprint.

All tools are subtractive. A shallow opening connects the deeper relief to
the skin; every deeper section is contained in the opening above it. Nothing
is attached to the die, and the outer count field remains the clearance owner.
"""
from math import cos, sin, pi
import cadquery as cq

IMPRESSION_OPTIONS = {
    "natural": ("Mixed", "Rounded dots and a flat A. Other styles use Rounded."),
    "rounded": ("Rounded", "A smooth hollow, like a tiny bowl."),
    "flat": ("Flat", "Straight walls and an even floor."),
    "beveled": ("Beveled", "Sloping sides leading to a floor."),
    "stepped": ("Stepped", "A broad ledge around a deeper floor."),
    "island": ("Island", "A low center inside a deeper ring."),
    "detailed": ("Detailed", "Small sculpted details inside the hollow."),
}


def canonical_impression(style, impression):
    if impression == "natural" and style != "ace":
        return "rounded" if style == "pips" else "flat"
    return impression


def impression_choices(style):
    return tuple(key for key in IMPRESSION_OPTIONS if key != "natural" or style == "ace")


def _cylinder(r, low, high):
    return cq.Solid.makeCylinder(r, high-low, (0, 0, low))


def _cone(bottom, top, low, high):
    return cq.Solid.makeCone(bottom, top, high-low, (0, 0, low))




def _stroke(a, b, width, low, high):
    """Rounded-ended groove in the local floor, not an independent count."""
    from math import atan2, degrees, hypot
    dx, dy = b[0]-a[0], b[1]-a[1]
    length = hypot(dx, dy)
    return (cq.Workplane("XY", origin=((a[0]+b[0])/2, (a[1]+b[1])/2, low))
            .slot2D(length+width, width, degrees(atan2(dy, dx)))
            .extrude(high-low).val())


def _detail(motif, radius, depth, scale, mirror):
    # Keep secondary details at least a nominal nozzle width; use fewer
    # branches/ribs on the compact die and a broad single groove otherwise.
    width = .40 / scale
    low, high = -depth, 1.
    def point(x, y):
        return x*radius, mirror*y*radius
    def stroke(a, b):
        return _stroke(point(*a), point(*b), width, low, high)
    if motif == "leaf":
        pairs = [((0, -.67), (0, .67))]
        if radius*scale >= 1.4:
            pairs += [((0, -.1), (s*.43, .38)) for s in (-1, 1)]
    elif motif == "shell":
        pairs = [((0, -.55), (x, .65)) for x in (-.55, 0, .55)]
        if radius*scale < 1.4:
            pairs = pairs[::2]
    elif motif in ("paw", "heart", "flower"):
        if motif == "paw":
            centers = [(0, -.38), (-.43, .36), (.43, .36)]
            if radius*scale >= 1.55:
                centers = [(0, -.38), (-.70, .27), (.70, .27), (-.25, .73), (.25, .73)]
        elif motif == "heart":
            centers = [(-.35, .25), (.35, .25)]
        else:
            centers = [(0, 0)] + [(cos(i*2*pi/5)*.60, sin(i*2*pi/5)*.60) for i in range(5)]
        # A spherical cap provides individual rounded pads/lobes/petals.
        r = max(width/2, radius*.30)
        sag = min(depth*.45, r)
        sphere = (r*r+sag*sag)/(2*sag)
        return [cq.Solid.makeSphere(sphere, (*point(x, y), -depth*.55-sag+sphere),
                                    angleDegrees1=-90)
                for x, y in centers]
    elif motif == "claw":
        # A single curved channel tapers from the heel toward the hook.
        # Keep the tip blunt enough to survive at the compact size.
        tip = width/2
        path = cq.Workplane("XY", origin=(0, 0, low)).moveTo(-.60, -1.)
        groove = (path.threePointArc((-.54, .35), (.77-tip, 1.25))
                  .threePointArc((.77, 1.25+tip*.50), (.77+tip*.42, 1.25-tip))
                  .threePointArc((.14, .28), (.22, -1.))
                  .threePointArc((-.19, -1.31), (-.60, -1.)).close().extrude(high-low).val())
        return [groove if mirror == 1 else groove.mirror("XZ")]
    elif motif == "snowflake":
        # Leave a fork on each arm when the span can hold seven nozzle widths.
        pairs = []
        for i in range(6):
            a = i*pi/3
            pairs.append(((0, 0), (.84*cos(a), .84*sin(a))))
            if 2*radius >= 7*width:
                for sign in (-1, 1):
                    pairs.append(((.43*cos(a), .43*sin(a)),
                                  (.69*cos(a+sign*.34), .69*sin(a+sign*.34))))
    elif motif in {"reed", "droplet", "rocket", "crystal", "guitar", "hourglass"}:
        pairs = [((0, -.56), (0, .56))]
    elif motif == "feather":
        pairs = [((-.38, -.65), (0, .05)), ((0, .05), (.58, .74))]
    elif motif == "crescent":
        pairs = [((.10, -.70), (-.65, 0)), ((-.65, 0), (.10, .70))]
    else:
        pairs = [((-.52, -.24), (.52, -.24)), ((-.52, .24), (.52, .24))]
        if radius*scale < 1.4:
            pairs = [((-.52, 0), (.52, 0))]
    return [stroke(a, b) for a, b in pairs]


def profile_tool(flat, surface, depth, scale, impression, *, motif=None, mirror=1):
    """Shape an outward-extruded planar tool in its own tangent frame.

    A radial depth field works with non-star-shaped silhouettes and glyphs:
    clipping, rather than scaling the outline, keeps concave tips and holes.
    """
    if impression in ("natural", "flat"):
        return flat
    local = flat.moved(surface.location.inverse)
    bounds = local.BoundingBox()
    radius = max(abs(bounds.xmin), abs(bounds.xmax), abs(bounds.ymin), abs(bounds.ymax))
    # The containing circle covers the whole rectangular footprint. The
    # profile itself uses the smaller half-span so ledges remain visible.
    shallow = depth*.55
    upper = _cylinder(radius*1.45, -shallow, max(1., bounds.zmax+.1))
    if impression == "rounded":
        # Broad spherical floor, smooth at the center; the original outline
        # continues into the hollow where it meets the spherical floor.
        sag = depth-shallow
        sphere = (radius*radius+sag*sag)/(2*sag)
        detail = [cq.Solid.makeSphere(sphere, (0, 0, sphere-depth), angleDegrees1=-90)]
    elif impression == "beveled":
        detail = [_cone(radius*.55, radius, -depth, -shallow+.01)]
    elif impression == "stepped":
        detail = [_cylinder(radius*.61, -depth, -shallow+.01)]
    elif impression == "island":
        outer = _cylinder(radius*.79, -depth, -shallow+.01)
        hole = _cylinder(radius*.27, -depth-.01, -shallow+.02)
        detail = [outer.cut(hole)]
    elif impression == "detailed":
        detail = _detail(motif, radius, depth, scale, mirror)
    else:
        raise ValueError(f"Unknown impression shape: {impression}")
    # Join through the open upper region before clipping to the footprint.
    # This also clips motifs with concavities or ring holes.
    shaped = local.intersect(upper.fuse(*detail))
    result = shaped.clean().moved(surface.location)
    if not result.isValid() or len(result.Solids()) != len(flat.Solids()):
        raise ValueError(f"Could not construct {impression} impression")
    return result


def stroke_profile(flat, surface, paths, width, depth, impression):
    """Profile the actual glyph paths, not the glyph's bounding rectangle."""
    if impression in ("natural", "flat"):
        return flat
    from math import hypot
    local = flat.moved(surface.location.inverse)
    shallow = depth*.55
    low, high = -depth, -shallow+.02
    bounds = local.BoundingBox()
    upper = _cylinder(1.45*max(abs(bounds.xmin), abs(bounds.xmax), abs(bounds.ymin), abs(bounds.ymax)),
                      -shallow, 1.1)
    tools = []
    for path in paths:
        for a, b in zip(path, path[1:]):
            dx, dy = b[0]-a[0], b[1]-a[1]
            length = hypot(dx, dy)
            if length < 1e-8:
                continue
            def at(t):
                return (a[0]+t*dx, a[1]+t*dy)
            if impression == "rounded":
                sag = min(depth-shallow, width/2)
                r = ((width/2)**2+sag*sag)/(2*sag)
                z = -shallow-sag+r
                start, end = (*a, z), (*b, z)
                tools.extend((cq.Solid.makeCylinder(r, length, start, (dx, dy, 0)),
                              cq.Solid.makeSphere(r, start, angleDegrees1=-90),
                              cq.Solid.makeSphere(r, end, angleDegrees1=-90)))
            elif impression == "beveled":
                from math import atan2, degrees
                def wire(z, w):
                    return cq.Workplane("XY", origin=(*at(.5), z)).slot2D(
                        length+w, w, degrees(atan2(dy, dx))).val()
                tools.append(cq.Solid.makeLoft([wire(low, width*.64), wire(high, width)], True))
            elif impression == "stepped":
                tools.append(_stroke(a, b, width*.64, low, high))
            elif impression == "island":
                # A narrow glyph cannot contain a second concentric ring.
                # Keep a raised bridge along the stroke instead.
                for start, stop in ((0, .23), (.77, 1)):
                    tools.append(_stroke(at(start), at(stop), width, low, high))
            elif impression == "detailed":
                tools.append(_stroke(at(.18), at(.82), width, low, high))
    shaped = local.intersect(upper.fuse(*tools)).clean().moved(surface.location)
    if not shaped.isValid() or len(shaped.Solids()) != len(flat.Solids()):
        raise ValueError(f"Could not construct {impression} glyph impression")
    return shaped


def ring_profile(flat, surface, outer, inner, depth, impression):
    """Keep the existing ring hole and profile its narrow annular stroke."""
    if impression in ("natural", "flat"):
        return flat
    low, shallow, high = -depth, depth*.55, -depth*.55+.02
    center = (outer+inner)/2
    halfwidth = (outer-inner)/2
    local = flat.moved(surface.location.inverse)
    upper = _cylinder(outer+.1, -shallow, 1.1)
    if impression == "rounded":
        sag = min(depth-shallow, halfwidth)
        r = (halfwidth**2+sag*sag)/(2*sag)
        detail = cq.Solid.makeTorus(center, r, (0, 0, -shallow-sag+r), (0, 0, 1))
    elif impression == "beveled":
        detail = _cone(center+halfwidth*.64, outer, low, high).cut(
            _cone(center-halfwidth*.64, inner, low-.001, high+.001))
    elif impression == "stepped":
        detail = _cylinder(center+halfwidth*.64, low, high).cut(
            _cylinder(center-halfwidth*.64, low-.01, high+.01))
    elif impression == "island":
        # The center is already raised; extend that land inward from the ring.
        detail = _cylinder(outer, low, high).cut(_cylinder(inner+(outer-inner)*.3, low-.01, high+.01))
    elif impression == "detailed":
        # Large arc segments leave raised bridges in the ring floor.
        wedges = [cq.Solid.makeCylinder(outer, high-low, (0, 0, low),
                                        angleDegrees=85).rotate((0, 0, 0), (0, 0, 1), angle)
                  for angle in (0, 120, 240)]
        detail = cq.Compound.makeCompound(wedges)
    result = local.intersect(upper.fuse(detail)).clean().moved(surface.location)
    if not result.isValid() or len(result.Solids()) != 1:
        raise ValueError(f"Could not construct {impression} ring impression")
    return result
