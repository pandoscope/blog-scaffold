"""The readme of the self-healing links shows the front matter that generate-ids reads (#50)."""

import re
import unittest

import support

README = support.TEMPLATE / "docs" / "README-PURL.md"


class PurlReadmeTest(unittest.TestCase):
    @unittest.expectedFailure
    def test_the_example_of_a_publication_gives_the_doi_under_hugoblox_ids(self):
        readme = README.read_text()
        example = re.search(r"\*\*For publications with DOIs\*\*.*?```yaml\n(.*?)```", readme, re.S)
        self.assertIsNotNone(example, readme)
        front_matter = example.group(1)
        self.assertEqual(support.yaml_scalar(front_matter, "hugoblox.ids.doi"), "10.5555/EXAMPLE.12345678")
        self.assertNotIn("doi", support.top_level_keys(front_matter))


if __name__ == "__main__":
    unittest.main()
