import glob
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
SCRIPTS = [ROOT / "install.sh", ROOT / "fetch_animations.sh"]


class InstallScriptTest(unittest.TestCase):
    def test_every_copied_file_is_in_the_repo(self):
        text = (ROOT / "install.sh").read_text()
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("cp "):
                source = line.split()[1].strip('"')
                self.assertTrue(glob.glob(str(ROOT / source)), f"install.sh copies {source}, not in the repo")

    def test_copies_the_animations_of_the_repo(self):
        lines = [l.strip() for l in (ROOT / "install.sh").read_text().splitlines()]
        self.assertTrue(any(l.startswith("cp animations/*.py") for l in lines))


class PinnedDownloadsTest(unittest.TestCase):
    def test_github_downloads_are_pinned_to_a_commit(self):
        for script in SCRIPTS:
            text = script.read_text()
            self.assertNotIn("git clone", text, f"{script.name} clones a branch")
            self.assertRegex(text, r"LUMA_EXAMPLES_COMMIT=[0-9a-f]{40}\n")
            urls = re.findall(r"https://(?:raw\.githubusercontent|codeload\.github)\.com/\S+", text)
            self.assertTrue(urls, f"{script.name}: no download found")
            for url in urls:
                self.assertIn("$LUMA_EXAMPLES_COMMIT", url, f"{script.name}: {url} is not pinned")


if __name__ == "__main__":
    unittest.main()
