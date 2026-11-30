import unittest
from unittest.mock import patch

import game_world
from enemy import ASSASSIN_HITBOX_RADIUS, ASSASSIN_SPRITE_SCALE, EnemyType
from enemy_types import (
    ASSASSIN_ANIMATION_FRAMES_PER_ACTION,
    ASSASSIN_BASIC_ATTACK_HIT_FRAME,
    ASSASSIN_BASIC_ATTACK_SECONDS,
    ASSASSIN_BULLET_HIT_SECONDS,
    ASSASSIN_DIE_SECONDS,
    ASSASSIN_STRAIGHT_ATTACK_FIRE_FRAME,
    ASSASSIN_STRAIGHT_ATTACK_FIRE_SECONDS,
    ASSASSIN_STRAIGHT_ATTACK_FRAME_SECONDS,
    ASSASSIN_STRAIGHT_ATTACK_SECONDS,
    AssassinAnimation,
    AssassinEnemy,
)


class FakePlayer:
    def __init__(self):
        self.x = 200.0
        self.y = 0.0
        self.radius = 20.0
        self.is_defeated = False
        self.damage_taken = []

    def take_damage(self, amount):
        self.damage_taken.append(amount)


class FakeSheet:
    h = 682
    texture = "assassin-sheet-texture"

    def __init__(self):
        self.clip_calls = []

    def clip_composite_draw(
        self,
        left,
        bottom,
        width,
        height,
        angle,
        flip,
        x,
        y,
        draw_width,
        draw_height,
    ):
        self.clip_calls.append(
            (
                left,
                bottom,
                width,
                height,
                angle,
                flip,
                x,
                y,
                draw_width,
                draw_height,
            )
        )


class AssassinAnimationTests(unittest.TestCase):
    def setUp(self):
        game_world.clear()
        self.player = FakePlayer()
        self.sheet = FakeSheet()
        self.assassin = AssassinEnemy(
            0.0,
            0.0,
            player=self.player,
            animation_sheet=self.sheet,
        )
        self.assassin.draw_rectangle = lambda *args: None

    def tearDown(self):
        game_world.clear()

    def test_walk_advances_one_frame_every_frame_interval(self):
        self.player.x = self.assassin.FADE_DISTANCE + 100.0
        self.assassin.move_speed = 0.0
        self.assassin.update(0.1)
        self.assertEqual(self.assassin.animation_frame, 1)

        self.assassin.update(0.9)
        self.assertEqual(self.assassin.animation_frame, 10)

        self.assassin.update(0.6)
        self.assertEqual(self.assassin.animation_frame, 0)

    def test_moving_left_flips_the_sprite(self):
        self.player.x = 0.0
        self.assassin.x = 300.0

        self.assassin.update(0.1)

        self.assertTrue(self.assassin.facing_left)

    def test_basic_attack_damages_player_on_the_configured_frame(self):
        self.assertAlmostEqual(ASSASSIN_BASIC_ATTACK_SECONDS, 0.5)
        self.assassin.x = self.player.x - (
            self.assassin.radius + self.player.radius
        )
        self.assassin._attack_cooldown_remaining = 0.0
        hit_seconds = (
            ASSASSIN_BASIC_ATTACK_SECONDS
            / ASSASSIN_ANIMATION_FRAMES_PER_ACTION
            * ASSASSIN_BASIC_ATTACK_HIT_FRAME
        )

        self.assassin.update(0.05)
        self.assertTrue(self.assassin.is_basic_attack_animating)
        self.assertEqual(self.player.damage_taken, [])

        self.assassin.update(hit_seconds - 0.05 - 0.01)
        self.assertEqual(self.player.damage_taken, [])

        self.assassin.update(0.02)
        self.assertEqual(self.player.damage_taken, [self.assassin.attack_damage])

    def test_basic_attack_animation_finishes_after_half_a_second(self):
        self.assassin._begin_basic_attack(0.0)

        self.assassin.update(ASSASSIN_BASIC_ATTACK_SECONDS - 0.01)
        self.assertTrue(self.assassin.is_basic_attack_animating)

        self.assassin.update(0.02)
        self.assertFalse(self.assassin.is_basic_attack_animating)

    def test_basic_attack_hits_even_with_an_active_previous_cooldown(self):
        self.assassin.x = self.player.x - (
            self.assassin.radius + self.player.radius
        )
        self.assassin._attack_cooldown_remaining = 0.5

        self.assassin.update(0.016)
        self.assertTrue(self.assassin.is_basic_attack_animating)

        self.assassin.update(0.8)

        self.assertEqual(self.player.damage_taken, [self.assassin.attack_damage])

    def test_basic_attack_hits_at_the_extended_range(self):
        self.assassin.x = self.player.x - (
            self.assassin.radius + self.player.radius
        )
        self.assassin.update(0.016)
        self.player.x = self.assassin.x + (
            self.assassin.radius
            + self.player.radius
            + self.assassin.BASIC_ATTACK_HIT_RANGE_BONUS
        )

        self.assassin.update(0.3)

        self.assertEqual(self.player.damage_taken, [self.assassin.attack_damage])

    def test_basic_attack_does_not_hit_beyond_the_extended_range(self):
        self.assassin.x = self.player.x - (
            self.assassin.radius + self.player.radius
        )
        self.assassin.update(0.016)
        self.player.x = self.assassin.x + (
            self.assassin.radius
            + self.player.radius
            + self.assassin.BASIC_ATTACK_HIT_RANGE_BONUS
            + 1.0
        )

        self.assassin.update(0.3)

        self.assertEqual(self.player.damage_taken, [])

    def test_basic_attack_does_not_damage_a_distant_player(self):
        self.player.x = 600.0
        self.assassin._begin_basic_attack(0.0)

        self.assassin.update(1.0)

        self.assertEqual(self.player.damage_taken, [])

    def test_walk_switches_to_attack_as_soon_as_player_is_in_melee_range(self):
        self.assassin.x = self.player.x - (
            self.assassin.radius + self.player.radius
        )
        self.assassin._attack_cooldown_remaining = 1.0

        self.assassin.update(0.016)

        self.assertTrue(self.assassin.is_basic_attack_animating)
        self.assertEqual(self.player.damage_taken, [])

    def test_bullet_hit_last_three_tenths_of_a_second(self):
        self.assertAlmostEqual(ASSASSIN_BULLET_HIT_SECONDS, 0.3)
        self.assassin.take_damage(1)

        self.assassin.update(ASSASSIN_BULLET_HIT_SECONDS - 0.01)
        self.assertTrue(self.assassin.is_bullet_hit_animating)

        self.assassin.update(0.02)
        self.assertFalse(self.assassin.is_bullet_hit_animating)

    def test_straight_attack_fires_on_seventh_frame_after_eight_tenths(self):
        self.player.x = 300.0
        self.assassin._attack_cooldown_remaining = 0.0
        self.assertEqual(ASSASSIN_STRAIGHT_ATTACK_FIRE_FRAME, 6)
        self.assertAlmostEqual(ASSASSIN_STRAIGHT_ATTACK_FIRE_SECONDS, 0.8)
        self.assertAlmostEqual(ASSASSIN_STRAIGHT_ATTACK_FRAME_SECONDS, 0.8 / 7)
        self.assertAlmostEqual(
            ASSASSIN_STRAIGHT_ATTACK_SECONDS,
            ASSASSIN_STRAIGHT_ATTACK_FRAME_SECONDS * 16,
        )

        self.assassin.update(0.7)
        self.assertFalse(self.assassin._straight_attack_fired)

        self.assassin.update(0.11)
        self.assertTrue(self.assassin._straight_attack_fired)
        self.assertTrue(self.assassin.is_strike_visible)

    def test_bullet_hit_interrupts_then_resumes_straight_attack(self):
        self.player.x = 300.0
        self.assassin._attack_cooldown_remaining = 0.0
        self.assassin.update(0.1)
        self.assertTrue(self.assassin.is_straight_attack_animating)

        self.assassin.take_damage(1)

        self.assertTrue(self.assassin.is_bullet_hit_animating)
        self.assertFalse(self.assassin.is_straight_attack_animating)

        self.assassin.update(ASSASSIN_BULLET_HIT_SECONDS)

        self.assertTrue(self.assassin.is_straight_attack_animating)
        self.assertFalse(self.assassin.is_bullet_hit_animating)

    def test_action_rows_select_the_correct_sheet_clip(self):
        self.assassin.animation_action = AssassinAnimation.BULLET_HIT
        self.assertEqual(self.assassin.animation_frame_rect, (0, 274, 128, 136))

        self.assassin.animation_action = AssassinAnimation.STRAIGHT_ATTACK
        self.assertEqual(self.assassin.animation_frame_rect, (0, 138, 128, 136))

        self.assassin.animation_action = AssassinAnimation.DIE
        self.assertEqual(self.assassin.animation_frame_rect, (0, 2, 128, 136))

    def test_death_animation_is_reported_until_it_finishes(self):
        self.assertAlmostEqual(ASSASSIN_DIE_SECONDS, 0.5)
        self.assassin.take_damage(self.assassin.hp)

        self.assertTrue(self.assassin.is_die_animating)

        self.assassin.update(ASSASSIN_DIE_SECONDS)

        self.assertFalse(self.assassin.is_die_animating)
        self.assertIs(self.assassin.animation_action, AssassinAnimation.DIE)

    def test_draw_uses_the_sheet_clip_and_flips_when_facing_left(self):
        self.assassin.x = 100.0
        self.assassin.y = 200.0
        self.assassin.animation_action = AssassinAnimation.BASIC_ATTACK
        self.assassin.animation_frame = 3
        self.assassin.facing_left = True

        with patch(
            "enemy_types.pico2d.SDL_SetTextureBlendMode", return_value=0
        ), patch("enemy_types.pico2d.SDL_SetTextureAlphaMod", return_value=0):
            self.assassin.draw()

        self.assertEqual(
            self.sheet.clip_calls,
            [
                (
                    384,
                    410,
                    128,
                    136,
                    0.0,
                    "h",
                    100.0,
                    200.0,
                    self.assassin.radius * 2 * ASSASSIN_SPRITE_SCALE,
                    self.assassin.radius * 2 * ASSASSIN_SPRITE_SCALE,
                )
            ],
        )

    def test_frames_and_hitbox_use_the_current_scale(self):
        self.assertEqual(ASSASSIN_SPRITE_SCALE, 1.2)
        self.assertEqual(ASSASSIN_HITBOX_RADIUS, 42.0)
        self.assertEqual(self.assassin.hitbox_radius, 42.0)
        self.assertEqual(self.assassin.hitbox_radius * 2, 84.0)


if __name__ == "__main__":
    unittest.main()
