import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

import launcher_updates


class VodkaRetryTests(unittest.TestCase):
    url = 'https://git.gtahub.st/skuza/vodka/releases/download/v0.9.0/vodka-win64.zip'

    def test_address_error_retries_over_ipv4(self):
        error = OSError()
        error.winerror = 10049

        def download(args, **kwargs):
            self.assertIn('--ipv4', args)
            self.assertEqual(args[-1], self.url)
            Path(args[args.index('--output') + 1]).write_bytes(b'archive')

        with patch('urllib.request.urlopen', side_effect=urllib.error.URLError(error)), \
                patch.dict('os.environ', SystemRoot='Windows'), \
                patch('subprocess.run', side_effect=download):
            with launcher_updates.open_archive(urllib.request.Request(self.url), 45) as stream:
                self.assertEqual(stream.read(), b'archive')

    def test_other_errors_and_hosts_do_not_retry(self):
        for code, url in [(10049, 'https://example.com/file.zip'), (10060, self.url)]:
            error = OSError()
            error.winerror = code
            with patch('urllib.request.urlopen', side_effect=urllib.error.URLError(error)), \
                    patch('subprocess.run') as run, self.assertRaises(urllib.error.URLError):
                with launcher_updates.open_archive(urllib.request.Request(url), 45):
                    self.fail()
            run.assert_not_called()
