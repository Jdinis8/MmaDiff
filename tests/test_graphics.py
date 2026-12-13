import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from mmadiff.graphics import render_svg
from mmadiff.notebook import Cell
from mmadiff.render import to_markdown

EXAMPLE = Path(__file__).parent / "notebooks" / "graphics.nb"


class GraphicsTests(unittest.TestCase):
    def test_shapes_and_local_colors(self):
        source = """BoxData[GraphicsBox[{
            RGBColor[1,0,0], DiskBox[{0,0},.3],
            {GrayLevel[0], CircleBox[{0,0}], LineBox[{{-1,0},{1,0}}]},
            PointBox[{{0,1},{0,-1}}], RectangleBox[{1,1},{2,2}],
            PolygonBox[{{0,0},{1,0},{1,1}}]}]]"""
        svg = render_svg(source)
        self.assertEqual(svg, render_svg(source))
        root = ElementTree.fromstring(svg)
        group = root[1]
        self.assertEqual(group.get("transform"), "scale(1,-1)")
        self.assertEqual(len(group), 7)
        self.assertEqual(group[0].get("fill"), "#ff0000")
        self.assertEqual(group[1].get("stroke"), "#000000")
        self.assertEqual(group[2].get("points"), "-1.0,0.0 1.0,0.0")
        self.assertEqual(group[3].get("fill"), "#ff0000")
        self.assertEqual(group[5].get("width"), "1.0")

    def test_whole_graphic_falls_back(self):
        for body in [
            "{CircleBox[{0,0}], TextBox[1]}",
            "DiskBox[{0,0}], Axes->True",
            'LineBox[CompressedData["..."]]',
            'PointBox[{"<script>",1}]',
            "CircleBox[{0,0},-1]",
            "PointBox[{1*^500,1}]",
        ]:
            with self.subTest(body=body):
                source = f"BoxData[GraphicsBox[{body}]]"
                assets = {}
                text = to_markdown(
                    [Cell((1,), "Output", source)], destination=Path("a.md"), assets=assets
                )
                self.assertIn(source, text)
                self.assertFalse(assets)

    @unittest.skipIf(os.name == "nt", "Creating symlinks may require Windows privileges")
    def test_export_through_directory_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            actual = root / "private" / "var"
            actual.mkdir(parents=True)
            (root / "var").symlink_to(actual, target_is_directory=True)
            out = root / "var" / "folders" / "plot.md"
            cmd = ["mmadiff", "convert", EXAMPLE, "--graphics", "-o", out]
            subprocess.run(cmd, check=True)
            self.assertTrue((actual / "folders" / "plot.md").is_file())
            svg = actual / "folders" / "plot.figure-3.2.svg"
            self.assertTrue(svg.is_file())
            for file in (out, svg):
                with self.subTest(file=file):
                    file.unlink()
                    file.symlink_to(root / "outside")
                    result = subprocess.run(cmd, check=False, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("symbolic link", result.stderr)
                    self.assertFalse((root / "outside").exists())
                    file.unlink()

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "my figure.md"
            cmd = ["mmadiff", "convert", EXAMPLE, "-o", out]
            subprocess.run(cmd, check=True)
            self.assertFalse(list(Path(tmp).glob("*.svg")))
            self.assertIn("SHA-256", out.read_text(encoding="utf-8"))
            subprocess.run([*cmd, "--graphics"], check=True)
            text = out.read_text(encoding="utf-8")
            self.assertIn("(my%20figure.figure-3.2.svg)", text)
            self.assertIn("CircleBox", text)
            self.assertIn("<circle", (Path(tmp) / "my figure.figure-3.2.svg").read_text())
            subprocess.run([*cmd, "--no-outputs"], check=True)
            self.assertNotIn("![", out.read_text(encoding="utf-8"))
