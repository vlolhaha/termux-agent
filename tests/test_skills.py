import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from skills import SkillManager


class SkillManagerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.skills = self.root / "skills"
        self.skills.mkdir()
        (self.skills / "nested").mkdir()
        (self.skills / "nested" / "SKILL.md").write_text(
            "---\nname: nested-skill\ndescription: Does nested work\n---\n\n# Body\nUse it.\n",
            encoding="utf-8",
        )
        (self.skills / "toppath.md").write_text(
            "---\nname: frontmatter-name\ndescription: Top level\n---\nBody line\n",
            encoding="utf-8",
        )
        (self.skills / "plain.md").write_text("No frontmatter here.\nSecond line\n", encoding="utf-8")
        (self.skills / "empty-body.md").write_text(
            "---\nname: empty-body\ndescription: Meta description wins\n---\n",
            encoding="utf-8",
        )
        # SKILL.md without a name in frontmatter falls back to the folder name.
        (self.skills / "folder-name").mkdir()
        (self.skills / "folder-name" / "SKILL.md").write_text(
            "---\ndescription: Folder fallback\n---\nBody\n", encoding="utf-8",
        )
        self.manager = SkillManager(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_names_and_descriptions(self):
        names = {s["name"] for s in self.manager.list()}
        self.assertEqual(names, {
            "nested-skill", "frontmatter-name", "plain", "empty-body", "folder-name",
        })
        self.assertEqual(self.manager.get("frontmatter-name")["description"], "Top level")
        self.assertIsNone(self.manager.get("toppath"))
        self.assertEqual(self.manager.get("plain")["description"], "No frontmatter here.")
        body = self.manager.get("empty-body")
        self.assertEqual(body["description"], "Meta description wins")
        self.assertEqual(body["content"], "")
        self.assertEqual(self.manager.get("frontmatter-name")["name"], "frontmatter-name")

    def test_case_insensitive_lookup_and_load(self):
        self.assertIsNotNone(self.manager.get("NESTED-SKILL"))
        text = self.manager.load("nested-skill")
        self.assertIn("# Skill: nested-skill", text)
        self.assertIn("Use it.", text)
        self.assertNotIn("description:", text)

    def test_missing_skill_lists_available(self):
        text = self.manager.load("does-not-exist")
        self.assertIn("not found", text)
        self.assertIn("nested-skill", text)

    def test_index_and_reload(self):
        index = self.manager.index()
        self.assertIn("`skill` tool", index)
        self.assertIn("- nested-skill: Does nested work", index)
        (self.skills / "later.md").write_text("Later skill\n", encoding="utf-8")
        self.assertIsNone(self.manager.get("later"))
        self.manager.reload()
        self.assertIsNotNone(self.manager.get("later"))

    def test_empty_index(self):
        empty = tempfile.TemporaryDirectory()
        try:
            manager = SkillManager(Path(empty.name))
            self.assertEqual(manager.index(), "")
            self.assertEqual(manager.list(), [])
        finally:
            empty.cleanup()


if __name__ == "__main__":
    unittest.main()
