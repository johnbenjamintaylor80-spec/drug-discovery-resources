import unittest
from pipeline.schema import validate_and_clean_role, normalize_url, normalize_category
from pipeline.duplicate_checker import check_duplicate, audit_dataset
from pipeline.scraper import extract_with_heuristics
from pipeline.email_ingest import extract_urls_from_text

class TestPlacementPipeline(unittest.TestCase):

    def test_schema_bullet_enforcement(self):
        """Verify that role_bullets and requirements_bullets are strictly trimmed or padded to exactly 2."""
        raw = {
            "company": "TestPharma",
            "title": "Placement Student",
            "categories": ["Organic Chemistry"],
            "location": "Cambridge, UK",
            "role_bullets": ["Single bullet"],
            "requirements_bullets": ["Req 1", "Req 2", "Req 3 (extra)"]
        }
        cleaned = validate_and_clean_role(raw)
        self.assertEqual(len(cleaned["role_bullets"]), 2)
        self.assertEqual(len(cleaned["requirements_bullets"]), 2)
        self.assertEqual(cleaned["requirements_bullets"], ["Req 1", "Req 2"])

    def test_category_normalization(self):
        """Verify freeform categories map to standard schema disciplines."""
        self.assertEqual(normalize_category("synthetic organic chem"), "Organic Chemistry")
        self.assertEqual(normalize_category("cadd / computational modeling"), "Computational Chemistry")
        self.assertEqual(normalize_category("medicinal chemistry"), "Medicinal Chemistry")
        self.assertEqual(normalize_category("hplc analytical"), "Analytical Chemistry")
        # 5 new categories
        self.assertEqual(normalize_category("agrochem crop science"), "Fine & Speciality Chemicals")
        self.assertEqual(normalize_category("molecular biology / cell assays"), "Biology")
        self.assertEqual(normalize_category("bioprocessing fermentation & purification"), "Biologics & Bioprocessing")
        self.assertEqual(normalize_category("machine learning & AI for drug design"), "Data Science & AI")
        self.assertEqual(normalize_category("clinical trials & regulatory affairs"), "Clinical & Regulatory")

    def test_normalize_url(self):
        """Verify tracking query params are stripped while differentiating hash fragments are preserved."""
        dirty = "https://careers.company.com/job/123/?utm_source=linkedin&ref=board#section2"
        clean = normalize_url(dirty)
        self.assertEqual(clean, "https://careers.company.com/job/123#section2")

    def test_discrete_roles_with_hash_fragments_not_duplicates(self):
        """Verify distinct roles sharing a base URL with different hash fragments are not duplicates."""
        existing = [{
            "company": "GSK",
            "title": "Analytical Chemistry Industrial Placement, 2027",
            "url": "https://jobs.gsk.com/job/446640#analytical-chemistry",
            "location": "Stevenage, East of England"
        }]
        candidate = {
            "company": "GSK",
            "title": "Synthetic Chemistry Industrial Placement, 2027",
            "url": "https://jobs.gsk.com/job/446640#synthetic-chemistry",
            "location": "Stevenage, East of England"
        }
        is_dup, reason, _ = check_duplicate(candidate, existing)
        self.assertFalse(is_dup)

    def test_duplicate_exact_url(self):
        """Verify duplicate detection catches matching URLs with tracking differences."""
        existing = [{
            "company": "AstraZeneca",
            "title": "Industrial Placement",
            "url": "https://careers.astrazeneca.com/job/macclesfield/123",
            "location": "Macclesfield"
        }]
        candidate = {
            "company": "AstraZeneca UK",
            "title": "Undergraduate Industrial Placement",
            "url": "https://careers.astrazeneca.com/job/macclesfield/123?utm_campaign=alert",
            "location": "Macclesfield"
        }
        is_dup, reason, _ = check_duplicate(candidate, existing)
        self.assertTrue(is_dup)
        self.assertIn("URL match", reason)

    def test_duplicate_fuzzy_company_title(self):
        """Verify fuzzy match catches similar titles at the same company."""
        existing = [{
            "company": "GSK",
            "title": "Medicinal Chemistry Undergraduate Placement",
            "url": "https://jobs.gsk.com/role1",
            "location": "Stevenage, East of England"
        }]
        candidate = {
            "company": "GSK",
            "title": "Undergraduate Placement: Medicinal Chemistry",
            "url": "https://jobs.gsk.com/role2",
            "location": "Stevenage"
        }
        is_dup, reason, _ = check_duplicate(candidate, existing)
        self.assertTrue(is_dup)
        self.assertIn("Fuzzy match", reason)

    def test_extract_urls_from_text(self):
        """Verify link extraction from email alerts."""
        email_body = """
        Hi John,
        Take a look at this placement role: https://careers.pfizer.com/job/analytical-placement-2027
        Also check our general site https://example.com/unsubscribe
        """
        urls = extract_urls_from_text(email_body)
        self.assertIn("https://careers.pfizer.com/job/analytical-placement-2027", urls)
        self.assertNotIn("https://example.com/unsubscribe", urls)

    def test_heuristic_closing_date_extraction(self):
        """Verify heuristic date parser recognizes UK date format."""
        text = "Applications for this placement role close on 25 November 2026. Please apply early."
        parsed = extract_with_heuristics(text, "https://careers.pfizer.com/job/456")
        self.assertEqual(parsed["closing_date"], "2026-11-25")

    def test_future_closing_date_validator(self):
        """Verify rolling/ongoing and past dates are rejected while future dates are accepted."""
        from pipeline.schema import is_valid_future_closing_date
        self.assertFalse(is_valid_future_closing_date("Rolling / Ongoing"))
        self.assertFalse(is_valid_future_closing_date("Ongoing"))
        self.assertFalse(is_valid_future_closing_date("2020-01-01"))
        self.assertFalse(is_valid_future_closing_date(""))
        from datetime import date, timedelta
        future_date = (date.today() + timedelta(days=30)).strftime("%Y-%m-%d")
        self.assertTrue(is_valid_future_closing_date(future_date))

if __name__ == '__main__':
    unittest.main()
