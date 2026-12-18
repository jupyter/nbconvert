"""
Contains Stdout writer
"""

# Copyright (c) Jupyter Development Team.
# Distributed under the terms of the Modified BSD License.

import sys

from nbconvert.utils import io

from .base import WriterBase


class StdoutWriter(WriterBase):
    """Consumes output from nbconvert export...() methods and writes to the
    stdout stream."""

    def write(self, output, resources, **kw):
        """
        Write text as UTF-8 and binary exports unchanged.

        See base for more...
        """
        if isinstance(output, str):
            stream = io.unicode_std_stream()
        else:
            stream = getattr(sys.stdout, "buffer", sys.stdout)
        stream.write(output)
