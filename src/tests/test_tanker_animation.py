import unittest
from unittest.mock import patch

from bullet import Bullet
import game_world
from enemy import EnemyType
from enemy_types import (
    TANKER_ANIMATION_FRAME_BOXES,
    TANKER_ANIMATION_FRAME_HEIGHT,
    TANKER_ANIMATION_FRAME_SECONDS,
    TANKER_ANIMATION_FRAME_WIDTH,
    TANKER_ANIMATION_FRAMES_PER_ACTION,
    TANKER_ANIMATION_SHEET_HEIGHT,
    TANKER_BASIC_ATTACK_HIT_FRAME,
    TANKER_BULLET_HIT_SECONDS,
    TANKER_DIE_SECONDS,
    TANKER_JUMP_ATTACK_DIAMETER,
    TANKER_JUMP_ATTACK_DIVE_SECONDS,
    TANKER_JUMP_ATTACK_HIT_TIME,
    TANKER_JUMP_ATTACK_RADIUS,
    TANKER_JUMP_ATTACK_SPAWN_GRACE_SECONDS,
    TANKER_JUMP_ATTACK_SECONDS,
    TANKER_JUMP_ATTACK_TARGET_DIAMETER,
    TANKER_JUMP_ATTACK_TARGET_RADIUS,
    TANKER_JUMP_ATTACK_TRIGGER_DIAMETER,
    TANKER_JUMP_ATTACK_TRIGGER_DISTANCE,
    TANKER_JUMP_ATTACK_WARNING_RED,
    TANKER_JUMP_ATTACK_WARNING_YELLOW,
    TANKER_JUMP_ATTACK_WINDUP_SECONDS,
    TankerAnimation,
    TankerEnemy,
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
    texture = "tanker-sheet-texture"

    def __init__(self):
        self.clips = []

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
        self.clips.append(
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


class TankerAnimationTests(unittest.TestCase):
    def setUp(self):
        game_world.clear()
        self.player = FakePlayer()
        self.sheet = FakeSheet()
        self.tanker = TankerEnemy(
            0.0,
            0.0,
            player=self.player,
            animation_sheet=self.sheet,
        )
        self.tanker.draw_rectangle = lambda *args: None

    def tearDown(self):
        game_world.clear()

    def move_player_to_contact(self):
        self.player.x = self.tanker.radius + self.player.radius
        self.player.y = self.tanker.y

    def make_tanker(self, distance, move_speed=0.0):
        self.player.x = distance
        tanker = TankerEnemy(
            0.0,
            0.0,
            player=self.player,
            animation_sheet=self.sheet,
        )
        tanker.draw_rectangle = lambda *args: None
        tanker.move_speed = move_speed
        return tanker

    def test_sheet_layout_matches_the_loaded_image(self):
        self.assertEqual(TANKER_ANIMATION_FRAME_WIDTH, 128)
        self.assertEqual(TANKER_ANIMATION_FRAME_HEIGHT, 136)
        self.assertEqual(TANKER_ANIMATION_FRAMES_PER_ACTION, 16)
        self.assertEqual(TANKER_ANIMATION_SHEET_HEIGHT, 682)
        self.assertAlmostEqual(TANKER_ANIMATION_FRAME_SECONDS, 0.1)

    def test_action_rows_follow_walk_attack_hit_jump_die_order(self):
        self.assertEqual(TankerAnimation.WALK.row, 0)
        self.assertEqual(TankerAnimation.BASIC_ATTACK.row, 1)
        self.assertEqual(TankerAnimation.BULLET_HIT.row, 2)
        self.assertEqual(TankerAnimation.JUMP_ATTACK.row, 3)
        self.assertEqual(TankerAnimation.DIE.row, 4)

    def test_walk_advances_frames_and_loops(self):
        self.player.x = 10_000.0
        self.tanker.move_speed = 0.0
        self.tanker._jump_attack_spawn_grace_remaining = (
            TANKER_JUMP_ATTACK_SPAWN_GRACE_SECONDS
        )
        self.tanker.update(TANKER_ANIMATION_FRAME_SECONDS)

        self.assertIs(self.tanker._animation_action, TankerAnimation.WALK)
        self.assertEqual(self.tanker._animation_frame, 1)

        self.tanker.update(TANKER_ANIMATION_FRAME_SECONDS * 15)
        self.assertEqual(self.tanker._animation_frame, 0)

    def test_draw_flips_face_toward_movement_direction(self):
        self.player.x = -1000.0
        self.tanker.move_speed = 0.0
        self.tanker._jump_attack_spawn_grace_remaining = (
            TANKER_JUMP_ATTACK_SPAWN_GRACE_SECONDS
        )
        self.tanker.update(0.1)
        self.tanker.draw()
        self.assertEqual(self.sheet.clips[-1][5], "h")

        self.player.x = 1000.0
        self.tanker.update(0.1)
        self.tanker.draw()
        self.assertEqual(self.sheet.clips[-1][5], "")

    def test_draw_selects_the_configured_rows(self):
        expected_bottoms = {
            TankerAnimation.WALK: 546,
            TankerAnimation.BASIC_ATTACK: 410,
            TankerAnimation.BULLET_HIT: 274,
            TankerAnimation.JUMP_ATTACK: 138,
            TankerAnimation.DIE: 2,
        }
        for action, bottom in expected_bottoms.items():
            self.sheet.clips.clear()
            self.tanker._animation_action = action
            self.tanker._animation_frame = 0

            self.tanker.draw()

            clip = self.sheet.clips[-1]
            offset_x, offset_y, box_width, box_height = (
                TANKER_ANIMATION_FRAME_BOXES[action][0]
            )
            self.assertEqual(clip[0], offset_x)
            self.assertEqual(clip[1], bottom + offset_y)
            self.assertEqual(clip[2], box_width)
            self.assertEqual(clip[3], box_height)

    def test_every_frame_draws_only_its_own_content_box(self):
        for action in TankerAnimation:
            row_bottom = TANKER_ANIMATION_SHEET_HEIGHT - (
                action.row + 1
            ) * TANKER_ANIMATION_FRAME_HEIGHT
            for frame in range(TANKER_ANIMATION_FRAMES_PER_ACTION):
                self.sheet.clips.clear()
                self.tanker._animation_action = action
                self.tanker._animation_frame = frame

                self.tanker.draw()

                clip = self.sheet.clips[-1]
                offset_x, offset_y, box_width, box_height = (
                    TANKER_ANIMATION_FRAME_BOXES[action][frame]
                )
                self.assertGreater(box_width, 0)
                self.assertGreater(box_height, 0)
                self.assertEqual(
                    clip[0],
                    frame * TANKER_ANIMATION_FRAME_WIDTH + offset_x,
                )
                self.assertEqual(clip[1], row_bottom + offset_y)
                self.assertEqual(clip[2], box_width)
                self.assertEqual(clip[3], box_height)

    def test_frame_content_boxes_do_not_overlap_neighbouring_frames(self):
        for action in TankerAnimation:
            boxes = TANKER_ANIMATION_FRAME_BOXES[action]
            for frame in range(TANKER_ANIMATION_FRAMES_PER_ACTION - 1):
                right = (
                    frame * TANKER_ANIMATION_FRAME_WIDTH
                    + boxes[frame][0]
                    + boxes[frame][2]
                )
                next_left = (
                    (frame + 1) * TANKER_ANIMATION_FRAME_WIDTH
                    + boxes[frame + 1][0]
                )
                self.assertLessEqual(right, next_left)

    def test_basic_attack_uses_attack_interval_and_hits_on_eighth_frame(self):
        self.move_player_to_contact()
        self.assertEqual(self.tanker.attack_interval, 2.0)
        self.assertEqual(TANKER_BASIC_ATTACK_HIT_FRAME, 7)
        frame_seconds = self.tanker.attack_interval / TANKER_ANIMATION_FRAMES_PER_ACTION
        hit_seconds = frame_seconds * TANKER_BASIC_ATTACK_HIT_FRAME

        self.tanker.update(0.01)
        self.assertTrue(self.tanker.is_basic_attack_animating)
        self.assertEqual(self.player.damage_taken, [])

        self.tanker.update(hit_seconds - 0.01 - 0.01)
        self.assertEqual(self.player.damage_taken, [])

        self.tanker.update(0.02)
        self.assertEqual(self.player.damage_taken, [self.tanker.attack_damage])

    def test_1000_diameter_range_approaches_without_jumping(self):
        self.player.x = TANKER_JUMP_ATTACK_TRIGGER_DISTANCE
        self.assertEqual(TANKER_JUMP_ATTACK_TRIGGER_DIAMETER, 1000.0)
        self.assertEqual(TANKER_JUMP_ATTACK_TRIGGER_DISTANCE, 500.0)

        self.tanker.update(0.01)

        self.assertFalse(self.tanker.is_jump_attack_animating)
        self.assertGreater(self.tanker.x, 0.0)

    def test_melee_attack_hits_within_150px_range(self):
        self.player.x = 150.0
        self.tanker.move_speed = 0.0
        self.tanker.update(0.01)
        hit_time = (
            self.tanker.attack_interval
            / TANKER_ANIMATION_FRAMES_PER_ACTION
            * TANKER_BASIC_ATTACK_HIT_FRAME
        )
        self.tanker.update(hit_time - 0.02)
        self.assertEqual(self.player.damage_taken, [])
        self.tanker.update(0.02)

        self.assertEqual(self.player.damage_taken, [self.tanker.attack_damage])

    def test_melee_attack_does_not_hit_beyond_150px_range(self):
        self.player.x = 150.0
        self.tanker.move_speed = 0.0
        self.tanker.update(0.01)
        self.player.x = 151.0

        hit_time = (
            self.tanker.attack_interval
            / TANKER_ANIMATION_FRAMES_PER_ACTION
            * TANKER_BASIC_ATTACK_HIT_FRAME
        )
        self.tanker.update(hit_time)

        self.assertEqual(self.player.damage_taken, [])

    def test_jump_attack_starts_outside_1000_diameter_range(self):
        self.player.x = TANKER_JUMP_ATTACK_TRIGGER_DISTANCE + 1.0

        self.tanker.update(0.01)

        self.assertTrue(self.tanker.is_jump_attack_animating)
        self.assertFalse(self.tanker.is_basic_attack_animating)

    def test_attack_animation_lasts_the_attack_interval(self):
        self.move_player_to_contact()
        self.tanker.update(0.01)
        self.assertTrue(self.tanker.is_basic_attack_animating)

        self.tanker.update(self.tanker.attack_interval - 0.02)
        self.assertTrue(self.tanker.is_basic_attack_animating)

        self.tanker.update(0.02)
        self.assertFalse(self.tanker.is_basic_attack_animating)

    def test_bullet_hit_lasts_three_tenths_of_a_second(self):
        self.assertEqual(TANKER_BULLET_HIT_SECONDS, 0.3)
        self.tanker.take_damage(1)

        self.tanker.update(TANKER_BULLET_HIT_SECONDS - 0.01)
        self.assertTrue(self.tanker.is_bullet_hit_animating)

        self.tanker.update(0.02)
        self.assertFalse(self.tanker.is_bullet_hit_animating)

    def test_die_lasts_half_a_second(self):
        self.assertEqual(TANKER_DIE_SECONDS, 0.5)
        self.tanker.take_damage(self.tanker.hp)

        self.assertTrue(self.tanker.is_die_animating)
        self.tanker.update(TANKER_DIE_SECONDS - 0.01)
        self.assertTrue(self.tanker.is_die_animating)

        self.tanker.update(0.02)
        self.assertFalse(self.tanker.is_die_animating)

    def test_jump_attack_uses_random_point_and_radius_damage(self):
        self.player.x = 200.0
        self.player.y = 0.0
        with patch("enemy_types.random.uniform", side_effect=[0.0, 100.0]):
            self.assertTrue(self.tanker.play_jump_attack())
        self.assertTrue(self.tanker.is_jump_attack_animating)
        self.assertEqual(self.tanker.animation_frame_rect[1], 138)
        self.assertEqual(
            self.tanker._jump_attack_center,
            (self.player.x + TANKER_JUMP_ATTACK_TARGET_RADIUS, 0.0),
        )
        self.assertEqual(TANKER_JUMP_ATTACK_TARGET_DIAMETER, 200.0)
        self.assertEqual(TANKER_JUMP_ATTACK_DIAMETER, 400.0)
        self.assertEqual(TANKER_JUMP_ATTACK_RADIUS, 200.0)
        start_x = self.tanker.x

        hit_frame_time = (
            TANKER_JUMP_ATTACK_WINDUP_SECONDS
            + TANKER_JUMP_ATTACK_DIVE_SECONDS * 6 / 7
        )
        self.tanker.update(hit_frame_time - 0.01)
        self.assertTrue(self.tanker.is_jump_attack_animating)
        self.assertGreater(self.tanker.x, start_x)
        self.assertEqual(self.player.damage_taken, [])

        self.tanker.update(0.02)
        self.assertEqual(self.player.damage_taken, [self.tanker.attack_damage])
        self.tanker.update(TANKER_JUMP_ATTACK_SECONDS)
        self.assertFalse(self.tanker.is_jump_attack_animating)
        self.assertEqual(len(self.player.damage_taken), 1)

    def test_bullets_can_hit_tanker_during_jump_windup(self):
        self.assertTrue(self.tanker.play_jump_attack())
        bullet = Bullet(
            self.tanker.x,
            self.tanker.y,
            0.0,
            image=object(),
            speed=0.0,
            damage=1,
        )
        game_world.add_object(self.tanker, depth=1)
        game_world.add_object(bullet, depth=1)

        bullet.update(0.0)

        self.assertIs(bullet.hit_target, self.tanker)
        self.assertEqual(self.tanker.hp, self.tanker.max_hp - 1)
        self.assertTrue(self.tanker.is_bullet_hit_animating)

    def test_bullets_cannot_hit_tanker_during_jump_movement(self):
        self.assertTrue(self.tanker.play_jump_attack())
        self.tanker.update(TANKER_JUMP_ATTACK_WINDUP_SECONDS + 0.01)
        self.assertFalse(self.tanker.is_hittable)
        bullet = Bullet(
            self.tanker.x,
            self.tanker.y,
            0.0,
            image=object(),
            speed=0.0,
            damage=1,
        )
        game_world.add_object(self.tanker, depth=1)
        game_world.add_object(bullet, depth=1)

        bullet.update(0.0)

        self.assertIsNone(bullet.hit_target)
        self.assertEqual(self.tanker.hp, self.tanker.max_hp)
        self.assertTrue(self.tanker.is_jump_attack_animating)
        self.tanker.update(
            TANKER_JUMP_ATTACK_HIT_TIME
            - TANKER_JUMP_ATTACK_WINDUP_SECONDS
            - 0.01
        )
        self.assertTrue(self.tanker.is_hittable)

    def test_jump_attack_warning_changes_from_yellow_to_red_then_hides(self):
        with patch("enemy_types.random.uniform", side_effect=[0.0, 0.0]):
            self.assertTrue(self.tanker.play_jump_attack())
        self.assertEqual(
            self.tanker.jump_attack_warning[3:],
            TANKER_JUMP_ATTACK_WARNING_YELLOW,
        )

        self.tanker.update(TANKER_JUMP_ATTACK_WINDUP_SECONDS)
        self.assertEqual(
            self.tanker.jump_attack_warning[3:],
            TANKER_JUMP_ATTACK_WARNING_RED,
        )

        self.tanker.update(TANKER_JUMP_ATTACK_HIT_TIME - TANKER_JUMP_ATTACK_WINDUP_SECONDS)
        self.assertIsNone(self.tanker.jump_attack_warning)

    def test_distant_spawn_moves_for_five_seconds_before_jumping(self):
        tanker = self.make_tanker(distance=2000.0, move_speed=100.0)
        start_x = tanker.x

        tanker.update(TANKER_JUMP_ATTACK_SPAWN_GRACE_SECONDS - 0.1)

        self.assertGreater(tanker.x, start_x)
        self.assertGreater(tanker._jump_attack_spawn_grace_remaining, 0.0)
        self.assertFalse(tanker.is_jump_attack_animating)

        tanker.update(0.1)
        self.assertEqual(tanker._jump_attack_spawn_grace_remaining, 0.0)
        self.assertTrue(tanker.is_jump_attack_animating)

    def test_distant_spawn_uses_basic_attack_if_it_reaches_range_in_five_seconds(self):
        tanker = self.make_tanker(distance=600.0, move_speed=200.0)

        tanker.update(0.5)

        self.assertEqual(tanker._jump_attack_spawn_grace_remaining, 0.0)
        self.assertFalse(tanker.is_basic_attack_animating)
        self.assertFalse(tanker.is_jump_attack_animating)

    def test_jump_attack_misses_if_player_leaves_landing_area(self):
        self.move_player_to_contact()
        with patch("enemy_types.random.uniform", side_effect=[0.0, 0.0]):
            self.assertTrue(self.tanker.play_jump_attack())
        self.player.x = (
            self.tanker._jump_attack_center[0]
            + TANKER_JUMP_ATTACK_RADIUS
            + 1.0
        )

        self.tanker.update(TANKER_JUMP_ATTACK_HIT_TIME)
        self.assertEqual(self.player.damage_taken, [])

    def test_without_sheet_uses_legacy_static_behavior(self):
        tanker = TankerEnemy(0.0, 0.0, player=self.player)
        self.assertFalse(tanker._animation_enabled)
        self.assertFalse(tanker.is_die_animating)

        tanker.take_damage(tanker.hp)
        self.assertFalse(tanker.is_die_animating)
        self.assertFalse(tanker.is_alive)


class TankerEnemyTypeTests(unittest.TestCase):
    def test_default_type_is_tanker(self):
        tanker = TankerEnemy(0.0, 0.0)
        self.assertEqual(tanker.stats.name, EnemyType.TANKER.value)


if __name__ == "__main__":
    unittest.main()
