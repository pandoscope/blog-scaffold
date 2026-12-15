"""Only files that need a variable are Jinja templates, and Hugo's delimiters stay apart from Jinja's (#7)."""

import re
import unittest

import support

JINJA_FILES = sorted(support.TEMPLATE.rglob("*.jinja"))
RAW = re.compile(r"\{%-?\s*raw\s*-?%\}.*?\{%-?\s*endraw\s*-?%\}", re.S)
EXPRESSION = re.compile(r"\{\{(.*?)\}\}", re.S)
COPIER_NAME = re.compile(r"\b(blog_\w+|_copier_\w+)\b")
# How a Hugo action opens: a shortcode call, a field or variable, a comment, or one of the template's actions.
HUGO_ACTION = re.compile(
    r"^-?\s*(%|<|\.|\$|/\*|(partial|partialCached|relref|ref|range|with|end|define|block|template|i18n|T)\b)"
)
# A Hugo tag: an action or a shortcode call, as the raw blocks of a .jinja file hold it.
HUGO_TAG = re.compile(r"\{\{[%<].*?[%>]\}\}|\{\{-?\s*[.$].*?\}\}", re.S)


def outside_raw(text: str) -> str:
    return RAW.sub("", text)


def stamped(path):
    """The path in a stamp of a .jinja file of template/."""
    return path.relative_to(support.TEMPLATE).with_suffix("")


class SuffixTest(unittest.TestCase):
    def test_the_scaffold_has_jinja_files(self):
        self.assertNotEqual(JINJA_FILES, [])

    def test_each_jinja_file_uses_a_variable(self):
        unused = [
            path.relative_to(support.ROOT).as_posix()
            for path in JINJA_FILES
            if not COPIER_NAME.search(path.name) and not COPIER_NAME.search(outside_raw(path.read_text()))
        ]
        self.assertEqual(unused, [])

    def test_no_other_file_names_a_variable_in_a_jinja_tag(self):
        named = [
            path.relative_to(support.ROOT).as_posix()
            for path in support.TEMPLATE.rglob("*")
            if path.is_file()
            and path.suffix != ".jinja"
            and re.search(r"\{[{%][^}]*\bblog_\w+", path.read_text(errors="replace"))
        ]
        self.assertEqual(named, [])


class DelimiterTest(support.StampTestCase, unittest.TestCase):
    def test_hugo_actions_in_jinja_files_sit_in_raw_blocks(self):
        leaked = [
            f"{path.relative_to(support.ROOT).as_posix()}: {{{{{expression}}}}}"
            for path in JINJA_FILES
            for expression in EXPRESSION.findall(outside_raw(path.read_text()))
            if HUGO_ACTION.match(expression.strip())
        ]
        self.assertEqual(leaked, [])

    def test_a_stamp_keeps_each_hugo_tag_of_a_jinja_file(self):
        stamp = self.stamp(blog_sections=["projects", "publications"])
        missing = []
        for path in JINJA_FILES:
            if COPIER_NAME.search(path.name):
                continue
            rendered = (stamp / stamped(path)).read_text()
            for block in RAW.findall(path.read_text()):
                missing += [f"{stamped(path)}: {tag}" for tag in HUGO_TAG.findall(block) if tag not in rendered]
        self.assertEqual(missing, [])

    def test_the_home_page_keeps_its_relref_shortcodes(self):
        home = (self.stamp() / "content" / "_index.md").read_text()
        self.assertIn('{{% relref "/posts/example-post-part-one" %}}', home)


class ReadmeTest(unittest.TestCase):
    def test_the_readme_says_once_that_this_is_a_copier_template(self):
        readme = (support.ROOT / "README.md").read_text()
        said = re.findall(r"a Copier template, not a GitHub template repository", readme, re.I)
        self.assertEqual(len(said), 1)


if __name__ == "__main__":
    unittest.main()
