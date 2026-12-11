"""Tests for HTMLExporter"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

import base64
import os
import re
from tempfile import TemporaryDirectory

import pytest
from bs4 import BeautifulSoup
from nbformat import v4
from traitlets.config import Config

from nbconvert.exporters.html import HTMLExporter

from .base import ExportersTestsBase


class TestHTMLExporter(ExportersTestsBase):
    """Tests for HTMLExporter"""

    exporter_class = HTMLExporter  # type:ignore
    should_include_raw = ["html"]  # type:ignore

    def test_constructor(self):
        """
        Can a HTMLExporter be constructed?
        """
        HTMLExporter()

    def test_export(self):
        """
        Can a HTMLExporter export something?
        """
        (output, _resources) = HTMLExporter().from_filename(self._get_notebook())
        assert len(output) > 0

    def test_export_classic(self):
        """
        Can a HTMLExporter export using the 'classic' template?
        """
        (output, _resources) = HTMLExporter(template_name="classic").from_filename(
            self._get_notebook()
        )
        assert len(output) > 0

    def test_export_notebook(self):
        """
        Can a HTMLExporter export using the 'lab' template?
        """
        (output, _resources) = HTMLExporter(template_name="lab").from_filename(self._get_notebook())
        assert len(output) > 0

    def test_prompt_number(self):
        """
        Does HTMLExporter properly format input and output prompts?
        """
        no_prompt_conf = Config(
            {
                "TemplateExporter": {
                    "exclude_input_prompt": True,
                    "exclude_output_prompt": True,
                }
            }
        )
        exporter = HTMLExporter(config=no_prompt_conf, template_name="lab")
        (output, _resources) = exporter.from_filename(
            self._get_notebook(nb_name="prompt_numbers.ipynb")
        )
        in_regex = r"In&nbsp;\[(.*)\]:"
        out_regex = r"Out\[(.*)\]:"

        assert not re.findall(in_regex, output)
        assert not re.findall(out_regex, output)

    def test_png_metadata(self):
        """
        Does HTMLExporter with the 'classic' template treat pngs with width/height metadata correctly?
        """
        exporter = HTMLExporter(template_name="classic")
        with self.assertLogs(exporter.log, level="WARN") as log:
            (output, _resources) = exporter.from_filename(
                self._get_notebook(nb_name="pngmetadata.ipynb")
            )
            assert len(log.output) == 1
            assert "Alternative text is missing on 1 image(s)." in log.output[0]

        check_for_png = re.compile(
            r'<img alt="No description has been provided for this image"([^>]*?)>'
        )
        result = check_for_png.search(output)
        assert result
        attr_string = result.group(1)
        assert "width=" in attr_string
        assert "height=" in attr_string

    def test_javascript_output(self):
        nb = v4.new_notebook(
            cells=[
                v4.new_code_cell(
                    outputs=[
                        v4.new_output(
                            output_type="display_data",
                            data={"application/javascript": "javascript_output();"},
                        )
                    ]
                )
            ]
        )
        (output, _resources) = HTMLExporter(template_name="classic").from_notebook_node(nb)
        self.assertIn("javascript_output", output)

    def test_mermaid_output(self):
        nb = v4.new_notebook(
            cells=[
                v4.new_code_cell(
                    outputs=[
                        v4.new_output(
                            output_type="display_data",
                            data={"text/vnd.mermaid": "flowchart LR\na --> b"},
                        )
                    ]
                )
            ]
        )
        (output, _resources) = HTMLExporter(template_name="lab").from_notebook_node(nb)
        self.assertIn("""<div class="jp-Mermaid">""", output)
        self.assertIn("""<pre class="mermaid">""", output)

    def test_mermaid_output_escaped(self):
        nb = v4.new_notebook(
            cells=[
                v4.new_code_cell(
                    outputs=[
                        v4.new_output(
                            output_type="display_data",
                            data={
                                "text/vnd.mermaid": (
                                    "flowchart LR\na --> b\n</pre></div><script>alert(1)</script>"
                                )
                            },
                        )
                    ]
                )
            ]
        )
        for template_name in ("lab", "reveal"):
            (output, _resources) = HTMLExporter(
                template_name=template_name, sanitize_html=True
            ).from_notebook_node(nb)
            self.assertNotIn("<script>alert(1)</script>", output)
            self.assertIn(
                """<pre class="mermaid">\nflowchart LR\na --&gt; b\n"""
                """&lt;/pre&gt;&lt;/div&gt;&lt;script&gt;alert(1)&lt;/script&gt;\n</pre>""",
                output,
            )

    def test_mermaid_prerendered_output(self):
        nb = v4.new_notebook(
            cells=[
                v4.new_code_cell(
                    outputs=[
                        v4.new_output(
                            output_type="display_data",
                            data={
                                "image/svg+xml": "<svg></svg>",
                                "text/vnd.mermaid": "flowchart LR\na --> b",
                            },
                        )
                    ]
                )
            ]
        )
        (output, _resources) = HTMLExporter(template_name="lab").from_notebook_node(nb)
        self.assertNotIn("""<div class="jp-Mermaid">""", output)

    def test_attachments(self):
        (output, _resources) = HTMLExporter(template_name="classic").from_file(
            self._get_notebook(nb_name="attachment.ipynb")
        )
        check_for_png = re.compile(r'<img alt="image.png" src="([^"]*?)"/>')
        result = check_for_png.search(output)
        assert result
        self.assertTrue(result.group(1).strip().startswith("data:image/png;base64,iVBOR"))

        check_for_data = re.compile(r'<img alt="image.png" src="(?P<url>[^"]*?)"')
        results = check_for_data.findall(output)
        assert results[0] != results[1], "attachments only need to be unique within a cell"
        assert "image/svg" in results[1], "second image should use svg"

    def test_custom_filter_highlight_code(self):
        # Overwriting filters takes place at: Exporter.from_notebook_node
        nb = v4.new_notebook()
        nb.cells.append(v4.new_code_cell("some_text"))

        def custom_highlight_code(source, language="python", metadata=None):
            return source + " ADDED_TEXT"

        filters = {"highlight_code": custom_highlight_code}
        (output, _resources) = HTMLExporter(
            template_name="classic", filters=filters
        ).from_notebook_node(nb)
        self.assertTrue("ADDED_TEXT" in output)

    def test_basic_name(self):
        """
        Can a HTMLExporter export using the 'basic' template?
        """
        (output, _resources) = HTMLExporter(template_name="basic").from_filename(
            self._get_notebook()
        )
        assert len(output) > 0

    def test_javascript_injection(self):
        for template in ["lab", "classic", "reveal"]:
            (output, _resources) = HTMLExporter(template_name=template).from_filename(
                self._get_notebook("notebook_inject.ipynb")
            )

            # Check injection in the metadata.title of the Notebook
            assert "<script>alert('title')</script>" not in output

            # Check injection in the metadata.widgets of the Notebook
            assert "</script><script>alert('widgets')" not in output

            # Check injection in the cell.metadata.tags of the Notebook
            assert "<script>alert('cell_tag')</script>" not in output

            # Check injection in the cell.source of the Notebook
            assert "<script>alert('raw cell')</script>" not in output

            # Check injection in svg output
            assert "<script>alert('image/svg+xml output')</script>" not in output
            assert "<script>alert('svg_filename')</script>" not in output

            # Check injection in image filenames
            assert "<script>alert('png filenames')</script>" not in output
            assert "<script>alert('jpg filenames')</script>" not in output

            # Check injection in image data
            assert "<script>alert('image/png output')</script>" not in output
            assert "<script>alert('image/jpeg output')</script>" not in output

            # Check injection in image width/height
            assert "<script>alert('output.metadata.width png injection')</script>" not in output
            assert "<script>alert('output.metadata.height png injection')</script>" not in output

            # Check injection in widget view
            assert (
                "<script>alert('output.data.application/vnd.jupyter.widget-view+json injection')"
                not in output
            )

        # By design, text/html, text/markdown, application/javascript and markdown cells should allow
        # for JavaScript code execution
        for template in ["lab", "classic", "reveal"]:
            (output, _resources) = HTMLExporter(template_name=template).from_filename(
                self._get_notebook("notebook_inject.ipynb")
            )

            assert "<script>alert('markdown cell')</script>" in output
            assert "<script>alert('text/markdown output')</script>" in output
            assert "<script>alert('text/html output')</script>" in output
            assert "alert('application/javascript output')" in output

        # But it's an opt-out
        for template in ["lab", "classic", "reveal"]:
            (output, _resources) = HTMLExporter(
                template_name=template, sanitize_html=True
            ).from_filename(self._get_notebook("notebook_inject.ipynb"))

            assert "<script>alert('markdown cell')</script>" not in output
            assert "<script>alert('text/markdown output')</script>" not in output
            assert "<script>alert('text/html output')</script>" not in output
            assert "alert('application/javascript output')" not in output

    def test_image_metadata_attribute_injection(self):
        payload = "1 onerror=alert(document.domain)"
        nb = v4.new_notebook(
            cells=[
                v4.new_code_cell(
                    outputs=[
                        v4.new_output(
                            output_type="display_data",
                            data={"image/png": "AAAA"},
                            metadata={"width": payload, "height": payload},
                        ),
                        v4.new_output(
                            output_type="display_data",
                            data={"image/jpeg": "AAAA"},
                            metadata={"image/jpeg": {"width": payload, "height": payload}},
                        ),
                    ]
                )
            ]
        )
        for template in ["lab", "classic", "reveal"]:
            for sanitize_html in [False, True]:
                (output, _resources) = HTMLExporter(
                    template_name=template, sanitize_html=sanitize_html
                ).from_notebook_node(nb)
                imgs = BeautifulSoup(output, features="html.parser").find_all("img")
                assert len(imgs) == 2
                for img in imgs:
                    assert "onerror" not in img.attrs
                    assert img["width"] == payload
                    assert img["height"] == payload

    def test_language_code_not_set(self):
        (output, _resources) = HTMLExporter(template_name="classic").from_filename(
            self._get_notebook()
        )
        assert '<html lang="en">' in output

    def test_set_language_code(self):
        exporter = HTMLExporter(template_name="classic", language_code="fr")
        (output, _resources) = exporter.from_filename(self._get_notebook())
        assert '<html lang="fr">' in output

    def test_language_code_error(self):
        with self.assertLogs(level="WARN") as log:
            exporter = HTMLExporter(template_name="classic", language_code="zz")
            assert len(log.output) == 1
            assert '"zz" is not an ISO 639-1 language code.' in log.output[0]
        (output, _resources) = exporter.from_filename(self._get_notebook())

        assert '<html lang="en">' in output

    def test_embed_images_path_traversal_blocked(self):
        """Path traversal in image src should be blocked when embed_images=True"""
        with TemporaryDirectory() as parent_dir:
            # Create a secret file that an attacker would try to exfiltrate
            secret_content = b"SUPERSECRETCONTENT"
            with open(os.path.join(parent_dir, "secret.txt"), "wb") as f:
                f.write(secret_content)

            # Create a temp subdirectory to serve as the notebook's working path
            with TemporaryDirectory(dir=parent_dir) as notebook_dir:
                # Build a notebook with path traversal image references
                nb = v4.new_notebook()
                nb.cells.append(v4.new_markdown_cell("![exfil](../secret.txt)"))
                nb.cells.append(v4.new_markdown_cell('<img src="../secret.txt" alt="exfil"/>'))

                exporter = HTMLExporter()
                exporter.embed_images = True
                html, _ = exporter.from_notebook_node(
                    nb, resources={"metadata": {"path": notebook_dir}}
                )

                # The secret content must NOT appear as base64 in the output
                target_b64 = base64.b64encode(secret_content).decode()
                self.assertNotIn(target_b64, html)


@pytest.mark.parametrize(
    ("lexer_options"),
    [
        {"stripall": True},
        {"stripall": False},
        {},
    ],
)
def test_syntax_highlight_leading_whitespace(lexer_options):
    """Test that syntax highlight doesn't strip leading spaces."""
    nb = v4.reads(r"""
{
 "cells": [
  {
   "cell_type": "markdown",
   "id": "29da71a9-ae40-4098-8c3b-31a98e79fc12",
   "metadata": {},
   "source": [
    "```APL\n",
    "      1+2×⍳3\n",
    "3 5 7\n",
    "```\n",
    "\n",
    "```\n",
    "      1+2×⍳3\n",
    "3 5 7\n",
    "```"
   ]
  }
 ],
 "metadata": {},
 "nbformat": 4,
 "nbformat_minor": 5
}
    """)
    output, _ = HTMLExporter(lexer_options=lexer_options).from_notebook_node(nb)
    # Check that the second code block has the leading spaces
    assert "<pre><code>      1+2×⍳3\n3 5 7\n</code></pre>" in output

    if lexer_options.get("stripall"):
        # Check that the APL-formatted code block has leading spaces stripped
        assert '<span class="w">      </span>' not in output
    else:
        # Check that the APL-formatted code block has the leading spaces
        assert '<span class="w">      </span>' in output


# SHA-256 digests of the exact files served by these pinned CDN URLs, cross-checked
# against the sha512 values published by cdnjs itself:
# https://api.cdnjs.com/libraries/jquery/2.0.3
# https://api.cdnjs.com/libraries/require.js/2.1.10
# https://api.cdnjs.com/libraries/mathjax/2.7.7
JQUERY_CDN_URL = "https://cdnjs.cloudflare.com/ajax/libs/jquery/2.0.3/jquery.min.js"
JQUERY_CDN_SHA256 = "sha256-pXtSQrmprcTB74RsNlFHuJxHK5zXcPrOMx78uWU0ayU="
REQUIRE_JS_CDN_URL = "https://cdnjs.cloudflare.com/ajax/libs/require.js/2.1.10/require.min.js"
REQUIRE_JS_CDN_SHA256 = "sha256-tpTnwzCp6VMSdSv3Apnsnt/MQh8OASQVQmy6Bsg1N+4="
MATHJAX_CDN_URL = (
    "https://cdnjs.cloudflare.com/ajax/libs/mathjax/2.7.7/latest.js?config=TeX-AMS_CHTML-full,Safe"
)
MATHJAX_CDN_SHA256 = "sha256-kZafAc6mZvK3W3v1pHOcUix30OHQN6pU/NO2oFkqZVw="


@pytest.mark.parametrize(
    ("template_name", "cdn_scripts"),
    [
        ("lab", {REQUIRE_JS_CDN_URL: REQUIRE_JS_CDN_SHA256, MATHJAX_CDN_URL: MATHJAX_CDN_SHA256}),
        (
            "classic",
            {
                JQUERY_CDN_URL: JQUERY_CDN_SHA256,
                REQUIRE_JS_CDN_URL: REQUIRE_JS_CDN_SHA256,
                MATHJAX_CDN_URL: MATHJAX_CDN_SHA256,
            },
        ),
        (
            "reveal",
            {
                JQUERY_CDN_URL: JQUERY_CDN_SHA256,
                REQUIRE_JS_CDN_URL: REQUIRE_JS_CDN_SHA256,
                MATHJAX_CDN_URL: MATHJAX_CDN_SHA256,
            },
        ),
    ],
)
def test_cdn_scripts_include_subresource_integrity(template_name, cdn_scripts):
    """Exported CDN script tags carry SRI hashes and a CORS attribute."""
    nb = v4.new_notebook(cells=[v4.new_code_cell("1")])
    output, _ = HTMLExporter(template_name=template_name).from_notebook_node(nb)
    script_tags = re.findall(r"<script\b[^>]*>", output)

    for url, integrity in cdn_scripts.items():
        matching_tags = [tag for tag in script_tags if f'src="{url}"' in tag]
        assert len(matching_tags) == 1, f"expected one script tag for {url}, got {matching_tags}"
        assert f'integrity="{integrity}"' in matching_tags[0]
        assert 'crossorigin="anonymous"' in matching_tags[0]


def test_custom_cdn_url_does_not_reuse_default_integrity():
    """Overriding a CDN URL must not leave a hash for a different resource behind."""
    custom_url = "https://example.com/require.min.js"
    nb = v4.new_notebook(cells=[v4.new_code_cell("1")])
    output, _ = HTMLExporter(template_name="lab", require_js_url=custom_url).from_notebook_node(nb)
    script_tags = re.findall(r"<script\b[^>]*>", output)
    custom_tags = [tag for tag in script_tags if f'src="{custom_url}"' in tag]

    assert len(custom_tags) == 1
    assert "integrity=" not in custom_tags[0]
    assert "crossorigin=" not in custom_tags[0]
    # Other built-in CDN scripts stay protected.
    mathjax_tags = [tag for tag in script_tags if f'src="{MATHJAX_CDN_URL}"' in tag]
    assert len(mathjax_tags) == 1
    assert f'integrity="{MATHJAX_CDN_SHA256}"' in mathjax_tags[0]
