"""Offline checks: run with python -m unittest discover -s scripts -p 'test_*.py'."""
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import generate_activity as activity


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 12, 5)
        self.days = {(self.today - timedelta(days=i)).isoformat(): 0 for i in range(365)}

    def test_today_grace_and_window(self):
        self.days['2026-12-04'] = 3
        self.days['2026-12-03'] = 2
        self.days['2020-01-01'] = 999
        result = activity.summarize(self.days, self.today)
        self.assertEqual((result['total'], result['current'], result['longest']), (5, 2, 2))

    def test_current_today_and_broken_streak(self):
        self.days['2026-12-05'] = 1
        self.assertEqual(activity.summarize(self.days, self.today)['current'], 1)
        self.days['2026-12-05'] = 0
        self.days['2026-12-03'] = 1
        self.assertEqual(activity.summarize(self.days, self.today)['current'], 0)

    def test_incomplete_rejected(self):
        self.days.pop('2026-12-05')
        with self.assertRaises(ValueError):
            activity.summarize(self.days, self.today)

    def test_calendar_parser_counts(self):
        parser = activity.CalendarParser()
        for i, day in enumerate(self.days):
            parser.feed(f'<td id="d{i}" data-date="{day}"></td><tool-tip for="d{i}">{"1,234 contributions" if i == 0 else "No contributions"} on this date</tool-tip>')
        values = parser.days()
        self.assertEqual(values['2026-12-05'], 1234)
        self.assertEqual(sum(values.values()), 1234)

    def test_render_empty_and_escaped_labels(self):
        for languages in ({}, {'C++ & <test>': 90, 'Python': 10}):
            with tempfile.TemporaryDirectory() as folder, patch.object(activity, 'OUT', Path(folder)):
                activity.render(dict(days=self.days, as_of=self.today.isoformat(), updated_at='2026-12-05 00:00 UTC', repositories=0, stars=0, followers=0, languages=languages))
                files = list(Path(folder).glob('*.svg'))
                self.assertEqual(len(files), 12)
                for f in files:
                    svg = ET.parse(f).getroot()
                    self.assertEqual(svg.get('role'), 'img')
                    source = f.read_text()
                    self.assertIn('prefers-reduced-motion:reduce', source)
                    if f.name.startswith('stats-'):
                        labels = [el.text or '' for el in svg.iter('{http://www.w3.org/2000/svg}text')]
                        self.assertIn('Active days', labels)
                        self.assertIn('Languages', labels)
                        self.assertNotIn('Stars earned', labels)
                        self.assertNotIn('Followers', labels)
                        self.assertNotIn('Owned public repositories · forks excluded', labels)
                        self.assertFalse(any('Snapshot' in label for label in labels))
                        values = [el.text for el in svg.iter('{http://www.w3.org/2000/svg}text') if el.get('class') == 'value']
                        self.assertEqual(values, ['0', '0', str(len(languages))])
                    if f.name.startswith('overview'):
                        ids = [el.get('id') for el in svg.iter() if el.get('id')]
                        self.assertEqual(len(ids), len(set(ids)))
                        panels = svg.findall('{http://www.w3.org/2000/svg}svg')
                        self.assertEqual(len(panels), 2)
                        expected = [('0', '0'), ('0', '314')] if '-mobile-' in f.name else [('0', '0'), ('438', '0')]
                        self.assertEqual([(el.get('x'), el.get('y')) for el in panels], expected)
                        for effect in ('edge-flow', 'terminal-dot', 'language-bar'):
                            self.assertIn(effect, source)
                    for el in svg.iter():
                        self.assertNotIn(el.tag.split('}')[-1], ('script', 'foreignObject', 'image'))


if __name__ == '__main__':
    unittest.main()
