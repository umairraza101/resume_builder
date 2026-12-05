import tempfile
import unittest
from pathlib import Path
import resume_builder

class ResumeBuilderTests(unittest.TestCase):
    def test_csv_items(self):
        self.assertEqual(resume_builder.csv_items(["Ruby, Rails", "PostgreSQL"]), ["Ruby", "Rails", "PostgreSQL"])
    def test_render_preserves_dates_and_escapes_input(self):
        p = resume_builder.load_profile(resume_builder.DEFAULT_PROFILE)
        p["about"] = "APIs & reliable systems"
        rendered = resume_builder.render_html(p)
        self.assertIn("Jan&nbsp;2024&nbsp;-&nbsp;Jun&nbsp;2026", rendered)
        self.assertIn("Nov&nbsp;2018&nbsp;-&nbsp;Jun&nbsp;2025", rendered)
        self.assertIn("white-space: nowrap", rendered)
        self.assertNotIn("Earlier Experience", rendered)
        self.assertEqual(rendered.count("Selected Client Projects (Viral Square)"), 1)
        self.assertIn("APIs &amp; reliable systems", rendered)
        self.assertIn('Information Technology</strong> | 2012 - Jul 2016', rendered)
        self.assertIn("<h2>Education</h2>", rendered)
        self.assertIn("<h2>Speaking</h2>", rendered)
        self.assertIn("education-date", rendered)
        self.assertIn("Oct&nbsp;2014&nbsp;-&nbsp;Jul&nbsp;2016", rendered)
        self.assertIn("a 4.8/5 client rating", rendered)
        self.assertIn("2014: $500K+ earned", rendered)
        self.assertIn('AI and automation:</strong> <span class="skill-phrase">OpenAI APIs</span>', rendered)
    def test_html_output(self):
        p = resume_builder.load_profile(resume_builder.DEFAULT_PROFILE)
        with tempfile.TemporaryDirectory() as tmp:
            paths = resume_builder.write_output(p, Path(tmp) / "resume", "html")
            self.assertTrue(paths[0].exists())

if __name__ == "__main__":
    unittest.main()
