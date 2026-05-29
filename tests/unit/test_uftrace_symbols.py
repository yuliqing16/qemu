#!/usr/bin/env python3
#
# Regression tests for contrib/plugins/uftrace_symbols.py
#
# Copyright 2026 Linaro Ltd
#
# SPDX-License-Identifier: GPL-2.0-or-later

import os
import sys
import unittest
from unittest.mock import patch

# Make the contrib module importable.
sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), '..', '..', 'contrib', 'plugins'))
import uftrace_symbols as ufs


class TestFindSymbolsLocations(unittest.TestCase):
    """Regression tests for find_symbols_locations().

    Commit 068076d4df fixed a bug where addr2line returning '?' for a
    missing source line was not converted to the integer 0, which broke
    consumers that expect numeric line values.
    """

    @staticmethod
    def _make_symbols(n):
        return [ufs.Symbol(f'sym{i}', 0x1000 + i, 4) for i in range(n)]

    def _run_with_addr2line_output(self, addr2line_output, symbols):
        with patch('uftrace_symbols.subprocess.check_output',
                   return_value=addr2line_output):
            ufs.find_symbols_locations('dummy_elf', symbols)
        return symbols

    def test_missing_line_returns_zero(self):
        """addr2line '?' line must be replaced with integer 0."""
        symbols = self._make_symbols(1)
        self._run_with_addr2line_output('/src/foo.c:?', symbols)
        self.assertEqual(symbols[0].file, '/src/foo.c')
        self.assertEqual(symbols[0].line, 0)
        self.assertIsInstance(symbols[0].line, int)

    def test_normal_line_parsed_as_int(self):
        """A normal numeric line must be stored as an integer."""
        symbols = self._make_symbols(1)
        self._run_with_addr2line_output('/src/bar.c:42', symbols)
        self.assertEqual(symbols[0].file, '/src/bar.c')
        self.assertEqual(symbols[0].line, 42)
        self.assertIsInstance(symbols[0].line, int)

    def test_discriminator_stripped(self):
        """Discriminator suffix must be stripped, keeping only the line."""
        symbols = self._make_symbols(1)
        self._run_with_addr2line_output('/src/baz.c:10 (discriminator 3)',
                                        symbols)
        self.assertEqual(symbols[0].file, '/src/baz.c')
        self.assertEqual(symbols[0].line, 10)

    def test_multiple_symbols_mixed(self):
        """Mix of normal, missing, and discriminator lines."""
        symbols = self._make_symbols(3)
        addr2line_output = '\n'.join([
            '/src/a.c:100',
            '/src/b.c:?',
            '/src/c.c:7 (discriminator 1)',
        ])
        self._run_with_addr2line_output(addr2line_output, symbols)

        self.assertEqual(symbols[0].line, 100)
        self.assertEqual(symbols[1].line, 0)
        self.assertIsInstance(symbols[1].line, int)
        self.assertEqual(symbols[2].line, 7)


class TestGenerateDebugFile(unittest.TestCase):
    """Verify generate_debug_file with missing source-line data."""

    def test_debug_output_with_zero_line(self):
        """A symbol whose line is 0 must produce 'L: 0 ...' in the output."""
        sym = ufs.Symbol('func', 0x2000, 8)
        sym.set_loc('/src/foo.c', 0)

        dbg_line = f'L: {sym.line} {sym.file}'
        self.assertEqual(dbg_line, 'L: 0 /src/foo.c')


if __name__ == '__main__':
    unittest.main()
