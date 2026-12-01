import unittest
from unittest.mock import Mock

from visual_effects import TimedCircleEffect


class TimedCircleEffectTests(unittest.TestCase):
    def test_effect_interpolates_radius_and_fades_alpha(self):
        effect = TimedCircleEffect(
            10,
            20,
            1.0,
            2,
            12,
            (255, 100, 0, 200),
            filled=True,
        )
        camera = Mock()
        camera.world_to_screen.return_value = (30.4, 40.6)
        draw_circle = Mock()

        effect.update(0.5)
        self.assertTrue(effect.draw(camera, draw_circle))
        draw_circle.assert_called_once_with(30, 41, 7, 255, 100, 0, 100, True)

    def test_effect_expires_at_its_duration(self):
        effect = TimedCircleEffect(0, 0, 0.2, 1, 5, (1, 2, 3, 255))
        draw_circle = Mock()

        effect.update(0.2)

        self.assertTrue(effect.is_finished)
        self.assertFalse(effect.draw(Mock(), draw_circle))
        draw_circle.assert_not_called()

    def test_effect_rejects_invalid_duration_and_color(self):
        with self.assertRaises(ValueError):
            TimedCircleEffect(0, 0, 0, 1, 2, (1, 2, 3, 255))
        with self.assertRaises(ValueError):
            TimedCircleEffect(0, 0, 1, 1, 2, (1, 2, 3))


if __name__ == "__main__":
    unittest.main()
