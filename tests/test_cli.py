import unittest
from pathlib import Path

from denza.cli import _live_segment_index


class LiveSegmentIndexTests(unittest.TestCase):
    def test_extracts_numeric_segment_suffix(self):
        self.assertEqual(_live_segment_index(Path("live_segment_007.mp4"), 0), 7)

    def test_extracts_first_numeric_group_from_segment_stem(self):
        self.assertEqual(_live_segment_index(Path("live_segment_123_part.mp4"), 4), 123)

    def test_uses_fallback_when_filename_has_no_number(self):
        self.assertEqual(_live_segment_index(Path("live_segment_final.mp4"), 4), 4)


if __name__ == "__main__":
    unittest.main()
