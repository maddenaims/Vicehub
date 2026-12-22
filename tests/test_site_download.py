import tempfile, time, unittest, zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import mod_manager as mm


class SiteDownloadTests(unittest.TestCase):
    url = 'https://gta6-mods.fr/en/demo/telechargement/123/'
    source = 'https://gta6-mods.fr/en/demo/'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.hub = SimpleNamespace(DATA=Path(tmp.name), time=time, event=lambda _: None)
        self.folder = mm.library(self.hub)

    @patch('mod_manager.url_ok')
    @patch('mod_manager.subprocess.run')
    def test_download_import(self, run, validate):
        def receive(args):
            self.assertEqual(args[1], self.url)
            with zipfile.ZipFile(Path(args[2])/'package.zip', 'w') as archive:
                archive.writestr('Demo.asi', b'demo')
                archive.writestr('Demo.ini', b'enabled=true')
            return SimpleNamespace(returncode=0)
        run.side_effect = receive
        with patch.object(Path, 'is_file', return_value=True):
            path = mm.download(self.url, self.folder)
        validate.assert_called_once_with(self.url)
        result = mm.import_package(self.hub, path, 'Demo', '', self.source)
        self.assertEqual(result['source'], self.source)
        self.assertEqual(len(result['files']), 2)

    @patch('mod_manager.url_ok')
    @patch('mod_manager.subprocess.run')
    def test_reject_html(self, run, validate):
        def receive(args):
            (Path(args[2])/'package.zip').write_bytes(b'<html>Forbidden</html>')
            return SimpleNamespace(returncode=0)
        run.side_effect = receive
        with patch.object(Path, 'is_file', return_value=True), self.assertRaisesRegex(ValueError, 'ZIP'):
            mm.download(self.url, self.folder)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_desktop_stage_import(self):
        stage = 'a'*32
        folder = self.hub.DATA/'staging'/('site-'+stage)
        folder.mkdir(parents=True)
        with zipfile.ZipFile(folder/'package.zip','w') as archive:
            archive.writestr('Demo.asi',b'demo')
            archive.writestr('Demo.ini',b'config')
        path = mm.take_site_zip(self.hub.DATA,stage,self.folder)
        self.assertFalse(folder.exists())
        result = mm.import_package(self.hub,path,'Demo','',self.source)
        self.assertEqual(result['source'],self.source)
        self.assertEqual(len(result['files']),2)

    def test_invalid_stage(self):
        for stage in ['../mods','',None,'a'*33]:
            with self.assertRaises(ValueError):
                mm.take_site_zip(self.hub.DATA,stage,self.folder)
