"""Deployment pins must survive beyond the temporary build-cache lifetime."""
import pathlib
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ReleasePinsTest(unittest.TestCase):
    def check_pin(self, reference):
        with tempfile.TemporaryDirectory() as directory:
            compose = pathlib.Path(directory) / 'compose.yaml'
            compose.write_text('services:\n  app:\n    image: ' + reference + '\n')
            return subprocess.run(
                [str(ROOT / 'scripts/check-release-pins.sh'), str(compose)],
                capture_output=True, text=True,
            )

    def test_durable_digest_passes(self):
        self.assertEqual(0, self.check_pin('ghcr.io/digi-uw/openelis-global-2:png-candidate@sha256:' + 'a' * 64).returncode)

    def test_floating_tag_is_rejected(self):
        result = self.check_pin('itechuw/openelis-global-2:develop')
        self.assertNotEqual(0, result.returncode)
        self.assertIn('immutable digest', result.stderr)

    def test_temporary_cache_is_rejected_even_with_a_digest(self):
        result = self.check_pin('ghcr.io/digi-uw/openelis-global-2/e2e-cache/app@sha256:' + 'a' * 64)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('temporary CI-cache', result.stderr)


class BridgePairingTest(unittest.TestCase):
    """OpenELIS activates an analyzer only when the Bridge acknowledges with the
    contract of the same build (OGC-1793: OpenELIS 49e41977 refused every
    activation from the standalone Bridge 3.5.0)."""

    OE = 'itechuw/openelis-global-2:sha-49e41977-1@sha256:' + 'a' * 64

    def check_pair(self, bridge):
        with tempfile.TemporaryDirectory() as directory:
            core = pathlib.Path(directory) / 'docker-compose.yml'
            analyzers = pathlib.Path(directory) / 'docker-compose.analyzers.yml'
            core.write_text('services:\n  oe.openelis.org:\n    image: ' + self.OE + '\n')
            analyzers.write_text('services:\n  openelis-analyzer-bridge:\n    image: ' + bridge + '\n')
            return subprocess.run(
                [str(ROOT / 'scripts/check-release-pins.sh'), str(core), str(analyzers)],
                capture_output=True, text=True,
            )

    def test_bridge_published_with_the_pinned_openelis_build_passes(self):
        result = self.check_pair('itechuw/openelis-global-2-analyzer-bridge:sha-49e41977-1@sha256:' + 'b' * 64)
        self.assertEqual(0, result.returncode, result.stderr)

    def test_standalone_bridge_release_is_rejected(self):
        result = self.check_pair('itechuw/openelis-analyzer-bridge:3.5.0@sha256:' + 'b' * 64)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('published with the pinned OpenELIS build', result.stderr)

    def test_bridge_of_another_openelis_build_is_rejected(self):
        result = self.check_pair('itechuw/openelis-global-2-analyzer-bridge:sha-0123abcd-2@sha256:' + 'b' * 64)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('published with the pinned OpenELIS build', result.stderr)

    def test_the_shipped_pins_are_a_pair(self):
        result = subprocess.run([str(ROOT / 'scripts/check-release-pins.sh')], capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)


class ReleaseUpdateTest(unittest.TestCase):
    """A release moves OpenELIS and the Bridge published with it to one tag."""

    def pin(self, bridge, *tags):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / 'scripts').mkdir()
            shutil.copy(ROOT / 'scripts/pin-versions.sh', root / 'scripts/pin-versions.sh')
            (root / 'docker-compose.yml').write_text(
                'services:\n  backend:\n    image: ghcr.io/digi-uw/openelis-global-2:png-candidate@sha256:' + 'a' * 64 +
                '\n  frontend:\n    image: ghcr.io/digi-uw/openelis-global-2-frontend:png-candidate@sha256:' + 'a' * 64 + '\n')
            (root / 'docker-compose.analyzers.yml').write_text('services:\n  bridge:\n    image: ' + bridge + '\n')
            docker = root / 'docker'
            docker.write_text('#!/bin/sh\nprintf "Digest: sha256:' + 'b' * 64 + '\\n"\n')
            docker.chmod(0o755)
            result = subprocess.run([str(root / 'scripts/pin-versions.sh'), *tags],
                                    env={**os.environ, 'PATH': str(root) + os.pathsep + os.environ['PATH']},
                                    capture_output=True, text=True)
            return (result, (root / 'docker-compose.yml').read_text(),
                    (root / 'docker-compose.analyzers.yml').read_text())

    def test_release_replaces_both_candidate_images_and_moves_the_bridge_with_openelis(self):
        result, core, analyzers = self.pin(
            'itechuw/openelis-global-2-analyzer-bridge:sha-49e41977-1@sha256:' + 'a' * 64, '4.0.0')
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn('itechuw/openelis-global-2:4.0.0@sha256:' + 'b' * 64, core)
        self.assertIn('itechuw/openelis-global-2-frontend:4.0.0@sha256:' + 'b' * 64, core)
        self.assertNotIn('png-candidate', core)
        self.assertIn('itechuw/openelis-global-2-analyzer-bridge:4.0.0@sha256:' + 'b' * 64, analyzers)

    def test_a_standalone_bridge_pin_becomes_the_bridge_published_with_openelis(self):
        result, _, analyzers = self.pin('itechuw/openelis-analyzer-bridge:3.5.0@sha256:' + 'a' * 64, '4.0.0')
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn('itechuw/openelis-global-2-analyzer-bridge:4.0.0@sha256:' + 'b' * 64, analyzers)
        self.assertNotIn('itechuw/openelis-analyzer-bridge:', analyzers)

    def test_a_separate_bridge_tag_is_refused(self):
        result, _, analyzers = self.pin(
            'itechuw/openelis-global-2-analyzer-bridge:sha-49e41977-1@sha256:' + 'a' * 64, '4.0.0', '3.6.0')
        self.assertEqual(2, result.returncode)
        self.assertIn('Usage: pin-versions.sh OE_TAG', result.stderr)
        self.assertIn('the Analyzer Bridge takes the OpenELIS tag', result.stderr)
        self.assertIn('sha-49e41977-1', analyzers)
