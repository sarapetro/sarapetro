"""Synthetic calendars here are test-only; never published as contribution data."""
from datetime import date, timedelta
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

spec = importlib.util.spec_from_file_location('constellation', Path(__file__).parents[1] / 'scripts/generate_constellation.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class ConstellationTests(unittest.TestCase):
    def fixture(self):
        start, end = date(2026, 1, 1), date(2026, 1, 4)
        raw = {'totalContributions': 15, 'weeks': [{'contributionDays': [
            {'date': '2026-01-01', 'contributionCount': 1},
            {'date': '2026-01-02', 'contributionCount': 0},
            {'date': '2026-01-03', 'contributionCount': 12},
            {'date': '2026-01-04', 'contributionCount': 2}]}]}
        return start, end, raw

    def test_exactly_one_star_per_active_day_and_real_totals(self):
        start, end, raw = self.fixture()
        days, total = c.validate_calendar(raw, start, end)
        svg = c.render('sarapetro', days, total, start, end)
        root = ET.fromstring(svg)
        stars = [node for node in root.iter() if node.attrib.get('class') == 'day']
        self.assertEqual(len(stars), 3)
        self.assertEqual(sum(int(node.attrib['data-count']) for node in stars), 15)
        self.assertIn('15 contributions', svg)
        self.assertIn('3 active days', svg)
        self.assertNotIn('<script', svg)
        self.assertNotIn('href=', svg)

    def test_incomplete_or_inconsistent_data_rejected(self):
        start, end, raw = self.fixture()
        raw['totalContributions'] = 100
        with self.assertRaises(ValueError): c.validate_calendar(raw, start, end)
        raw['totalContributions'] = 15
        raw['weeks'][0]['contributionDays'].pop(1)
        with self.assertRaises(ValueError): c.validate_calendar(raw, start, end)

    def test_bad_counts_and_duplicates_rejected(self):
        for bad in [-1, 1.5, True]:
            start, end, raw = self.fixture()
            raw['weeks'][0]['contributionDays'][0]['contributionCount'] = bad
            with self.assertRaises(ValueError): c.validate_calendar(raw, start, end)
        start, end, raw = self.fixture()
        raw['weeks'][0]['contributionDays'].append(raw['weeks'][0]['contributionDays'][0])
        with self.assertRaises(ValueError): c.validate_calendar(raw, start, end)

    def test_stable_positions_brightness_and_determinism(self):
        start, end, raw = self.fixture()
        days, total = c.validate_calendar(raw, start, end)
        self.assertEqual(c.render('sarapetro', days, total, start, end), c.render('sarapetro', days, total, start, end))
        for i in range(365):
            x, y = c.position((start + timedelta(days=i)).isoformat())
            self.assertTrue(95 < x < 865 and 135 < y < 535)
        self.assertEqual(c.position('2026-01-03'), c.position('2026-01-03'))
        self.assertGreater(c.stellar_scale(12)[0], c.stellar_scale(1)[0])
        self.assertGreater(c.stellar_scale(12)[1], c.stellar_scale(1)[1])

    def test_failure_preserves_existing_visualization(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'sky.svg'
            target.write_text('last successful sky')
            with patch('sys.argv', ['generate', '--output', str(target)]), patch.object(c, 'fetch_calendar', side_effect=ValueError('offline')):
                self.assertEqual(c.main(), 1)
            self.assertEqual(target.read_text(), 'last successful sky')

    def test_no_op_preserves_file_timestamp(self):
        start, end, raw = self.fixture()
        days, total = c.validate_calendar(raw, start, end)
        svg = c.render('sarapetro', days, total, start, end)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'sky.svg'
            self.assertTrue(c.atomic_write(target, svg))
            before = target.stat().st_mtime_ns
            self.assertFalse(c.atomic_write(target, svg))
            self.assertEqual(before, target.stat().st_mtime_ns)

    def test_leap_year_window_and_zero_activity(self):
        self.assertEqual(c.window(date(2024, 2, 29)), (date(2023, 3, 1), date(2024, 2, 29)))
        self.assertEqual(c.window(date(2026, 12, 12)), (date(2025, 12, 13), date(2026, 12, 12)))
        svg = c.render('sarapetro', [('2026-01-01', 0)], 0, date(2026, 1, 1), date(2026, 1, 1))
        self.assertNotIn('class="day"', svg)
        self.assertIn('0 contributions', svg)


if __name__ == '__main__':
    unittest.main()
