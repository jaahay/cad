"""Printable texture footprints. Coordinates and depths are in physical mm."""
from math import ceil, cos, pi, sin

import cadquery as cq


OPTIONS = {
    "herringbone": ("Herringbone", "Rows of little zigzags pointing opposite ways."),
    "knit": ("Knit", "Rounded V stitches like a sweater."),
    "twill": ("Twill", "Slanted stitches that step along a diagonal."),
    "burlap": ("Burlap", "Uneven threads crossing in a coarse weave."),
    "basket-weave": ("Basket weave", "Pairs of reeds turn at each crossing."),
    "quilted": ("Quilted", "Rounded diamond seams with smooth centres."),
    "corduroy": ("Corduroy", "Broad straight ribs between narrow valleys."),
    "bark": ("Bark", "Crooked cracks that fork along the grain."),
    "leaf-veins": ("Leaf veins", "Small branches spreading from a central stem."),
    "scales": ("Scales", "Staggered rows of curved grooves."),
    "sandstone": ("Sandstone", "Gently bending layers of rock."),
    "cracked-earth": ("Cracked earth", "Angular cracks meeting at three-way forks."),
    "seeds": ("Seeds", "Short tapered hollows at different angles."),
    "chiseled": ("Chiseled", "Short slanted cuts with clipped ends."),
    "brushed": ("Brushed", "Fine strokes of different lengths."),
    "crosshatched": ("Crosshatched", "Fine pairs of crossing strokes."),
    "mosaic": ("Mosaic", "Little uneven tiles with narrow joints."),
    "tooled-leather": ("Tooled leather", "Curled horseshoe stamps."),
    "parquet": ("Parquet", "Pairs of slanted wooden blocks."),
    "cells": ("Cells", "Rounded islands of different sizes."),
    "tiles": ("Tiles", "Square frames around smooth centres."),
    "topographic": ("Topographic", "Curving height lines like a map."),
    "waves": ("Waves", "Rolling crests with a curl at one end."),
    "constellations": ("Constellations", "Small round points linked by a bent line."),
    "clouds": ("Clouds", "Soft billows in groups of three."),
    "raindrops": ("Raindrops", "Long drops that point up and down."),
    "sunbursts": ("Sunbursts", "Fans of short rays."),
}

LINES = {"corduroy": (1.92, .52), "sandstone": (1.34, .46)}
STAGGER = {"twill", "scales", "seeds", "cells", "waves", "clouds", "raindrops",
           "mosaic", "cracked-earth", "tooled-leather", "sunbursts"}
# The existing placement algorithm can shrink the envelope by 14% on a
# crowded face. Keep fine strokes at least .4 mm wide even at that size.
RADII = {"seeds": .81, "chiseled": .89, "raindrops": .95, "brushed": 1.09,
         "twill": 1.05, "scales": 1.07, "herringbone": 1.13, "knit": 1.15}
CELLS = {key: (2*r + .44, r) for key in OPTIONS if key not in LINES and key != "topographic"
         for r in (RADII.get(key, 1.25),)}


def _stamp(kind, r, d, phase):
    """Build one complete repeat inside the unit circle, then place it."""
    def start(x=0, y=0):
        return cq.Workplane("XY", origin=(x*r, y*r, -d))

    def polygon(points):
        return start().polyline([(x*r, y*r) for x, y in points]).close()

    def arc(x, y, outer, width, begin, end):
        def p(radius, angle):
            return (r*(x+radius*cos(angle)), r*(y+radius*sin(angle)))
        mid = (begin + end)/2
        inner = outer - width
        return (start().moveTo(*p(outer, begin)).threePointArc(p(outer, mid), p(outer, end))
                .lineTo(*p(inner, end)).threePointArc(p(inner, mid), p(inner, begin)).close())

    def solid(wp):
        return wp.extrude(d + .25).val()

    if kind == "herringbone":
        path = polygon([(-.84,.47),(0,-.12),(.84,.47),(.84,-.08),(0,-.69),(-.84,-.08)])
    elif kind == "knit":
        path = (start().moveTo(-.81*r,.43*r)
                .threePointArc((-.63*r,.72*r),(-.36*r,.59*r)).lineTo(0,-.07*r)
                .lineTo(.36*r,.59*r).threePointArc((.63*r,.72*r),(.81*r,.43*r))
                .lineTo(.25*r,-.66*r).threePointArc((0,-.82*r),(-.25*r,-.66*r)).close())
    elif kind in ("twill", "brushed"):
        for sign in (-1, 1):
            length = (1.42 if kind == "twill" else 1.48 - .18*((phase+sign) % 4))
            yield solid(start(.09*sign,.47*sign).slot2D(length*r, .45*r))
        return
    elif kind in ("basket-weave", "parquet"):
        for sign in (-1, 1):
            wp = start(0, .43*sign)
            yield solid(wp.rect(1.44*r,.41*r) if kind == "parquet" else wp.slot2D(1.6*r,.48*r))
        return
    elif kind == "burlap":
        a = .19 + .025*phase
        path = polygon([(-.85,-.24),(-a,-.24),(-a,-.9),(a,-.9),(a,-.24),(.85,-.24),
                        (.85,.24),(a,.24),(a,.9),(-a,.9),(-a,.24),(-.85,.24)])
    elif kind == "quilted":
        path = start().polygon(4,2*r).polygon(4,.84*r)
        # Round the corners even when projecting through a curved face.
        seam = path.extrude(d+.25).edges("|Z").fillet(.15*r)
        if d <= .30:
            seam = seam.edges("<Z").fillet(min(.12, .7*d))
        yield seam.val()
        return
    elif kind == "bark":
        path = polygon([(-.37,-.91),(.06,-.91),(.29,-.29),(.14,.08),(.69,.54),
                        (.42,.82),(-.04,.46),(-.18,.91),(-.58,.77),(-.18,-.26)])
    elif kind == "leaf-veins":
        path = polygon([(-.2,-.94),(.2,-.94),(.2,-.35),(.82,.16),(.61,.52),
                        (.2,.19),(.2,.95),(-.2,.95),(-.2,.19),(-.61,.52),
                        (-.82,.16),(-.2,-.35)])
    elif kind == "scales":
        path = arc(0,.37,1.12,.44,-2.60,-.54)
    elif kind == "cracked-earth":
        path = polygon([(-.23,-.94),(.19,-.94),(.19,-.13),(.94,.19),(.73,.56),
                        (.02,.26),(-.52,.82),(-.81,.51),(-.23,-.08)])
    elif kind in ("seeds", "raindrops"):
        tip = .89 if kind == "seeds" else .98
        w = .34 if kind == "seeds" else .54
        path = (start().moveTo(0,tip*r).lineTo(w*r,-.21*r)
                .threePointArc((0,-.9*r),(-w*r,-.21*r)).close())
    elif kind == "chiseled":
        path = polygon([(-.91,-.28),(.54,-.28),(.93,.28),(-.60,.28)])
    elif kind == "crosshatched":
        # A single outline avoids coincident booleans at the crossing.
        path = polygon([(-.83,-.2),(-.2,-.2),(-.2,-.83),(.2,-.83),(.2,-.2),(.83,-.2),
                        (.83,.2),(.2,.2),(.2,.83),(-.2,.83),(-.2,.2),(-.83,.2)])
    elif kind == "mosaic":
        path = polygon([(-.71,-.55),(.53,-.78),(.83,.19),(.05,.92),(-.79,.41)])
        path = path.polyline([(x*r,y*r) for x,y in
                              [(-.29,-.2),(.22,-.29),(.34,.09),(0,.42),(-.34,.18)]]).close()
    elif kind == "tooled-leather":
        path = arc(0,0,.92,.42,-.32*pi,1.32*pi)
    elif kind == "cells":
        b = .76 + .045*phase
        path = start().ellipse(.99*r,b*r).ellipse(.57*r,(b-.42)*r)
    elif kind == "tiles":
        path = start().rect(1.4*r,1.4*r).rect(.58*r,.58*r)
    elif kind == "waves":
        path = (start().moveTo(-.92*r,-.19*r)
                .threePointArc((-.09*r,.64*r),(.89*r,.30*r))
                .lineTo(.66*r,-.06*r).threePointArc((.19*r,.19*r),(-.12*r,-.24*r))
                .lineTo(-.50*r,-.67*r).close())
    elif kind == "constellations":
        # Three rounded nodes in one continuous cut, distinct from loose pips.
        path = (start().moveTo(-.52*r,-.38*r)
                .threePointArc((-.94*r,-.12*r),(-.52*r,.14*r))
                .lineTo(-.28*r,.42*r).threePointArc((0,.65*r),(.28*r,.42*r))
                .lineTo(.52*r,.14*r).threePointArc((.94*r,-.12*r),(.52*r,-.38*r))
                .lineTo(0,.02*r).close())
    elif kind == "clouds":
        path = (start().moveTo(-.65*r,-.38*r)
                .threePointArc((-.95*r,-.06*r),(-.45*r,.26*r))
                .threePointArc((0,.72*r),(.45*r,.26*r))
                .threePointArc((.95*r,-.06*r),(.65*r,-.38*r)).close())
    elif kind == "sunbursts":
        # A half-sun with three blunt rays cannot read as a five-point star.
        path = polygon([(-.55,-.56),(-.95,.04),(-.61,.30),(-.21,-.19),
                        (-.21,.85),(.21,.85),(.21,-.19),(.61,.30),
                        (.95,.04),(.55,-.56)])
    else:
        raise ValueError(kind)
    yield solid(path)


def repeats(kind, layout, depth):
    cache = {}
    for x, y, i, j, radius in layout:
        phase = (7*i+13*j) % 4
        variant = phase if kind in {"cells","burlap","brushed"} else 0
        key = radius, variant
        if key not in cache:
            cache[key] = list(_stamp(kind, radius, depth, variant))
        angle = 0
        if kind == "basket-weave":
            angle = 90*((i+j)%2)
        elif kind == "parquet":
            angle = 45 + 90*((i+j)%2)
        elif kind == "twill":
            angle = 42
        elif kind in ("herringbone", "raindrops"):
            angle = 180*(i%2)
        elif kind in ("mosaic","bark","cracked-earth","seeds","chiseled","cells","constellations"):
            angle = phase*79
        elif kind == "crosshatched":
            angle = 45
        elif kind == "leaf-veins":
            angle = 26*(-1)**i
        place = cq.Location((x,y,0), (0,0,1), angle)
        for tool in cache[key]:
            yield tool.moved(place)


def contours(extent, depth, clear, centers, pitch=1.15):
    """Trace broken elevation rings around the marks. Reserve the space
    between neighbouring marks by stopping at their perpendicular bisector.
    """
    width = .46
    centers = tuple(dict.fromkeys(centers))
    for x, y in centers:
        # Do not let neighbouring sets of contours meet at the bisector.
        neighbours = [(u-x, v-y, ((u-x)**2+(v-y)**2)**.5)
                      for u,v in centers if (u,v) != (x,y)]
        for n in range(1,ceil(3*extent/pitch)):
            radius = pitch*n
            count = ceil(2*pi*radius/.20)
            delta = 2*pi/count
            margin = width/2 + .11
            def fits(i):
                a,b = radius*cos(delta*i),radius*sin(delta*i)
                return (max(abs(x+a),abs(y+b)) + margin <= extent
                        and all(a*u+b*v < dist*(dist/2 - margin - .21)
                                for u,v,dist in neighbours)
                        and clear(x+a,y+b,margin))
            valid = [fits(i) for i in range(count)]
            floor = cq.Workplane("XY", origin=(x,y,-depth))
            outer, inner = radius+width/2, radius-width/2
            if all(valid):
                yield floor.circle(outer).circle(inner).extrude(depth+.25).val()
                continue
            # Start at a gap to keep a run crossing angle zero continuous.
            start = valid.index(False)
            run = 0
            for i in range(start+1, start+count+1):
                if valid[i % count]:
                    run += 1
                    continue
                if run >= 6:
                    a, b = delta*(i-run), delta*(i-1)
                    mid = (a+b)/2
                    def point(r,t):
                        return (r*cos(t),r*sin(t))
                    yield (floor.moveTo(*point(outer,a))
                           .threePointArc(point(outer,mid),point(outer,b))
                           .lineTo(*point(inner,b))
                           .threePointArc(point(inner,mid),point(inner,a))
                           .close().extrude(depth+.25).val())
                run = 0


def border(kind, scale, depth):
    """A narrow sample of each pattern for the 16 mm nested terrace.

    The entire strip fits between +/-0.46 mm. Shorten the subject instead
    of thinning the strokes when only one row fits.
    """
    def stamp(i):
        sign = (-1)**i
        wp = cq.Workplane("XY", origin=(0,0,-depth))
        if kind in ("herringbone","knit","leaf-veins","bark","cracked-earth"):
            if kind == "knit":
                return (wp.moveTo(-.69,.16).threePointArc((-.55,.43),(-.34,.34))
                        .lineTo(0,.06).lineTo(.34,.34).threePointArc((.55,.43),(.69,.16))
                        .lineTo(.16,-.37).threePointArc((0,-.44),(-.16,-.37)).close())
            if kind == "leaf-veins":
                return wp.slot2D(1.18,.46,sign*31)
            if kind == "bark":
                return wp.polyline([(-.79,-.31),(-.21,-.05),(.08,-.15),(.81,.03),
                                    (.73,.45),(.10,.28),(-.15,.39),(-.79,.17)]).close()
            if kind == "cracked-earth":
                return wp.polyline([(-.78,-.05),(-.21,-.45),(.78,.05),(.64,.45),
                                    (-.18,.04),(-.58,.36)]).close()
            return wp.polyline([(-.78,-.04*sign),(0,-.44*sign),(.78,-.04*sign),
                                (.78,.44*sign),(0,.06*sign),(-.78,.44*sign)]).close()
        if kind in ("sandstone","topographic","scales","waves","clouds","tooled-leather"):
            span, bend = {"sandstone":(.85,.18),"topographic":(.78,.29),
                          "scales":(.64,-.39),"waves":(.82,.38),
                          "clouds":(.56,.22),"tooled-leather":(.54,-.30)}[kind]
            if kind in ("sandstone","waves"):
                bend *= sign
            w = .55 if kind in ("clouds","tooled-leather") else .51
            return (wp.moveTo(-span,-(w+bend)/2)
                    .threePointArc((0,(bend-w)/2),(span,-(w+bend)/2))
                    .lineTo(span,(w-bend)/2)
                    .threePointArc((0,(bend+w)/2),(-span,(w-bend)/2)).close())
        if kind in ("tiles","basket-weave","parquet","crosshatched","burlap","sunbursts"):
            if kind == "tiles":
                return wp.rect(1.39,.84)
            if kind == "parquet":
                return wp.rect(1.68 if i%2 else .89,.56)
            if kind == "crosshatched":
                return wp.polyline([(-.7,-.44),(-.29,-.44),(0,-.22),(.29,-.44),
                                    (.7,-.44),(.28,0),(.7,.44),(.29,.44),(0,.22),
                                    (-.29,.44),(-.7,.44),(-.28,0)]).close()
            if kind == "burlap":
                return wp.rect(.6,.88) if i%2 else wp.rect(1.55,.57)
            return wp.slot2D(.89,.46,90+sign*22 if kind == "sunbursts" else 90)
        if kind in ("seeds","raindrops"):
            width = .40 if kind == "raindrops" else .31
            return (wp.moveTo(.77*sign,0).lineTo(-.25*sign,width)
                    .threePointArc((-.74*sign,0),(-.25*sign,-width)).close())
        if kind in ("mosaic","chiseled","quilted"):
            if kind == "quilted":
                return wp.polyline([(-.78,0),(0,-.45),(.78,0),(0,.45)]).close()
            if kind == "mosaic":
                return wp.polyline([(-.74,-.25),(.24,-.44),(.75,.19),(-.42,.41)]).close()
            return wp.polyline([(-.76,-.27),(.42,-.27),(.76,.27),(-.42,.27)]).close()
        if kind == "cells":
            return wp.ellipse(.6+.11*sign,.41)
        if kind == "constellations":
            return wp.polyline([(-.81,0),(-.58,-.38),(.38,-.13),(.64,-.23),
                                (.84,.17),(.39,.37),(-.46,.14)]).close()
        length,width,angle = {"twill":(1.34,.5,25), "brushed":(1.31+.34*sign,.41,0),
                              "corduroy":(1.68,.49,0)}[kind]
        return wp.slot2D(length,width,angle)

    pitch = 1.32 if kind in ("basket-weave","sunbursts") else 2.20
    count = int((6.55*scale-.87)/pitch)
    for i in range(-count,count+1):
        tool = stamp(i).extrude(depth+.3).val()
        yield tool.translate((i*pitch,0,0)).scale(1/scale)


def small_border(texture, scale, depth):
    # One row within the compact 1.65 mm construction terrace.
    cells = []
    count = int(6 * scale / 1.45)
    for i in range(-count, count + 1):
        x = i * 1.45 / scale
        wp = cq.Workplane("XY", origin=(x, 0, -depth))
        if texture == "wood-grain":
            cells.append(wp.center(0, .08 * (-1)**i).slot2D(
                1.04 / scale, .45 / scale, 9 * (-1)**i).extrude(depth+.5).val())
            continue
        if texture == "linen":
            wp = wp.slot2D(.91 / scale, .46 / scale, 90 * (i % 2))
        elif texture == "pebbled-leather":
            wp = wp.ellipse(.49 / scale, .31 / scale, i * 23)
        elif texture == "stippled":
            wp = wp.circle(.27 / scale)
        elif texture in ("honeycomb", "knurled"):
            wp = wp.polygon(6 if texture == "honeycomb" else 4, .93 / scale)
        else:
            raise ValueError(texture)
        cells.append(wp.extrude(depth + .5).val())
    return cells
