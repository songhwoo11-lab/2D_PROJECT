import unittest
from unittest.mock import MagicMock

from game_config import (
    PLAYER_BLINK_INTERVAL_SECONDS,
    PLAYER_HIT_FLASH_SECONDS,
    PLAYER_INVULNERABILITY_SECONDS,
)
from player import Player


class PlayerHealTests(unittest.TestCase):
    def test_heal_restores_hp(self):
        player = Player(0, 0)
        player.hp = 50

        healed = player.heal(10)

        self.assertEqual(healed, 10)
        self.assertEqual(player.hp, 60)

    def test_heal_does_not_exceed_max_hp(self):
        player = Player(0, 0)
        player.hp = 95

        healed = player.heal(10)

        self.assertEqual(healed, 5)
        self.assertEqual(player.hp, player.max_hp)

    def test_full_hp_accepts_no_healing(self):
        player = Player(0, 0)

        healed = player.heal(10)

        self.assertEqual(healed, 0)
        self.assertEqual(player.hp, player.max_hp)

    def test_negative_heal_is_rejected(self):
        player = Player(0, 0)

        with self.assertRaises(ValueError):
            player.heal(-1)


class PlayerHpTrailTests(unittest.TestCase):
    def test_damage_keeps_the_trailing_hp_during_the_delay(self):
        player = Player(0, 0)

        player.take_damage(30)
        player.update_hp_trail(0.1)

        self.assertEqual(player.hp, 70)
        self.assertEqual(player.hp_trail.value, 100)

    def test_trailing_hp_drains_towards_the_current_hp_after_the_delay(self):
        player = Player(0, 0)
        player.take_damage(30)
        player.update_hp_trail(player.hp_trail.delay)

        player.update_hp_trail(0.1)

        self.assertLess(player.hp_trail.value, 100)
        self.assertGreater(player.hp_trail.value, 70)

    def test_trailing_hp_stops_at_the_current_hp(self):
        player = Player(0, 0)
        player.take_damage(30)
        for _ in range(100):
            player.update_hp_trail(0.1)

        self.assertEqual(player.hp_trail.value, 70)

    def test_healing_snaps_the_trailing_hp_immediately(self):
        player = Player(0, 0)
        player.take_damage(30)
        player.update_hp_trail(player.hp_trail.delay)
        player.update_hp_trail(0.1)

        player.heal(10)
        player.update_hp_trail(0.0)

        self.assertEqual(player.hp, 80)
        self.assertEqual(player.hp_trail.value, 80)

    def test_reset_snaps_the_trailing_hp_to_maximum(self):
        player = Player(0, 0)
        player.take_damage(30)

        player.hp = player.max_hp
        player.reset_hp_trail()

        self.assertEqual(player.hp_trail.value, player.max_hp)


class PlayerDrawTests(unittest.TestCase):
    def test_draw_rotates_the_image_when_an_angle_is_given(self):
        image = MagicMock()
        player = Player(10, 20, image=image, radius=15)

        player.draw(angle=1.25)

        image.rotate_draw.assert_called_once_with(1.25, 10, 20, 30, 30)
        image.draw.assert_not_called()

    def test_draw_sets_and_restores_transparency(self):
        image = MagicMock()
        player = Player(10, 20, image=image, radius=15)

        player.draw(opacity=0.25)

        self.assertEqual(image.opacify.call_args_list[0].args, (0.25,))
        self.assertEqual(image.opacify.call_args_list[1].args, (1.0,))
        image.draw.assert_called_once_with(10, 20, 30, 30)

    def test_draw_scales_the_image_when_a_scale_is_given(self):
        image = MagicMock()
        player = Player(10, 20, image=image, radius=15)

        player.draw(scale=0.25)

        image.draw.assert_called_once_with(10, 20, 7.5, 7.5)

    def test_draw_uses_the_stored_render_transform_until_it_is_reset(self):
        image = MagicMock(rotate_draw=MagicMock(), opacify=MagicMock())
        player = Player(10, 20, image=image, radius=15)
        player.render_angle = 1.25
        player.render_opacity = 0.5
        player.render_scale = 0.25

        player.draw()

        image.rotate_draw.assert_called_once_with(1.25, 10, 20, 7.5, 7.5)
        self.assertEqual(image.opacify.call_args_list[0].args, (0.5,))
        self.assertEqual(image.opacify.call_args_list[-1].args, (1.0,))

        player.reset_render_transform()
        image.rotate_draw.reset_mock()
        image.opacify.reset_mock()
        image.draw.reset_mock()

        player.draw()

        image.rotate_draw.assert_not_called()
        image.opacify.assert_not_called()
        image.draw.assert_called_once_with(10, 20, 30, 30)


class PlayerInvulnerabilityTests(unittest.TestCase):
    def test_take_damage_starts_invulnerability(self):
        player = Player(0, 0)

        defeated = player.take_damage(30)

        self.assertFalse(defeated)
        self.assertEqual(player.hp, 70)
        self.assertTrue(player.is_invulnerable)
        self.assertTrue(player.is_flashing_white)
        self.assertTrue(player.is_visible)

    def test_damage_during_invulnerability_is_ignored(self):
        player = Player(0, 0)
        player.take_damage(30)

        defeated = player.take_damage(30)

        self.assertFalse(defeated)
        self.assertEqual(player.hp, 70)

    def test_invulnerability_expires_after_zero_point_three_seconds(self):
        player = Player(0, 0)
        player.take_damage(30)

        player.update(PLAYER_INVULNERABILITY_SECONDS)

        self.assertFalse(player.is_invulnerable)
        self.assertFalse(player.is_flashing_white)
        player.take_damage(20)
        self.assertEqual(player.hp, 50)

    def test_invulnerability_counts_down_and_ignored_hits_do_not_refresh_it(self):
        player = Player(0, 0)
        player.take_damage(10)
        player.update(0.1)
        self.assertAlmostEqual(player._invulnerability_remaining, 0.2)

        player.take_damage(10)

        self.assertAlmostEqual(player._invulnerability_remaining, 0.2)
        self.assertEqual(player.hp, 90)

        player.update(0.2)
        player.take_damage(10)
        self.assertAlmostEqual(
            player._invulnerability_remaining, PLAYER_INVULNERABILITY_SECONDS
        )
        self.assertAlmostEqual(
            player._hit_flash_remaining, PLAYER_HIT_FLASH_SECONDS
        )
        self.assertEqual(player.hp, 80)

    def test_player_blinks_rapidly_during_invulnerability(self):
        player = Player(0, 0)
        player.take_damage(10)

        self.assertTrue(player.is_visible)
        player.update(PLAYER_BLINK_INTERVAL_SECONDS)
        self.assertFalse(player.is_visible)
        player.update(PLAYER_BLINK_INTERVAL_SECONDS)
        self.assertTrue(player.is_visible)
        player.update(PLAYER_BLINK_INTERVAL_SECONDS)
        self.assertFalse(player.is_visible)

    def test_draw_uses_the_player_shaped_flash_image_then_blinks(self):
        image = MagicMock()
        flash_image = MagicMock()
        player = Player(
            20, 20, image=image, flash_image=flash_image, radius=15
        )
        player.take_damage(10)

        player.draw()
        flash_image.draw.assert_called_once_with(20.0, 20.0, 30.0, 30.0)
        image.draw.assert_not_called()

        player.update(PLAYER_HIT_FLASH_SECONDS)
        flash_image.draw.reset_mock()
        image.draw.reset_mock()
        player.draw()
        flash_image.draw.assert_not_called()
        image.draw.assert_not_called()

        player.update(PLAYER_BLINK_INTERVAL_SECONDS)
        flash_image.draw.reset_mock()
        image.draw.reset_mock()
        player.draw()
        flash_image.draw.assert_not_called()
        image.draw.assert_called_once_with(20.0, 20.0, 30.0, 30.0)

    def test_flash_image_falls_back_to_the_player_image_when_missing(self):
        image = MagicMock()
        player = Player(20, 20, image=image, radius=15)
        player.take_damage(10)

        player.draw()

        image.draw.assert_called_once_with(20.0, 20.0, 30.0, 30.0)


if __name__ == "__main__":
    unittest.main()
