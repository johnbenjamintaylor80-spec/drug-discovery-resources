import unittest
from datetime import date
from pipeline.webinar_schema import (
    normalize_url,
    normalize_tag,
    is_past_date,
    validate_and_clean_webinar,
    parse_london_time_range,
    format_google_calendar_csv_row
)
from pipeline.webinar_duplicate_checker import (
    check_webinar_duplicate,
    are_titles_similar,
    audit_webinar_dataset
)

class TestWebinarsPipeline(unittest.TestCase):

    def test_normalize_url(self):
        """Verify removal of UTM and tracking parameters and trailing slashes."""
        dirty = "https://zoom.us/webinar/register/12345/?utm_source=hs_email&utm_medium=email&utm_campaign=webinar#overview"
        clean = normalize_url(dirty)
        self.assertEqual(clean, "https://zoom.us/webinar/register/12345")

    def test_normalize_tag(self):
        """Verify informal tag synonyms map to standard taxonomy."""
        self.assertEqual(normalize_tag("med chem"), "Medicinal Chemistry")
        self.assertEqual(normalize_tag("CADD"), "Computational Chemistry")
        self.assertEqual(normalize_tag("PROTAC"), "Protein Degradation")
        self.assertEqual(normalize_tag("AI/ML"), "Machine Learning")
        self.assertEqual(normalize_tag("Biocatalysis"), "Process Chemistry")

    def test_past_date_detection(self):
        """Verify that past dates are correctly recognized against reference date."""
        ref = date(2026, 9, 3)
        self.assertTrue(is_past_date("2026-05-26", ref))
        self.assertTrue(is_past_date("2026-06-25", ref))
        self.assertFalse(is_past_date("2026-09-03", ref)) # today is not strictly past
        self.assertFalse(is_past_date("2026-10-15", ref))

    def test_validate_and_clean_webinar(self):
        """Verify normalization of date, tags, and status."""
        ref = date(2026, 9, 3)
        raw = {
            "title": "  Advancing Targeted Protein Degraders ",
            "organiser": "ACS MEDI",
            "speakers": "",
            "date": "2026/10/12",
            "timeLocal": "15:00 - 16:30",
            "summary": "Exploring cereblon E3 ligase modulators.",
            "url": "https://acs.org/event?utm_source=mail",
            "tags": ["med chem", "PROTACs"]
        }
        cleaned = validate_and_clean_webinar(raw, ref)
        self.assertEqual(cleaned["title"], "Advancing Targeted Protein Degraders")
        self.assertEqual(cleaned["speakers"], "TBC")
        self.assertEqual(cleaned["date"], "2026-10-12")
        self.assertEqual(cleaned["timeLocal"], "15:00–16:30")
        self.assertEqual(cleaned["status"], "upcoming")
        self.assertIn("Medicinal Chemistry", cleaned["tags"])
        self.assertIn("Protein Degradation", cleaned["tags"])
        self.assertEqual(cleaned["url"], "https://acs.org/event")

    def test_duplicate_exact_url(self):
        """Verify exact URL collision detection."""
        existing = [{
            "title": "Enzyme Engineering in Synthesis",
            "organiser": "RSC",
            "date": "2026-10-01",
            "url": "https://rsc.org/webinar-123"
        }]
        candidate = {
            "title": "Enzyme Engineering",
            "organiser": "RSC",
            "date": "2026-10-01",
            "url": "https://rsc.org/webinar-123?utm_source=twitter"
        }
        is_dup, match_type, reason, _ = check_webinar_duplicate(candidate, existing)
        self.assertTrue(is_dup)
        self.assertEqual(match_type, "exact_url")

    def test_duplicate_fuzzy_title(self):
        """Verify fuzzy title similarity detection."""
        existing = [{
            "title": "Discovery of Zongertinib: A Selective Irreversible HER2 Inhibitor",
            "organiser": "Drug Hunter",
            "date": "2026-05-28",
            "url": "https://zoom.us/w1"
        }]
        candidate = {
            "title": "Discovery of Zongertinib - Selective, Irreversible HER2 TKI",
            "organiser": "Drug Hunter",
            "date": "2026-05-28",
            "url": "https://drughunter.com/flash-talks/zongertinib"
        }
        is_dup, match_type, reason, _ = check_webinar_duplicate(candidate, existing)
        self.assertTrue(is_dup)
        self.assertEqual(match_type, "fuzzy_title")

    def test_recurring_series_distinct_sessions_allowed(self):
        """Verify that distinct sessions in a recurring webinar series sharing a Zoom link are NOT blocked."""
        existing = [{
            "title": "Dana-Farber TPD Series: E3 Ligases as Drug Targets",
            "organiser": "Dana-Farber",
            "date": "2026-05-28",
            "url": "https://dfci.zoom.us/webinar/register/series123"
        }]
        candidate = {
            "title": "Dana-Farber TPD Series: Molecular Glues and Selective Cereblon Engagement",
            "organiser": "Dana-Farber",
            "date": "2026-06-25",
            "url": "https://dfci.zoom.us/webinar/register/series123"
        }
        is_dup, match_type, reason, _ = check_webinar_duplicate(candidate, existing)
        self.assertFalse(is_dup)

    def test_parse_london_time_range(self):
        """Verify conversion of timeLocal into HHMMSS start/end tuples."""
        t1 = parse_london_time_range("14:00")
        self.assertEqual(t1, ("140000", "150000")) # 1-hour default

        t2 = parse_london_time_range("17:00–18:30")
        self.assertEqual(t2, ("170000", "183000"))

        t3 = parse_london_time_range("TBC")
        self.assertIsNone(t3)

    def test_google_calendar_csv_row(self):
        """Verify formatting of Google Calendar CSV export row."""
        w = {
            "title": "Next-Gen AMR Discovery",
            "date": "2026-10-20",
            "timeLocal": "14:00–15:30",
            "summary": "Novel pathogen vulnerabilities.",
            "speakers": "Dr Jane Smith",
            "organiser": "EFMC-YSN",
            "url": "https://efmc.info/webinar",
            "tags": ["Medicinal Chemistry", "AMR"]
        }
        row = format_google_calendar_csv_row(w)
        self.assertIn('"Next-Gen AMR Discovery"', row)
        self.assertIn('"2026-10-20"', row)
        self.assertIn('"14:00"', row)
        self.assertIn('"15:30"', row)
        self.assertIn('"False"', row) # All day event is False

    def test_google_calendar_csv_row_allday(self):
        """Verify formatting of Google Calendar CSV export row for TBC / all day webinars."""
        w = {
            "title": "WuXi Biology Webinar: Next-Gen ADCs",
            "date": "2026-11-10",
            "timeLocal": "TBC",
            "summary": "Next-gen ADC design.",
            "speakers": "TBC",
            "organiser": "WuXi Biology",
            "url": "https://wuxibiology.com",
            "tags": ["ADC", "Biology"]
        }
        row = format_google_calendar_csv_row(w)
        self.assertIn('"WuXi Biology Webinar: Next-Gen ADCs"', row)
        self.assertIn('"True"', row) # All day event is True
        self.assertIn('""', row) # Empty start time

    def test_duplicate_same_date_and_organiser(self):
        """Verify collision detection when organiser and date match with overlapping title tokens."""
        existing = [{
            "title": "ACS MEDI Webinar: Conformational Control in Drug Design",
            "organiser": "ACS MEDI",
            "date": "2026-06-17",
            "url": "https://acsmediwebinars.org"
        }]
        candidate = {
            "title": "Conformational Control in Drug Design - ACS MEDI Session",
            "organiser": "ACS MEDI",
            "date": "2026-06-17",
            "url": "https://acs.org/events/conformational-control"
        }
        is_dup, match_type, reason, _ = check_webinar_duplicate(candidate, existing)
        self.assertTrue(is_dup)

    def test_backup_creation(self):
        """Verify that create_backup safely copies the dataset."""
        import tempfile
        import json
        import os
        from manage_webinars import create_backup
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".json") as tf:
            json.dump({"webinars": [{"title": "Test"}]}, tf)
            temp_path = tf.name
        try:
            backup_path = create_backup(temp_path, prefix="test_backup")
            self.assertTrue(os.path.exists(backup_path))
            with open(backup_path, "r", encoding="utf-8") as bf:
                b_data = json.load(bf)
            self.assertEqual(len(b_data["webinars"]), 1)
            os.remove(backup_path)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

if __name__ == '__main__':
    unittest.main()

