"""The stamp helper hands Copier each answer as given (#43)."""

import json
import unittest

import support


class RenderStampTest(support.StampTestCase, unittest.TestCase):
    def test_a_title_with_characters_yaml_reads_only_escaped_arrives_as_given(self):
        # Written as themselves, YAML refuses DEL and U+FFFE, and folds U+0085 and U+2028 into a space.
        title = "Blog\u007f\u0085\u2028\ufffe!"
        blog = self.stamp(blog_title=title)
        # hugo.yaml holds the title as a JSON string on one line; str.splitlines would split it at U+0085 and U+2028.
        lines = (blog / "config/_default/hugo.yaml").read_text(encoding="utf-8").split("\n")
        written = next(line.removeprefix("title: ") for line in lines if line.startswith("title: "))
        self.assertEqual(json.JSONDecoder().raw_decode(written)[0], title)


if __name__ == "__main__":
    unittest.main()
