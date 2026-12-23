"""Tests for Hub settings (customize.py). Run: python test_customize.py"""
import io, json, tempfile, threading, unittest
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit, parse_qs
import customize

PID = '0123456789abcdef0123456789abcdef'
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 64


class Hub(SimpleNamespace):
    pass


def hub(tmp):
    return Hub(DATA=Path(tmp), LOCK=threading.RLock(), state={'profiles': [{'id': PID, 'name': 'VODKA'}]},
               urlsplit=urlsplit, parse_qs=parse_qs)


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.h = hub(self.tmp.name)

    def tearDown(self): self.tmp.cleanup()

    def test_theme_prompt_only_on_first_setup(self):
        self.h.HOME = Path(self.tmp.name)
        version = self.h.HOME / 'VERSION'
        version.write_text('2.7.8')
        self.assertTrue(customize.view(self.h)['needsThemePrompt'])
        customize.save(self.h, dict(theme='ocean',artPreset='jason-lucia-beach',welcomeVersion='2.7.8'))
        version.write_text('2.7.9')
        after = customize.view(self.h)
        self.assertFalse(after['needsThemePrompt'])
        self.assertEqual(after['theme'],'ocean')
        self.assertEqual(after['artPreset'],'jason-lucia-beach')
        customize.save(self.h, dict(theme='glass',welcomeVersion=''))
        self.assertFalse(customize.view(self.h)['needsThemePrompt'])

    def test_defaults_and_clean(self):
        v = customize.view(self.h)
        self.assertEqual(v['theme'], 'glass'); self.assertEqual(v['clarity'], 100)
        self.assertIn('wallpaper', v['photos']); self.assertTrue(v['photos']['wallpaper'].startswith('/hub-art/default-wallpaper.jpg'))
        customize.clear_photo(self.h, 'wallpaper')
        self.assertNotIn('wallpaper', customize.view(self.h)['photos'])
        c = customize.clean({'theme': 'nope', 'colors': {'accent': 'red', 'bg': '#ABCDEF', 'x': '#000000'},
                             'fontScale': 999, 'radius': -5, 'photoStyle': 'banner', 'brand': '  a   b ' + 'x' * 50,
                             'artPreset': 'vice-neon'})
        self.assertEqual(c['theme'], 'glass'); self.assertEqual(c['colors'], {'bg': '#abcdef'})
        self.assertEqual((c['fontScale'], c['radius'], c['photoStyle'], c['artPreset']), (130, 0, 'banner', 'default'))
        self.assertTrue(c['brand'].startswith('a b')); self.assertLessEqual(len(c['brand']), 24)

    def test_splash_art_presets_exclude_postcards(self):
        v = customize.view(self.h)
        presets = v['artPresets']
        self.assertEqual(len(presets), 13)
        for item in presets:
            self.assertNotIn('postcard', item['id'].lower())
            self.assertNotIn('postcard', customize.ART_PRESET_FILES[item['id']].lower())
            headers = {}
            out = []
            hd = SimpleNamespace(path=item['url'], wfile=io.BytesIO(), send_response=out.append,
                                 send_header=lambda k, val, h=headers: h.__setitem__(k, val),
                                 end_headers=lambda: None, respond=lambda val, s=200: out.append(s))
            customize.serve_art(hd, self.h)
            self.assertEqual(out[0], 200, item['url'])
            self.assertEqual(headers.get('Content-Type'), 'image/jpeg', item['url'])
            self.assertTrue(hd.wfile.getvalue().startswith(b'\xff\xd8\xff'), item['url'])
        for bad in ('/hub-art/default-Vice_City_Postcard_landscape.jpg', '/hub-art/default-vice-neon.webp', '/hub-art/default-wallpaper.webp'):
            out = []
            hd = SimpleNamespace(path=bad, wfile=io.BytesIO(), send_response=out.append, send_header=lambda *a: None,
                                 end_headers=lambda: None, respond=lambda val, s=200: out.append(s))
            customize.serve_art(hd, self.h)
            self.assertEqual(out[0], 404, bad)

    def test_save_roundtrip(self):
        customize.save(self.h, {'theme': 'vice', 'tagline': 'Night'})
        v = customize.view(self.h); self.assertEqual((v['theme'], v['tagline']), ('vice', 'Night'))

    def test_photos(self):
        customize.set_photo(self.h, PID, PNG)
        self.assertIn(PID, customize.view(self.h)['photos'])
        customize.set_photo(self.h, PID, b'\xff\xd8\xff' + b'0' * 10)  # replaces png with jpg
        files = sorted(p.name for p in (Path(self.tmp.name) / 'launcher-art').iterdir())
        self.assertEqual(files, [PID + '.jpg'])
        customize.set_photo(self.h, 'wallpaper', PNG)
        customize.clear_photo(self.h, PID)
        self.assertEqual(list(customize.view(self.h)['photos']), ['wallpaper'])

    def test_rejects(self):
        with self.assertRaises(ValueError): customize.set_photo(self.h, PID, b'not an image')
        with self.assertRaises(ValueError): customize.set_photo(self.h, '../evil', PNG)
        with self.assertRaises(ValueError): customize.set_photo(self.h, 'a' * 32, PNG)  # unknown launcher
        with self.assertRaises(ValueError): customize.clear_photo(self.h, '../x')

    def test_serve_art_blocks_traversal(self):
        customize.set_photo(self.h, 'wallpaper', PNG)
        for path, code in [('/hub-art/wallpaper.png?v=1', 200), ('/hub-art/..%2fhub-customize.json', 404), ('/hub-art/x.exe', 404)]:
            out = []
            hd = SimpleNamespace(path=path, wfile=io.BytesIO(), send_response=out.append, send_header=lambda *a: None,
                                 end_headers=lambda: None, respond=lambda v, s=200: out.append(s))
            customize.serve_art(hd, self.h); self.assertEqual(out[0], code, path)


if __name__ == '__main__':
    unittest.main()
