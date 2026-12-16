"""copier.yml: questions under the prefix blog_, an answers file of its own, and a stamp that layers over the agentic stamp (#7)."""

import filecmp
import re
import shutil
import subprocess
import unittest

import support

# The questions #7 names: site title, base URL, description, author or organisation, repository,
# theme colour and mode, font, comments with the giscus values, analytics, languages, sections,
# hosting target, content licence, the docs section of #8 and its docs sources of #9.
NAMED = {
    "blog_title",
    "blog_base_url",
    "blog_description",
    "blog_author",
    "blog_identity_type",
    "blog_repository",
    "blog_theme_color",
    "blog_theme_mode",
    "blog_font",
    "blog_comments",
    "blog_giscus_repo",
    "blog_giscus_repo_id",
    "blog_giscus_category",
    "blog_giscus_category_id",
    "blog_analytics",
    "blog_analytics_id",
    "blog_languages",
    "blog_sections",
    "blog_hosting",
    "blog_content_licence",
    "blog_docs",
    "blog_docs_sources",
}


class QuestionsTest(unittest.TestCase):
    def test_every_question_has_the_blog_prefix(self):
        names = support.questions()
        self.assertNotEqual(names, [])
        self.assertEqual([name for name in names if not name.startswith("blog_")], [])

    def test_asks_each_question_the_ticket_names(self):
        self.assertEqual(NAMED - set(support.questions()), set())

    def test_renders_the_template_directory(self):
        self.assertRegex(support.COPIER_YML.read_text(), r"(?m)^_subdirectory: template$")


class AnswersFileTest(support.StampTestCase, unittest.TestCase):
    def test_a_stamp_records_its_answers_in_a_file_of_its_own(self):
        stamp = self.stamp(blog_theme_mode="light")
        answers = (stamp / support.ANSWERS_FILE).read_text()
        self.assertIn("blog_theme_mode: light", answers)
        self.assertIn("blog_title: Example Blog", answers)
        self.assertFalse((stamp / ".copier-answers.yml").exists())

    def test_the_answers_file_names_no_agentic_answer(self):
        answers = (self.stamp() / support.ANSWERS_FILE).read_text()
        self.assertEqual(re.findall(r"(?m)^agentic_\w+", answers), [])


class LayeringTest(support.StampTestCase, unittest.TestCase):
    def agentic_stamp(self):
        """Copy the files of this repository outside template/, an agentic stamp, to a new directory; return it."""
        dest = self.work / "repo"
        listed = subprocess.run(
            ["git", "-C", str(support.ROOT), "ls-files", "-z"], capture_output=True, text=True, check=True
        ).stdout
        for name in filter(None, listed.split("\0")):
            if name.startswith("template/") or not (support.ROOT / name).is_file():
                continue
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(support.ROOT / name, dest / name)
        return dest

    def test_a_stamp_over_the_agentic_stamp_changes_none_of_its_files(self):
        repo = self.agentic_stamp()
        before = self.work / "before"
        shutil.copytree(repo, before)
        self.stamp("repo")
        changed = [
            path.relative_to(before).as_posix()
            for path in before.rglob("*")
            if path.is_file() and not filecmp.cmp(path, repo / path.relative_to(before), shallow=False)
        ]
        self.assertEqual(changed, [])
        self.assertTrue((repo / ".copier-answers.agentic.yml").is_file())
        self.assertTrue((repo / support.ANSWERS_FILE).is_file())
        self.assertTrue((repo / "config" / "_default" / "hugo.yaml").is_file())


class ValidationTest(support.StampTestCase, unittest.TestCase):
    def refuses(self, **answers):
        with self.assertRaises(support.StampError) as caught:
            self.stamp(**answers)
        return str(caught.exception)

    def test_refuses_a_base_url_without_a_scheme(self):
        self.refuses(blog_base_url="example.org/")

    def test_refuses_a_base_url_without_a_trailing_slash(self):
        self.refuses(blog_base_url="https://example.org")

    def test_refuses_a_theme_colour_that_is_no_hex_colour(self):
        self.refuses(blog_theme_color="orange")

    def test_refuses_giscus_without_its_values(self):
        self.refuses(blog_comments="giscus")

    def test_refuses_analytics_without_an_id(self):
        self.refuses(blog_analytics="plausible")

    def test_refuses_two_languages_with_one_key(self):
        self.refuses(blog_languages="en-us, en-gb")

    def test_refuses_an_empty_title(self):
        self.refuses(blog_title="")

    def test_refuses_docs_sources_that_are_no_list(self):
        self.refuses(blog_docs=True, blog_docs_sources="https://github.com/acme/tool")

    def test_refuses_a_docs_source_that_is_no_mapping(self):
        self.refuses(blog_docs=True, blog_docs_sources=["https://github.com/acme/tool"])


if __name__ == "__main__":
    unittest.main()
