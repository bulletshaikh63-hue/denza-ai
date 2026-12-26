import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from denza.transcription import (
    TranscriptionUnavailable,
    transcribe_authorized_media,
)


class TranscriptionBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.media = Path(self.tmp.name) / "authorized.mp4"
        self.media.write_bytes(b"test fixture")

    def tearDown(self):
        self.tmp.cleanup()

    def adapter(self, _path):
        return [
            {"text": "Hello", "start": 0.0, "end": 0.4},
            {"text": "world.", "start": 0.4, "end": 0.9},
        ]

    def test_requires_explicit_authorization(self):
        with self.assertRaises(PermissionError):
            transcribe_authorized_media(self.media, authorized=False,
                                        transcriber=self.adapter,
                                        provider_name="mock")

    def test_requires_configured_provider(self):
        with self.assertRaises(TranscriptionUnavailable):
            transcribe_authorized_media(self.media, authorized=True)

    def test_normalizes_authorized_local_transcript(self):
        result = transcribe_authorized_media(
            self.media, authorized=True, transcriber=self.adapter,
            provider_name="test-adapter", language="en", media_duration=1.0,
        )
        self.assertEqual(result.provider, "test-adapter")
        self.assertEqual(len(result.words), 2)
        self.assertEqual(result.words[-1].text, "world.")

    def test_rejects_segments_outside_media_duration(self):
        def bad(_path):
            return [{"text": "late", "start": 1.0, "end": 2.0}]
        with self.assertRaises(ValueError):
            transcribe_authorized_media(
                self.media, authorized=True, transcriber=bad,
                provider_name="test-adapter", media_duration=1.5,
            )

    def test_rejects_missing_local_file(self):
        with self.assertRaises(FileNotFoundError):
            transcribe_authorized_media(
                Path(self.tmp.name) / "missing.mp4", authorized=True,
                transcriber=self.adapter, provider_name="test-adapter",
            )


if __name__ == "__main__":
    unittest.main()
