"""Release notes name the images the release ships, and only real upstream notes."""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
OE_TAG = 'sha-49e41977-1'


class ReleaseNotesTest(unittest.TestCase):

    def notes(self, gh_script):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / 'scripts').mkdir()
            shutil.copy(ROOT / 'scripts/build-release-notes.sh', root / 'scripts/build-release-notes.sh')
            (root / 'docker-compose.yml').write_text(
                'services:\n  oe.openelis.org:\n    image: itechuw/openelis-global-2:' + OE_TAG + '@sha256:' + 'a' * 64 + '\n')
            (root / 'docker-compose.analyzers.yml').write_text(
                'services:\n  openelis-analyzer-bridge:\n    image: itechuw/openelis-global-2-analyzer-bridge:'
                + OE_TAG + '@sha256:' + 'b' * 64 + '\n')
            bins = root / 'bin'
            bins.mkdir()
            (bins / 'gh').write_text(gh_script)
            (bins / 'gh').chmod(0o755)
            result = subprocess.run(
                [str(root / 'scripts/build-release-notes.sh')], cwd=root, capture_output=True, text=True,
                env={**os.environ, 'PATH': str(bins) + os.pathsep + os.environ['PATH'], 'DISTRO_VERSION': '3.6.0'})
            self.assertEqual(0, result.returncode, result.stderr)
            return result.stdout

    def test_the_bridge_is_named_as_the_image_published_with_openelis(self):
        out = self.notes('#!/bin/sh\nexit 1\n')
        self.assertIn('**Analyzer Bridge**: `' + OE_TAG + '`, published with this OpenELIS Global build', out)
        self.assertNotIn('openelis-analyzer-bridge/releases', out)
        self.assertNotIn('## Analyzer Bridge', out)
        self.assertNotIn('releases/tag/)', out)

    def test_a_missing_upstream_release_reads_as_no_notes_not_an_error_body(self):
        out = self.notes('#!/bin/sh\nprintf \'{"message":"Not Found","status":"404"}\\n\'\nexit 1\n')
        self.assertNotIn('Not Found', out)
        self.assertIn('_No upstream GitHub Release published for `' + OE_TAG + '`.', out)

    def test_a_published_upstream_release_body_is_included(self):
        out = self.notes('#!/bin/sh\nprintf "Upstream fixes for the release\\n"\n')
        self.assertIn('## OpenELIS Global ' + OE_TAG + '\n\nUpstream fixes for the release', out)


if __name__ == '__main__':
    unittest.main()
