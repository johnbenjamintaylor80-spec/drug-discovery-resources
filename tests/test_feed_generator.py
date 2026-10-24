import unittest
import os
from datetime import date
from pipeline.feed_generator import (
    generate_ics_feed,
    generate_rss_feed,
    build_email_digest_html,
    create_eml_digest,
    ics_escape,
    fold_ics_line
)

class TestFeedGenerator(unittest.TestCase):

    def setUp(self):
        self.sample_webinars = [
            {
                "title": "Structure-Guided Drug Discovery: A Very Long Title That Demonstrates Line Folding In RFC 5545",
                "organiser": "RSC BMCS",
                "speakers": "Prof. Smith & Dr. Jones",
                "date": "2026-10-20",
                "timeLocal": "15:00–16:30",
                "summary": "Exploring new binding sites; special characters like commas, semicolons; and line breaks.",
                "url": "https://example.com/event",
                "tags": ["Medicinal Chemistry", "Drug Design"]
            },
            {
                "title": "Past Webinar Event",
                "organiser": "Old Org",
                "speakers": "Dr. Ancient",
                "date": "2026-07-01",
                "timeLocal": "14:00",
                "summary": "This already happened.",
                "url": "https://example.com/past",
                "tags": ["DMPK"]
            }
        ]
        self.ref_date = date(2026, 9, 26)

    def test_ics_escape(self):
        self.assertEqual(ics_escape("Hello; World, Test\\End\nNext"), "Hello\\; World\\, Test\\\\End\\nNext")

    def test_fold_ics_line(self):
        short = "SUMMARY:Short line"
        self.assertEqual(fold_ics_line(short), short)
        long_line = "DESCRIPTION:" + "A" * 100
        folded = fold_ics_line(long_line)
        self.assertIn("\r\n ", folded)

    def test_generate_ics_feed(self):
        ics_text = generate_ics_feed(self.sample_webinars, output_path="", reference_date=self.ref_date)
        self.assertTrue(ics_text.startswith("BEGIN:VCALENDAR"))
        self.assertIn("END:VCALENDAR", ics_text)
        self.assertIn("SUMMARY:Structure-Guided Drug Discovery", ics_text)
        # Past webinar should be excluded
        self.assertNotIn("Past Webinar Event", ics_text)

    def test_generate_rss_feed(self):
        rss_text = generate_rss_feed(self.sample_webinars, output_path="", reference_date=self.ref_date)
        self.assertIn("<?xml version=\"1.0\" encoding=\"UTF-8\"?>", rss_text)
        self.assertIn("<rss version=\"2.0\"", rss_text)
        self.assertIn("<item>", rss_text)
        self.assertIn("Structure-Guided Drug Discovery", rss_text)
        self.assertNotIn("Past Webinar Event", rss_text)

    def test_generate_atom_feed(self):
        from pipeline.feed_generator import generate_atom_feed
        atom_text = generate_atom_feed(self.sample_webinars, output_path="", reference_date=self.ref_date)
        self.assertIn("<?xml version=\"1.0\" encoding=\"utf-8\"?>", atom_text)
        self.assertIn("<feed xmlns=\"http://www.w3.org/2005/Atom\"", atom_text)
        self.assertIn("<entry>", atom_text)
        self.assertIn("Structure-Guided Drug Discovery", atom_text)
        self.assertNotIn("Past Webinar Event", atom_text)

    def test_email_digest_and_eml(self):
        upcoming = [self.sample_webinars[0]]
        html_body = build_email_digest_html(upcoming)
        self.assertIn("Structure-Guided Drug Discovery", html_body)
        self.assertIn("Prof. Smith &amp; Dr. Jones", html_body)

        test_eml_path = "test_digest.eml"
        try:
            create_eml_digest(upcoming, output_path=test_eml_path, recipient="colleague@work.com")
            self.assertTrue(os.path.exists(test_eml_path))
            with open(test_eml_path, "r", encoding="utf-8") as f:
                eml_content = f.read()
            self.assertIn("Subject:", eml_content)
            self.assertIn("To: colleague@work.com", eml_content)
        finally:
            if os.path.exists(test_eml_path):
                os.remove(test_eml_path)

if __name__ == "__main__":
    unittest.main()
