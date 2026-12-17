"""The answer sets that CI renders and builds cover every choice that changes what a stamp carries (#10)."""

import json
import unittest

import support

ANSWER_SETS = support.ROOT / "scripts" / "scaffold" / "answer-sets"


# The questions whose answers change the files of a stamp, which each answer set states rather than leaving to a default.
COVERED = ["blog_hosting", "blog_comments", "blog_docs", "blog_sections"]


def answer_sets() -> dict[str, dict]:
    """Return each answer set of scripts/scaffold/answer-sets/ by its file name."""
    return {path.name: json.loads(path.read_text()) for path in sorted(ANSWER_SETS.glob("*.json"))}


class CoverageTest(unittest.TestCase):
    def setUp(self):
        self.sets = answer_sets()

    def test_each_answer_set_states_the_covered_questions(self):
        self.assertNotEqual(self.sets, {})
        for name, answers in self.sets.items():
            with self.subTest(answer_set=name):
                self.assertEqual([question for question in COVERED if question not in answers], [])

    def test_every_hosting_target_has_an_answer_set(self):
        hosted = {answers.get("blog_hosting") for answers in self.sets.values()}
        self.assertEqual(set(support.choice_values("blog_hosting")) - hosted, set())

    def test_every_comment_provider_and_none_have_an_answer_set(self):
        providers = {answers.get("blog_comments") for answers in self.sets.values()}
        self.assertEqual(set(support.choice_values("blog_comments")) - providers, set())

    def test_the_docs_section_on_and_off_have_an_answer_set(self):
        self.assertEqual({answers.get("blog_docs") for answers in self.sets.values()}, {True, False})

    def test_an_answer_set_takes_the_default_of_each_covered_question(self):
        # The route plan (#33) holds for a stamp with the default answers.
        defaults = {
            "blog_hosting": "netlify",
            "blog_comments": "",
            "blog_docs": False,
            "blog_sections": support.DEFAULT_SECTIONS,
        }
        matching = [name for name, answers in self.sets.items() if {key: answers.get(key) for key in COVERED} == defaults]
        self.assertNotEqual(matching, [], f"no answer set states the defaults {defaults}")

    def test_each_optional_section_is_on_in_an_answer_set_and_off_in_another(self):
        for section in support.choice_values("blog_sections"):
            with self.subTest(section=section):
                on = [name for name, answers in self.sets.items() if section in answers.get("blog_sections", [])]
                off = [name for name, answers in self.sets.items() if section not in answers.get("blog_sections", [])]
                self.assertNotEqual(on, [], f"no answer set has the section {section}")
                self.assertNotEqual(off, [], f"every answer set has the section {section}")


class RenderTest(support.StampTestCase, unittest.TestCase):
    def test_copier_renders_each_answer_set(self):
        sets = answer_sets()
        self.assertNotEqual(sets, {})
        for name in sets:
            with self.subTest(answer_set=name):
                stamp = self.stamp(name.removesuffix(".json"), **json.loads((ANSWER_SETS / name).read_text()))
                self.assertTrue((stamp / support.ANSWERS_FILE).is_file())


if __name__ == "__main__":
    unittest.main()
