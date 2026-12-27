"""A pandoc filter used in converting notebooks to Latex.
Converts links between notebooks to Latex cross-references.
"""

import re
from html.parser import HTMLParser

from pandocfilters import (  # type:ignore[import-untyped]
    Header,
    RawBlock,
    RawInline,
    applyJSONFilters,
    stringify,
    walk,
)


def _label(fragment):
    return re.sub(r"[^\w-]+", "", fragment.lower())


class _AnchorParser(HTMLParser):
    """Read the identifiers on an HTML anchor in a Pandoc raw inline."""

    def __init__(self):
        super().__init__()
        self.labels = set()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for name, value in attrs:
                if name in {"id", "name"} and value and (label := _label(value)):
                    self.labels.add(label)


def _anchor_labels(key, val):
    if key == "RawInline" and val[0] == "html" and val[1][:2].lower() == "<a":
        parser = _AnchorParser()
        parser.feed(val[1])
        return parser.labels
    return ()


def resolve_references(source):
    """
    This applies the resolve_one_reference to the text passed in via the source argument.

    This expects content in the form of a string encoded JSON object as represented
    internally in ``pandoc``.
    """
    return applyJSONFilters([resolve_one_reference], source)


def resolve_one_reference(key, val, fmt, meta):
    """
    This takes a tuple of arguments that are compatible with ``pandocfilters.walk()`` that
    allows identifying hyperlinks in the document and transforms them into valid LaTeX
    \\hyperref{} calls so that linking to headers between cells is possible.

    See the documentation in ``pandocfilters.walk()`` for further information on the meaning
    and specification of ``key``, ``val``, ``fmt``, and ``meta``.
    """

    if key == "Header":
        # Give the section additional labels after the heading, keeping them
        # out of the title that LaTeX copies to the table of contents.
        level, attr, inlines = val
        labels = set()

        def collect_anchors(key, val, fmt, meta):
            if anchors := _anchor_labels(key, val):
                labels.update(anchors)
                return []
            return None

        title = walk(inlines, collect_anchors, fmt, meta)
        if labels:
            labels.discard(attr[0])  # Pandoc already labels the heading.
            return [Header(level, attr, title)] + [
                RawBlock("tex", rf"\label{{{label}}}") for label in sorted(labels)
            ]

    if anchors := _anchor_labels(key, val):
        # A standalone anchor needs a destination of its own.
        targets = "".join(rf"\label{{{label}}}" for label in sorted(anchors))
        return RawInline("tex", r"\phantomsection" + targets)

    if key == "Link":
        text = stringify(val[1])
        target = val[2][0]
        m = re.match(r"#(.+)$", target)
        if m:
            label = _label(m.group(1))
            text = re.sub(r"_", r"\_", text)  # Escape underscores in display text
            return RawInline("tex", rf"\hyperref[{label}]{{{text}}}")
    return None
    # Other elements will be returned unchanged.
