import json
import unittest
from datetime import datetime, timezone
from pilot import (date_assertion, choose_display, normalize, remote_screen, safe_link,
                   source_rows, duplicate_candidates, closure_decision)

NOW = datetime(2026, 10, 28, 15, 0, tzinfo=timezone.utc)


class PilotSafetyTests(unittest.TestCase):
    def test_update_is_not_posting_date(self):
        a = date_assertion('2026-10-27T00:00:00Z', 'source_updated', 'x', 'pubDate')
        self.assertEqual(choose_display([a], NOW.isoformat(), NOW)['basis'], 'first_seen')

    def test_date_only_precision_and_naive_timezone(self):
        self.assertEqual(date_assertion('2026-10-27', 'source_published', 'x', 'd')['precision'], 'date')
        self.assertIsNone(date_assertion('2026-10-27T12:00:00', 'unknown', 'x', 'd')['value'])

    def test_future_date_cannot_appear_new(self):
        a = date_assertion('2030-01-01T00:00:00Z', 'source_published', 'x', 'd')
        self.assertEqual(choose_display([a], NOW.isoformat(), NOW)['basis'], 'first_seen')

    def test_hybrid_cloud_is_not_office_attendance(self):
        self.assertEqual(remote_screen('Fully remote hybrid cloud engineer', True)[0], 'fully_remote')

    def test_country_restriction_is_remote(self):
        self.assertEqual(remote_screen('Fully remote role within Karnataka, India', True)[0], 'fully_remote')

    def test_contradiction_and_negation(self):
        self.assertIn('ATTENDANCE_CONFLICT', remote_screen('Remote role; two days per week in the office', True)[1])
        self.assertEqual(remote_screen('Not a hybrid role, fully remote', True)[0], 'fully_remote')

    def test_application_url_scheme_and_private_literals(self):
        for value in ['javascript:alert(1)', 'file:///test', 'https://127.0.0.1/a', 'https://localhost/a', 'https://user:pass@example.com/a']:
            self.assertFalse(safe_link(value))
        self.assertTrue(safe_link('https://jobs.example.com/a?tracking=keep'))

    def test_metadata_and_json_entities(self):
        rows, _ = source_rows('remote-ok', json.dumps([{'legal': 'notice'}, {'id': 1, 'description': '&quot;'}]).encode())
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['description'], '&quot;')

    def test_no_false_closure(self):
        for signal in ['timeout', 'http_404', 'rolling_feed_absent', 'partial_pass', 'parse_error']:
            self.assertEqual(closure_decision(signal), 'unknown')
        self.assertEqual(closure_decision('documented_closed'), 'closed')

    def test_preserves_first_seen_apply_and_unknown_geography(self):
        job = {'guid': 'https://himalayas.app/companies/x/jobs/y', 'title': 'Engineer', 'companyName': 'Example',
               'applicationLink': 'https://himalayas.app/companies/x/jobs/y?utm_source=api',
               'description': 'Fully remote', 'locationRestrictions': [], 'pubDate': 1793000000}
        record = normalize('himalayas', job, NOW, {'first_seen_at': '2026-10-01T00:00:00Z'})
        self.assertEqual(record['dates']['first_seen_at'], '2026-10-01T00:00:00Z')
        self.assertEqual(record['source_observations'][0]['application_url'], job['applicationLink'])
        self.assertEqual(record['eligibility']['residence']['scope'], 'unknown')
        self.assertIsNone(record['dates']['original_posted'])
        self.assertEqual(record['publication']['decision'], 'hold')
        other = dict(record, observation_key='another-source:id')
        groups = duplicate_candidates([record, other])
        self.assertEqual(groups[0]['decision'], 'review_only')

    def test_xml_dtd_is_rejected(self):
        with self.assertRaises(ValueError): source_rows('we-work-remotely', b'<!DOCTYPE rss><rss/>')


if __name__ == '__main__': unittest.main()
