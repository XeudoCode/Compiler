"""Check roof timber against the tile surface and the notebook preview's depth test."""

import math
import unittest
from pathlib import Path

from miniusd.stage_05_renderer import _preview_pixels, load_meshes


ASSETS = Path(__file__).resolve().parents[1] / "hanok_usd" / "assets"


def surface_height(mesh, x, z):
    """Find the highest triangle in this mesh above the sample point."""
    heights = []
    for face in mesh["tri"]:
        a, b, c = (mesh["xyz"][index] for index in face)
        bx, bz = b[0] - a[0], b[2] - a[2]
        cx, cz = c[0] - a[0], c[2] - a[2]
        area = bx * cz - bz * cx
        if abs(area) < 1e-10:
            continue
        u = ((x - a[0]) * cz - (z - a[2]) * cx) / area
        v = (bx * (z - a[2]) - bz * (x - a[0])) / area
        if min(u, v, 1 - u - v) >= 0:
            heights.append(a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1]))
    return max(heights, default=-math.inf)


class RoofTests(unittest.TestCase):
    def test_timber_stays_below_tiles(self):
        # Interior slope samples where the original rafters crossed the tiles.
        for name, x, z in [("roof_gable", 0.7602, -0.9023), ("roof_hip_and_gable", 2.0414, -1.1023)]:
            with self.subTest(name=name):
                meshes = load_meshes(ASSETS / (name + ".usda"))["meshes"]
                wood = max(surface_height(m, x, z) for m in meshes if "Rafters" in m["group"] or "Timber" in m["group"])
                tiles = max(surface_height(m, x, z) for m in meshes if "Giwa" in m["group"])
                self.assertTrue(math.isfinite(wood) and math.isfinite(tiles))
                self.assertGreater(tiles, wood)

    def test_preview_resolves_depth_within_a_face(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("The notebook preview requires NumPy")

        # Two triangles overlap in the image. Each is closer on one half.
        angle, elevation = np.radians([-46, 22])
        eye = np.array([np.cos(angle) * np.cos(elevation), np.sin(angle) * np.cos(elevation), np.sin(elevation)])
        right = np.cross([0, 0, 1], eye)
        right /= np.linalg.norm(right)
        basis = np.stack((right, np.cross(eye, right), eye))
        faces = np.array([[[-1, -1, -0.5], [1, -1, 0.5], [0, 1, 0]], [[-1, -1, 0], [1, -1, 0], [0, 1, 0]]]) @ basis
        colors = np.array([[1, 0, 0], [0, 0, 1]])
        for order in ([0, 1], [1, 0]):
            pixels = _preview_pixels(faces[order], colors[order], "z")
            self.assertEqual(pixels[350, 380].tolist(), [0, 0, 255])
            self.assertEqual(pixels[350, 590].tolist(), [255, 0, 0])
