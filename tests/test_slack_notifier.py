import unittest
import os
import json
from datetime import date
from pipeline.slack_notifier import (
    compute_webinar_fingerprint,
    find_unnotified_webinars,
    build_slack_block_kit_payload,
    build_test_payload,
    mark_all_as_notified,
    load_history,
    save_history
)

class TestSlackNotifier(unittest.TestCase):

    def setUp(self):
        self.sample_webinars = [
            {
                "title": "Novel PROTAC Strategies",
                "organiser": "Drug Hunter",
                "speakers": "Dr. Alice",
                "date": "2026-10-15",
                "timeLocal": "16:00",
                "summary": "Innovative degradation designs.",
                "url": "https://example.com/webinar1?utm_source=slack",
                "tags": ["Medicinal Chemistry", "Protein Degradation"]
            },
            {
                "title": "Old Webinar Already Passed",
                "organiser": "ACS",
                "speakers": "Dr. Bob",
                "date": "2026-08-01",
                "timeLocal": "15:00",
                "summary": "Past event.",
                "url": "https://example.com/past",
                "tags": ["DMPK"]
            },
            {
                "title": "Future AI in Drug Design",
                "organiser": "RSC",
                "speakers": "Dr. Charlie",
                "date": "2026-11-01",
                "timeLocal": "14:00",
                "summary": "Machine learning architectures.",
                "url": "https://example.com/future",
                "tags": ["Machine Learning", "Drug Design"]
            }
        ]
        self.ref_date = date(2026, 9, 26)

    def test_fingerprint_deterministic(self):
        w1 = self.sample_webinars[0]
        fp1 = compute_webinar_fingerprint(w1)
        # Same webinar with same semantic fields should produce same hash
        w2 = dict(w1)
        fp2 = compute_webinar_fingerprint(w2)
        self.assertEqual(fp1, fp2)
        self.assertEqual(len(fp1), 16)

    def test_find_unnotified_filters_past_events(self):
        history = {"notified": {}}
        unnotified = find_unnotified_webinars(self.sample_webinars, history, reference_date=self.ref_date)
        # Past webinar (2026-08-01) should be excluded
        self.assertEqual(len(unnotified), 2)
        titles = [w["title"] for w in unnotified]
        self.assertIn("Novel PROTAC Strategies", titles)
        self.assertIn("Future AI in Drug Design", titles)
        self.assertNotIn("Old Webinar Already Passed", titles)

    def test_find_unnotified_respects_history(self):
        w1 = self.sample_webinars[0]
        fp1 = compute_webinar_fingerprint(w1)
        history = {"notified": {fp1: {"notified_at": "2026-09-20"}}}
        unnotified = find_unnotified_webinars(self.sample_webinars, history, reference_date=self.ref_date)
        self.assertEqual(len(unnotified), 1)
        self.assertEqual(unnotified[0]["title"], "Future AI in Drug Design")

    def test_build_slack_block_kit_payload(self):
        w_list = [self.sample_webinars[0]]
        site_url = "https://drug-discovery-resources.web.app/medchem-webinars-viewer.html"
        payload = build_slack_block_kit_payload(w_list, site_url=site_url)
        
        self.assertIn("blocks", payload)
        self.assertIn("text", payload)
        blocks = payload["blocks"]
        
        # Check header
        self.assertEqual(blocks[0]["type"], "header")
        # Check that action button contains site url
        action_block = next((b for b in blocks if b["type"] == "actions"), None)
        self.assertIsNotNone(action_block)
        btn = action_block["elements"][0]
        self.assertEqual(btn["url"], site_url)

    def test_build_test_payload(self):
        payload = build_test_payload()
        self.assertIn("blocks", payload)
        self.assertTrue(len(payload["blocks"]) >= 2)

if __name__ == "__main__":
    unittest.main()
