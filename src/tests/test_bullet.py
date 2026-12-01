import math
import unittest
from unittest.mock import Mock, patch

from bullet import BULLET_TRAIL_COLOR, BULLET_TRAIL_LENGTH, Bullet
from game_config import BULLET_SIZE


class BulletDrawTests(unittest.TestCase):
    def test_draw_adds_a_trail_behind_the_projectile(self):
        image = Mock()
        bullet = Bullet(0, 0, math.pi / 2, image)
        bullet.set_screen_position(20, 30)

        with patch("bullet.pico2d.draw_line") as draw_line:
            bullet.draw()

        draw_line.assert_called_once_with(
            20 - math.cos(math.pi / 2) * BULLET_TRAIL_LENGTH,
            30 - BULLET_TRAIL_LENGTH,
            20,
            30,
            *BULLET_TRAIL_COLOR,
        )
        image.rotate_draw.assert_called_once_with(
            math.pi / 2 - math.pi / 4,
            20,
            30,
            BULLET_SIZE,
            BULLET_SIZE,
        )


if __name__ == "__main__":
    unittest.main()
