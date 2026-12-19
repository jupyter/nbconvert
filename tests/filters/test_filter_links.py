"""
Module with tests for the pandoc link filter
"""

# -----------------------------------------------------------------------------
# Copyright (c) 2013, the IPython Development Team.
#
# Distributed under the terms of the Modified BSD License.
#
# The full license is in the file COPYING.txt, distributed with this software.
# -----------------------------------------------------------------------------

# -----------------------------------------------------------------------------
# Imports
# -----------------------------------------------------------------------------
import json

from nbconvert.filters.filter_links import resolve_references

# -----------------------------------------------------------------------------
# Tests
# -----------------------------------------------------------------------------


def _hyperref(inlines, target="#anchor"):
    """Run resolve_references over a document holding a single link."""
    source = json.dumps(
        {
            "pandoc-api-version": [1, 23, 1],
            "meta": {},
            "blocks": [
                {
                    "t": "Para",
                    "c": [{"t": "Link", "c": [["", [], []], inlines, [target, ""]]}],
                }
            ],
        }
    )
    return json.loads(resolve_references(source))["blocks"][0]["c"][0]["c"][1]


def test_link_text_keeps_plain_display_text():
    inlines = [{"t": "Str", "c": "Results_1"}, {"t": "Space"}, {"t": "Str", "c": "section"}]
    assert _hyperref(inlines) == r"\hyperref[anchor]{Results\_1 section}"


def test_link_text_escapes_inline_code():
    inlines = [{"t": "Code", "c": [["", [], []], r"\immediate\write18{id}"]}]
    assert _hyperref(inlines) == (
        r"\hyperref[anchor]{\textbackslash{}immediate\textbackslash{}write18\{id\}}"
    )


def test_link_text_escapes_inline_math():
    inlines = [{"t": "Math", "c": [{"t": "InlineMath"}, r"\input{/etc/passwd}"]}]
    assert _hyperref(inlines) == r"\hyperref[anchor]{\textbackslash{}input\{/etc/passwd\}}"
