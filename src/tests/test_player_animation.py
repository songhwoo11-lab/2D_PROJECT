import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from game_config import PLAYER_INVULNERABILITY_SECONDS
from player import (
    PLAYER_ANIMATION_FRAME_HEIGHT,
    PLAYER_ANIMATION_FRAME_SECONDS,
    PLAYER_ANIMATION_FRAME_WIDTH,
    PLAYER_DIE_ANIMATION_SECONDS,
    PLAYER_DIE_HOLD_SECONDS,
    PLAYER_DIE_INTRO_HOLD_SECONDS,
    PLAYER_DIE_ZOOM_SCALE,
    PLAYER_HIT_ANIMATION_SECONDS,
    Player,
    PlayerAnimation,
)


class PlayerAnimationStateTests(unittest.TestCase):
    def make_player(self, **kwargs):
        return Player(0.0, 0.0, radius=15, **kwargs)

    def test_default_animation_is_standing_frame_zero(self):
        player = self.make_player()

        self.assertIs(player.animation_action, PlayerAnimation.STAND)
        self.assertEqual(player.animation_frame, 0)
        self.assertFalse(player.facing_left)

    def test_movement_switches_between_stand_and_run(self):
        player = self.make_player()

        player.set_movement(1.0, 0.0)
        self.assertIs(player.animation_action, PlayerAnimation.RUN)

        player.set_movement(0.0, 0.0)
        self.assertIs(player.animation_action, PlayerAnimation.STAND)

    def test_stand_and_run_loop_through_all_frames(self):
        player = self.make_player()
        player.set_movement(1.0, 0.0)

        player.update(PLAYER_ANIMATION_FRAME_SECONDS)
        self.assertEqual(player.animation_frame, 1)

        player.update(PLAYER_ANIMATION_FRAME_SECONDS * 7)
        self.assertEqual(player.animation_frame, 0)
        self.assertIs(player.animation_action, PlayerAnimation.RUN)

    def test_aim_at_sets_facing_from_the_world_cursor(self):
        player = self.make_player()

        player.aim_at(player.x - 10.0, player.y)
        self.assertTrue(player.facing_left)

        player.aim_at(player.x + 10.0, player.y)
        self.assertFalse(player.facing_left)

    def test_hit_animation_plays_all_frames_over_one_second(self):
        player = self.make_player()

        player.take_damage(10)
        self.assertIs(player.animation_action, PlayerAnimation.HIT)
        self.assertEqual(player.animation_frame, 0)
        self.assertTrue(player.is_hit_animating)

        for frame in range(1, 8):
            player.update(PLAYER_HIT_ANIMATION_SECONDS / 8)
            self.assertEqual(player.animation_frame, frame)

        player.update(PLAYER_HIT_ANIMATION_SECONDS / 8)

        self.assertIs(player.animation_action, PlayerAnimation.STAND)
        self.assertFalse(player.is_hit_animating)

    def test_hit_animation_returns_to_run_while_moving(self):
        player = self.make_player()
        player.set_movement(1.0, 0.0)

        player.take_damage(10)
        player.update(PLAYER_HIT_ANIMATION_SECONDS)

        self.assertIs(player.animation_action, PlayerAnimation.RUN)

    def test_die_intro_zooms_in_before_the_death_frames_play(self):
        player = self.make_player()

        player.take_damage(player.max_hp)
        self.assertIs(player.animation_action, PlayerAnimation.STAND)
        self.assertEqual(player.animation_frame, 0)
        self.assertTrue(player.is_die_intro)
        self.assertTrue(player.is_die_animating)
        self.assertAlmostEqual(player.die_zoom_scale, 1.0)
        self.assertFalse(player.is_die_animation_finished)
        self.assertFalse(player.is_ready_for_defeat)

        player.update(PLAYER_DIE_INTRO_HOLD_SECONDS / 2)
        self.assertTrue(player.is_die_intro)
        self.assertIs(player.animation_action, PlayerAnimation.STAND)
        self.assertEqual(player.animation_frame, 0)
        self.assertAlmostEqual(player.die_zoom_scale, 1.5)

        player.update(PLAYER_DIE_INTRO_HOLD_SECONDS / 2)
        self.assertFalse(player.is_die_intro)
        self.assertIs(player.animation_action, PlayerAnimation.DIE)
        self.assertEqual(player.animation_frame, 0)
        self.assertAlmostEqual(player.die_zoom_scale, PLAYER_DIE_ZOOM_SCALE)
        self.assertFalse(player.is_ready_for_defeat)

    def test_die_animation_then_final_half_second_hold(self):
        player = self.make_player()
        player.take_damage(player.max_hp)
        player.update(PLAYER_DIE_INTRO_HOLD_SECONDS)

        for frame in range(1, 8):
            player.update(PLAYER_DIE_ANIMATION_SECONDS / 8)
            self.assertEqual(player.animation_frame, frame)
            self.assertFalse(player.is_ready_for_defeat)

        player.update(PLAYER_DIE_ANIMATION_SECONDS / 8)
        self.assertEqual(player.animation_frame, 7)
        self.assertTrue(player.is_die_animation_finished)
        self.assertFalse(player.is_ready_for_defeat)
        self.assertAlmostEqual(player.die_zoom_scale, PLAYER_DIE_ZOOM_SCALE)

        player.update(PLAYER_DIE_HOLD_SECONDS / 2)
        self.assertEqual(player.animation_frame, 7)
        self.assertIs(player.animation_action, PlayerAnimation.DIE)
        self.assertFalse(player.is_ready_for_defeat)

        player.update(PLAYER_DIE_HOLD_SECONDS / 2)
        self.assertEqual(player.animation_frame, 7)
        self.assertTrue(player.is_ready_for_defeat)

        player.update(1.0)
        self.assertEqual(player.animation_frame, 7)

    def test_die_sequence_finishes_in_one_large_update(self):
        player = self.make_player()
        player.take_damage(player.max_hp)

        player.update(
            PLAYER_DIE_INTRO_HOLD_SECONDS
            + PLAYER_DIE_ANIMATION_SECONDS
            + PLAYER_DIE_HOLD_SECONDS
        )

        self.assertEqual(player.animation_frame, 7)
        self.assertIs(player.animation_action, PlayerAnimation.DIE)
        self.assertTrue(player.is_die_animation_finished)
        self.assertTrue(player.is_ready_for_defeat)

    def test_player_does_not_blink_or_flash_during_the_death_sequence(self):
        player = self.make_player()
        flash_image = MagicMock()
        player.flash_image = flash_image
        player.image = MagicMock()
        player.take_damage(player.max_hp)

        player.update(0.1)
        self.assertTrue(player.is_invulnerable)
        self.assertTrue(player.is_visible)

        player.draw()
        flash_image.draw.assert_not_called()

    def test_reset_animation_clears_one_shot_states(self):
        player = self.make_player()
        player.set_movement(1.0, 0.0)
        player.take_damage(player.max_hp)
        player.update(
            PLAYER_DIE_INTRO_HOLD_SECONDS
            + PLAYER_DIE_ANIMATION_SECONDS
            + PLAYER_DIE_HOLD_SECONDS
        )

        player.reset_animation()

        self.assertIs(player.animation_action, PlayerAnimation.STAND)
        self.assertEqual(player.animation_frame, 0)
        self.assertFalse(player.is_hit_animating)
        self.assertFalse(player.is_die_animating)
        self.assertFalse(player.is_die_intro)
        self.assertFalse(player.is_die_animation_finished)
        self.assertFalse(player.is_ready_for_defeat)
        self.assertAlmostEqual(player.die_zoom_scale, 1.0)
        self.assertFalse(player.facing_left)


class PlayerAnimationDrawTests(unittest.TestCase):
    def make_sheet_player(self):
        sheet = MagicMock()
        sheet.h = 600
        player = Player(0.0, 0.0, animation_sheet=sheet, radius=15)
        player.set_screen_position(100.0, 200.0)
        return player, sheet

    def test_draw_clips_the_current_action_row_and_frame(self):
        player, sheet = self.make_sheet_player()

        player.draw()

        sheet.clip_composite_draw.assert_called_once_with(
            0,
            450,
            PLAYER_ANIMATION_FRAME_WIDTH,
            PLAYER_ANIMATION_FRAME_HEIGHT,
            0.0,
            "",
            100.0,
            200.0,
            30.0,
            30.0,
        )

        sheet.clip_composite_draw.reset_mock()
        player.set_movement(1.0, 0.0)
        player.update(PLAYER_ANIMATION_FRAME_SECONDS)
        player.draw()

        sheet.clip_composite_draw.assert_called_once_with(
            PLAYER_ANIMATION_FRAME_WIDTH,
            300,
            PLAYER_ANIMATION_FRAME_WIDTH,
            PLAYER_ANIMATION_FRAME_HEIGHT,
            0.0,
            "",
            100.0,
            200.0,
            30.0,
            30.0,
        )

    def test_draw_flips_the_sheet_when_the_cursor_is_to_the_left(self):
        player, sheet = self.make_sheet_player()
        player.aim_at(player.x - 10.0, player.y)

        player.draw()

        self.assertEqual(sheet.clip_composite_draw.call_args.args[5], "h")

    def test_draw_uses_hit_and_die_rows(self):
        player, sheet = self.make_sheet_player()

        player.take_damage(10)
        player.draw()
        hit_bottom = sheet.clip_composite_draw.call_args.args[1]

        player.update(PLAYER_INVULNERABILITY_SECONDS)
        player.take_damage(player.hp)
        player.update(PLAYER_DIE_INTRO_HOLD_SECONDS)
        player.draw()
        die_bottom = sheet.clip_composite_draw.call_args.args[1]

        self.assertEqual(hit_bottom, 150)
        self.assertEqual(die_bottom, 0)

    def test_flash_image_is_still_used_during_the_hit_animation(self):
        sheet = MagicMock()
        sheet.h = 600
        flash_image = MagicMock()
        player = Player(
            0.0,
            0.0,
            animation_sheet=sheet,
            flash_image=flash_image,
            radius=15,
        )

        player.take_damage(10)
        player.draw()

        flash_image.draw.assert_called_once_with(0.0, 0.0, 30.0, 30.0)
        sheet.clip_composite_draw.assert_not_called()

    def test_incomplete_animation_sheet_falls_back_to_the_static_player_image(self):
        image = MagicMock()
        player = Player(
            0.0,
            0.0,
            image=image,
            animation_sheet=SimpleNamespace(clip_composite_draw=None),
            radius=15,
        )

        player.draw()

        image.draw.assert_called_once_with(0.0, 0.0, 30.0, 30.0)


if __name__ == "__main__":
    unittest.main()
