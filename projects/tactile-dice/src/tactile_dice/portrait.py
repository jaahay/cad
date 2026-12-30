"""Orthographic CAD surface shading for paper, without a display or GPU."""
import numpy as np
from PIL import Image, ImageColor


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def mesh(shape, color):
    points, triangles = shape.tessellate(.01, .08)
    xyz = np.array([point.toTuple() for point in points])
    indices = np.asarray(triangles)
    a, b, c = xyz[indices].transpose(1, 0, 2)
    normals = np.zeros_like(xyz)
    # CadQuery gives each face its own vertices. Smooth within a face only.
    np.add.at(normals, indices, np.cross(b-a, c-a)[:, None, :])
    return xyz, indices, unit(normals), np.array(ImageColor.getrgb(color))


def render(groups, pixels=640, direction=(1, 1.45, 1.25)):
    """Depth-test the visible triangles and interpolate light across each."""
    eye = unit(np.asarray(direction))
    up = [0, 1, 0] if abs(eye[2]) > .99999 else [0, 0, 1]
    right = unit(np.cross(up, eye))
    basis = np.stack([right, np.cross(right, eye), eye], axis=1)
    parts = [mesh(shape, color) for _, shape, color in groups]
    bounds = np.concatenate([xyz @ basis for xyz, *_ in parts])
    center = (bounds.min(0) + bounds.max(0)) / 2
    size = pixels * 2
    scale = (size - 6) / np.ptp(bounds[:, :2], axis=0).max()
    image = np.full((size, size, 3), 255, dtype=np.uint8)
    depth = np.full((size, size), -np.inf)
    for xyz, faces, normals, color in parts:
        points = (xyz @ basis - center) * scale + size/2
        light = (normals @ basis) @ unit(np.array([-.65, -.78, .56]))
        shade = .72 + .35 * light
        a, b, c = points[faces].transpose(1, 0, 2)
        cross = np.cross(b-a, c-a)
        for ids, normal in zip(faces[cross[:, 2] < -1e-9], cross[cross[:, 2] < -1e-9]):
            rasterize(image, depth, points[ids], shade[ids], color, normal[2])
    return Image.fromarray(image).resize((pixels, pixels), Image.Resampling.LANCZOS)


def rasterize(image, depth, points, shade, color, area):
    """Interpolate depth and brightness using screen-space barycentric weights."""
    x0, y0 = np.ceil(points[:, :2].min(0)).astype(int)
    x1, y1 = np.floor(points[:, :2].max(0)).astype(int)
    if x0 > x1 or y0 > y1:
        return
    a, b, c = points
    u, v = b-a, c-a
    x = np.arange(x0, x1+1) - a[0]
    # Bound temporary storage even for a large flat face.
    for start in range(y0, y1+1, 64):
        stop = min(start + 64, y1+1)
        y = np.arange(start, stop)[:, None] - a[1]
        s = (x*v[1] - y*v[0]) / area
        t = (y*u[0] - x*u[1]) / area
        z = a[2] + s*u[2] + t*v[2]
        box = np.s_[start:stop, x0:x1+1]
        visible = (s >= -1e-8) & (t >= -1e-8) & (s+t <= 1+1e-8) & (z > depth[box])
        depth[box][visible] = z[visible]
        value = shade[0] + s[visible]*(shade[1]-shade[0]) + t[visible]*(shade[2]-shade[0])
        image[box][visible] = np.clip(value[:, None]*color, 0, 255)
