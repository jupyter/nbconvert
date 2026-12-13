"""
Module with tests for stdout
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

import sys
from contextlib import redirect_stdout
from io import BytesIO, StringIO, TextIOWrapper

from nbconvert.writers.stdout import StdoutWriter
from tests.base import TestsBase

# -----------------------------------------------------------------------------
# Class
# -----------------------------------------------------------------------------


class TestStdout(TestsBase):
    """Contains test functions for stdout.py"""

    def test_output(self):
        """Test stdout writer output."""

        # Capture the stdout.  Remember original.
        stdout = sys.stdout
        stream = StringIO()
        sys.stdout = stream

        # Create stdout writer, test output
        writer = StdoutWriter()
        writer.write("ax", {"b": "c"})
        output = stream.getvalue()
        self.fuzzy_compare(output, "ax")

        # Revert stdout
        sys.stdout = stdout

    def test_binary_output(self):
        """Binary exports must bypass stdout's text encoder."""
        output = b"%PDF-1.7\n%\xff\x00\x80\n"
        with TextIOWrapper(BytesIO(), encoding="ascii") as stream, redirect_stdout(stream):
            StdoutWriter().write(output, {})
            assert stream.buffer.getvalue() == output

    def test_redirected_binary_output(self):
        """A binary stream can also be used directly as stdout."""
        with redirect_stdout(BytesIO()) as stream:
            StdoutWriter().write(b"\x89PNG\r\n", {})
            assert stream.getvalue() == b"\x89PNG\r\n"
