"""
Module with tests for Pandoc filters
"""

# Copyright (c) Jupyter Development Team.
# Distributed under the terms of the Modified BSD License.

import json
import os

from nbconvert.filters.pandoc import (
    ConvertExplicitlyRelativePaths,
    ConvertHTMLImages,
    convert_pandoc,
)
from tests.base import TestsBase
from tests.testutils import onlyif_cmds_exist


class TestPandocFilters(TestsBase):
    @onlyif_cmds_exist("pandoc")
    def test_convert_explicitly_relative_paths(self):
        """
        Do the image links in a markdown file located in dir get processed correctly?
        """
        inp_dir = "/home/user/src"
        fltr = ConvertExplicitlyRelativePaths(texinputs=inp_dir)

        # pairs of input, expected
        tests = {
            # TEXINPUTS is enough, abs_path not needed
            "im.png": "im.png",
            "./im.png": "im.png",
            "./images/im.png": "images/im.png",
            # TEXINPUTS is not enough, abs_path needed
            "../im.png": "/home/user/im.png",
            "../images/im.png": "/home/user/images/im.png",
            "../../images/im.png": "/home/images/im.png",
        }

        # this shouldn't be modified by the filter
        # since it is a code block inside markdown,
        # not an image link itself
        fake = """
        ```
        \\includegraphics{../fake.png}
        ```
        """

        # convert to markdown image
        def foo(filename):
            return f"![]({filename})"

        # create input markdown and convert to pandoc json
        inp = convert_pandoc(fake + "\n".join(map(foo, tests.keys())), "markdown", "json")
        expected = convert_pandoc(fake + "\n".join(map(foo, tests.values())), "markdown", "json")
        # Do this to fix string formatting
        expected = json.dumps(json.loads(expected))
        self.assertEqual(expected, fltr(inp))

    def test_convert_explicitly_relative_paths_no_texinputs(self):
        # no texinputs should lead to just returning
        fltr = ConvertExplicitlyRelativePaths(texinputs="")
        self.assertEqual("test", fltr("test"))

    def html_images_to_latex(self, source, names=()):
        """Convert markdown to latex, next to empty image files with the given names."""
        with self.create_temp_cwd():
            for name in names:
                os.makedirs(os.path.dirname(name) or ".", exist_ok=True)
                with open(name, "w"):
                    pass
            fltr = ConvertHTMLImages(texinputs=os.getcwd())
            return convert_pandoc(fltr(convert_pandoc(source, "markdown", "json")), "json", "latex")

    @onlyif_cmds_exist("pandoc")
    def test_convert_html_images(self):
        """
        Are images in <img> tags kept?
        """
        names = ["im.png", "images/my im.JPG"]
        for source, path in [
            ('<img src="im.png">', "im.png"),
            ("<IMG SRC='./im.png' />", "./im.png"),
            ('text <img\n alt="two words"\n src="im.png"> text', "im.png"),
            ('<center><img src="images/my%20im.JPG"></center>', "images/my im.JPG"),
            ('<p align="center">\n  <img src="im.png"/>\n</p>', "im.png"),
            ('<table><tr><td><img src="im.png"></td></tr></table>', "im.png"),
            ('<a href="https://example.com"><img src="im.png"></a>', "im.png"),
        ]:
            latex = self.html_images_to_latex(source, names)
            assert latex.count("\\includegraphics") == 1, source
            assert f"{{{path}}}" in latex, source

    @onlyif_cmds_exist("pandoc")
    def test_convert_html_images_size(self):
        """
        Is the size of images in <img> tags kept?
        """
        for size, expected in [
            ('width="96"', "width=1in"),
            ('width="50%"', "width=0.5\\"),
            ('height="48px"', "height=0.5in"),
            ('style="max-width: 20px; Width: 25% !important"', "width=0.25\\"),
            ('width="96" style="width: 192px"', "width=2in"),
        ]:
            latex = self.html_images_to_latex(f'<img src="im.png" {size}>', ["im.png"])
            assert expected in latex, size
        assert "width=" not in self.html_images_to_latex(
            '<img src="im.png" width="auto">', ["im.png"]
        )

    @onlyif_cmds_exist("pandoc")
    def test_convert_html_images_left_out(self):
        """
        Are images that latex can't include left out with a warning?
        """
        for src in [
            "https://example.com/im.png",
            "data:image/png;base64,iVBORw0KGgo=",
            "attachment:im.png",
            "missing.png",
            "im.svg",
            "",
        ]:
            with self.assertLogs("traitlets", "WARNING") as logs:
                latex = self.html_images_to_latex(f'a <img src="{src}"> b', ["im.png", "im.svg"])
            assert "includegraphics" not in latex, src
            assert len(logs.output) == 1, src

    @onlyif_cmds_exist("pandoc")
    def test_convert_html_images_not_a_tag(self):
        """
        Is an <img> tag in code or in a comment left alone?
        """
        for source in ['`<img src="im.png">`', '<!-- <img src="im.png"> -->', "<b>im.png</b>"]:
            assert "includegraphics" not in self.html_images_to_latex(source, ["im.png"])

    def test_convert_html_images_no_texinputs(self):
        # no texinputs should lead to just returning
        assert ConvertHTMLImages(texinputs="")("test") == "test"
