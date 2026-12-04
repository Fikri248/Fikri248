"""Offline Contribution Terminal and Contact Dock checks."""
from pathlib import Path
import tempfile
import unittest
from generate_footer import NS, wrap_snake, build_contacts


class FooterTests(unittest.TestCase):
    def test_snake_palette_and_strip(self):
        source = '<svg xmlns="http://www.w3.org/2000/svg"><style>:root{--cs:purple}.s{fill:var(--cs)}</style><rect class="c"/><rect class="u u0"/><rect class="s s0"/></svg>'
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'snake.svg'
            path.write_text(source)
            for theme in ('dark','light'):
                svg=wrap_snake(path,theme)
                self.assertFalse(any('u' in e.get('class','').split() for e in svg.iter()))
                styles=''.join(e.text or '' for e in svg.iter(NS+'style'))
                self.assertNotIn('purple',styles)
                self.assertIn('prefers-reduced-motion',styles)
                self.assertTrue(any(e.get('class')=='s s0' for e in svg.iter()))

    def test_external_content_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'snake.svg'
            path.write_text('<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>')
            with self.assertRaises(ValueError):
                wrap_snake(path,'dark')

    def test_contact_files(self):
        with tempfile.TemporaryDirectory() as d:
            build_contacts(Path(d))
            self.assertEqual(len(list(Path(d).glob('*.svg'))),8)


if __name__=='__main__':
    unittest.main()
