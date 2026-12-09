"""Unit tests for hook.short and hook.tool_detail.

Importing hook.py only defines helpers. The session hook runs under
__main__, so a normal import does not read stdin or write session files.
"""

import sys
import unittest
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])
if sys.path[0] != ROOT:
    sys.path.insert(0, ROOT)

import hook

ELLIPSIS = "\u2026"


class ShortTests(unittest.TestCase):
    def test_strips_tags(self):
        text = 'see <pasted_content path="x">the text</pasted_content> here'
        self.assertEqual(hook.short(text), "see the text here")
        # A tag is replaced by a space, not deleted, so words stay apart.
        self.assertEqual(hook.short("foo<b>bar"), "foo bar")

    def test_collapses_whitespace(self):
        self.assertEqual(hook.short("  alpha \n\t beta   gamma  "), "alpha beta gamma")

    def test_truncates_at_limit(self):
        # Default limit is 80: keep 79 characters, then the ellipsis.
        self.assertEqual(hook.short("a" * 81), "a" * 79 + ELLIPSIS)
        self.assertEqual(len(hook.short("a" * 81)), 80)
        self.assertEqual(hook.short("a" * 11, 10), "a" * 9 + ELLIPSIS)

    def test_short_input_unchanged(self):
        self.assertEqual(hook.short("hello"), "hello")
        self.assertEqual(hook.short(""), "")
        # Exactly at the limit, including the default of 80.
        self.assertEqual(hook.short("a" * 80), "a" * 80)
        self.assertEqual(hook.short("abcde", 10), "abcde")


class ToolDetailTests(unittest.TestCase):
    def test_description(self):
        self.assertEqual(
            hook.tool_detail("Bash", {"description": "list files"}),
            "Bash: list files",
        )

    def test_command(self):
        self.assertEqual(
            hook.tool_detail("Bash", {"command": "ls -la"}),
            "Bash: ls -la",
        )

    def test_file_path(self):
        self.assertEqual(
            hook.tool_detail("Read", {"file_path": "/Users/me/proj/hook.py"}),
            "Read: hook.py",
        )

    def test_pattern(self):
        self.assertEqual(
            hook.tool_detail("Grep", {"pattern": "def short"}),
            "Grep: def short",
        )

    def test_url(self):
        self.assertEqual(
            hook.tool_detail("WebFetch", {"url": "https://example.com/a"}),
            "WebFetch: https://example.com/a",
        )

    def test_prompt(self):
        self.assertEqual(
            hook.tool_detail("Agent", {"prompt": "summarize the diff"}),
            "Agent: summarize the diff",
        )

    def test_unknown_tool_or_missing_fields(self):
        self.assertEqual(hook.tool_detail("Mystery", {}), "Mystery")
        self.assertEqual(hook.tool_detail("Mystery", None), "Mystery")
        self.assertEqual(hook.tool_detail("Mystery", {"other": "value"}), "Mystery")

    def test_skips_blank_fields(self):
        # Empty and missing values are skipped; the next filled field is used.
        self.assertEqual(
            hook.tool_detail(
                "Read",
                {"description": "", "command": None, "file_path": "/tmp/hook.py"},
            ),
            "Read: hook.py",
        )

    def test_prefers_earlier_field(self):
        detail = hook.tool_detail(
            "Bash",
            {
                "description": "list files",
                "command": "ls -la",
                "file_path": "/tmp/out.txt",
                "pattern": "x",
                "url": "https://example.com",
                "prompt": "go",
            },
        )
        self.assertEqual(detail, "Bash: list files")

    def test_truncates_value_at_60(self):
        self.assertEqual(
            hook.tool_detail("Bash", {"command": "x" * 61}),
            "Bash: " + "x" * 59 + ELLIPSIS,
        )


if __name__ == "__main__":
    unittest.main()
