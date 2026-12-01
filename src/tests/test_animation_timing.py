import unittest

from animation_timing import advance_looping_frame, frame_from_elapsed


class AnimationTimingTests(unittest.TestCase):
    def test_frame_index_clamps_to_last_frame(self):
        self.assertEqual(frame_from_elapsed(0.3, 0.1, 3), 2)
        self.assertEqual(frame_from_elapsed(1.0, 0.1, 3), 2)

    def test_frame_index_handles_float_boundary_rounding(self):
        self.assertEqual(frame_from_elapsed(0.3 - 1e-12, 0.1, 8), 3)

    def test_looping_frame_retains_partial_frame_time(self):
        frame, elapsed = advance_looping_frame(0, 0.0, 0.25, 0.1, 8)

        self.assertEqual(frame, 2)
        self.assertAlmostEqual(elapsed, 0.05)

    def test_looping_frame_wraps_after_multiple_cycles(self):
        frame, elapsed = advance_looping_frame(7, 0.0, 0.2, 0.1, 8)

        self.assertEqual(frame, 1)
        self.assertAlmostEqual(elapsed, 0.0)

    def test_invalid_frame_timing_is_rejected(self):
        with self.assertRaises(ValueError):
            frame_from_elapsed(0.0, 0.0, 8)
        with self.assertRaises(ValueError):
            advance_looping_frame(0, 0.0, -0.1, 0.1, 8)


if __name__ == "__main__":
    unittest.main()
