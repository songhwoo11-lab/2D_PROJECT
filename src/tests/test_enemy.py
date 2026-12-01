import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import game_world
from bullet import Bullet
from enemy import (
    ASSASSIN_HITBOX_RADIUS,
    DAMAGE_SOURCE_EXPLOSION,
    ENEMY_DEFAULT_RADIUS,
    ENEMY_STAT_TINT_COLORS,
    ENEMY_STATS,
    ENEMY_WHITE_TINT,
    SMALL_ENEMY_HITBOX_RADIUS,
    Enemy,
    EnemyType,
    enemy_stat_tint_color,
)
from enemy_types import (
    ARCHER_ANIMATION_FRAME_HEIGHT,
    ARCHER_ANIMATION_FRAME_SECONDS,
    ARCHER_ANIMATION_FRAME_WIDTH,
    ARCHER_ANIMATION_FRAMES_PER_ACTION,
    ARCHER_ANIMATION_SHEET_HEIGHT,
    ARCHER_ATTACK_CHARGE_FRAMES,
    ARCHER_ATTACK_FIRE_FIRST_FRAME,
    ARCHER_ATTACK_FIRE_FRAMES,
    ARCHER_ATTACK_FIRE_SECONDS,
    ARCHER_ATTACK_WARNING_FRAME,
    ARCHER_BULLET_HIT_SECONDS,
    ARCHER_DIE_SECONDS,
    ASSASSIN_STRAIGHT_ATTACK_SECONDS,
    BASIC_ANIMATION_FRAME_HEIGHT,
    BASIC_ANIMATION_FRAME_WIDTH,
    BASIC_ANIMATION_SHEET_HEIGHT,
    BASIC_BASIC_ATTACK_HIT_FRAME,
    BASIC_BULLET_HIT_SECONDS,
    BASIC_DIE_SECONDS,
    BASIC_ENEMY_REVIVE_CHANCE,
    BASIC_ENEMY_REVIVE_DELAY_SECONDS,
    BASIC_ENEMY_REVIVE_TYPES,
    EXPLOSIVE_ANIMATION_FRAME_HEIGHT,
    EXPLOSIVE_ANIMATION_FRAME_WIDTH,
    EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION,
    EXPLOSIVE_ANIMATION_SHEET_HEIGHT,
    EXPLOSIVE_ATTACK_ANIMATION_SECONDS,
    EXPLOSIVE_ATTACK_FRAMES,
    EXPLOSIVE_ATTACK_HIT_FRAME,
    EXPLOSIVE_ATTACK_SECONDS,
    EXPLOSIVE_BULLET_HIT_SECONDS,
    EXPLOSIVE_DIE_ANIMATION_SECONDS,
    EXPLOSIVE_DIE_EXPLOSION_FRAME,
    EXPLOSIVE_DIE_FRAMES,
    EXPLOSIVE_DIE_SECONDS,
    EXPLOSIVE_PLAYER_KILL_ENEMY_DAMAGE_MULTIPLIER,
    LEGACY_EXPLOSION_ANIMATION_SECONDS,
    ArcherAnimation,
    ArcherEnemy,
    AssassinEnemy,
    BasicAnimation,
    BasicEnemy,
    ExplosiveAnimation,
    ExplosiveEnemy,
    TankerEnemy,
)
from game_config import BULLET_SIZE


class FakeSheet:
    h = 682


class FakeAnimationSheet:
    h = BASIC_ANIMATION_SHEET_HEIGHT
    texture = "basic-animation-texture"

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
            (left, bottom, width, height, angle, flip, x, y, draw_width, draw_height)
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


class ReviveRandomStub:
    def __init__(self, rolls):
        self.rolls = list(rolls)

    def random(self):
        if self.rolls:
            return self.rolls.pop(0)
        return 1.0


class FakeGraveImage:
    def __init__(self):
        self.draws = []

    def draw(self, x, y, width=None, height=None):
        self.draws.append((x, y, width, height))


class FakeAssassinImage:
    texture = "assassin-texture"

    def draw(self, x, y, w=None, h=None):
        pass


class EnemyBaseStatTests(unittest.TestCase):
    def test_enemy_max_hp_matches_the_requested_values(self):
        expected_max_hp = {
            EnemyType.BASIC: 30,
            EnemyType.EXPLOSIVE: 50,
            EnemyType.TANKER: 60,
            EnemyType.ASSASSIN: 20,
            EnemyType.ARCHER: 40,
        }
        for enemy_type, max_hp in expected_max_hp.items():
            with self.subTest(enemy_type=enemy_type):
                self.assertEqual(ENEMY_STATS[enemy_type].max_hp, max_hp)


class EnemyStatScalingTests(unittest.TestCase):
    def _enemy(self):
        return Enemy(0.0, 0.0, ENEMY_STATS[EnemyType.BASIC])

    def test_multiplier_scales_health_and_attack(self):
        enemy = self._enemy()
        base_hp = enemy.max_hp
        base_attack = enemy.attack_damage

        enemy.apply_stat_multiplier(2.0)

        self.assertEqual(enemy.max_hp, base_hp * 2.0)
        self.assertEqual(enemy.hp, enemy.max_hp)
        self.assertEqual(enemy.attack_damage, base_attack * 2.0)

    def test_scaling_refills_health_to_the_new_maximum(self):
        enemy = self._enemy()
        enemy.take_damage(5)

        enemy.apply_stat_multiplier(4.0)

        self.assertEqual(enemy.hp, enemy.max_hp)

    def test_negative_multiplier_is_rejected(self):
        enemy = self._enemy()

        with self.assertRaises(ValueError):
            enemy.apply_stat_multiplier(-1)


class EnemyStatTintTests(unittest.TestCase):
    def test_tint_gets_redder_at_two_four_and_six_times(self):
        self.assertEqual(enemy_stat_tint_color(1), ENEMY_WHITE_TINT)
        self.assertEqual(enemy_stat_tint_color(1.9), ENEMY_WHITE_TINT)
        self.assertEqual(enemy_stat_tint_color(2), ENEMY_STAT_TINT_COLORS[2])
        self.assertEqual(enemy_stat_tint_color(3), ENEMY_STAT_TINT_COLORS[2])
        self.assertEqual(enemy_stat_tint_color(4), ENEMY_STAT_TINT_COLORS[4])
        self.assertEqual(enemy_stat_tint_color(5), ENEMY_STAT_TINT_COLORS[4])
        self.assertEqual(enemy_stat_tint_color(6), ENEMY_STAT_TINT_COLORS[6])

    def test_red_tint_only_reduces_green_and_blue_channels(self):
        for tint in ENEMY_STAT_TINT_COLORS.values():
            with self.subTest(tint=tint):
                self.assertEqual(tint[0], ENEMY_WHITE_TINT[0])
                self.assertLess(tint[1], ENEMY_WHITE_TINT[1])
                self.assertLess(tint[2], ENEMY_WHITE_TINT[2])

    def test_applying_a_multiplier_updates_the_tint(self):
        enemy = Enemy(0.0, 0.0, ENEMY_STATS[EnemyType.BASIC])

        enemy.apply_stat_multiplier(4.0)

        self.assertEqual(enemy.stat_multiplier, 4.0)
        self.assertEqual(enemy.stat_tint_color(), ENEMY_STAT_TINT_COLORS[4])

    def test_draw_applies_and_restores_the_tint(self):
        class TintImage:
            texture = "enemy-texture"

            def __init__(self):
                self.draws = []

            def draw(self, x, y, width=None, height=None):
                self.draws.append((width, height))

        image = TintImage()
        enemy = BasicEnemy(0.0, 0.0, image=image)
        enemy.draw_rectangle = lambda *args: None
        enemy.apply_stat_multiplier(6.0)

        with patch(
            "enemy.pico2d.SDL_SetTextureColorMod", return_value=0
        ) as color_mod:
            enemy.draw()

        self.assertEqual(image.draws, [(ENEMY_DEFAULT_RADIUS * 2,) * 2])
        self.assertEqual(
            color_mod.call_args_list,
            [
                call("enemy-texture", *ENEMY_STAT_TINT_COLORS[6]),
                call("enemy-texture", *ENEMY_WHITE_TINT),
            ],
        )

    def test_normal_enemy_draw_does_not_change_the_texture_color(self):
        class TexturelessImage:
            def draw(self, x, y, width=None, height=None):
                pass

        enemy = BasicEnemy(0.0, 0.0, image=TexturelessImage())
        enemy.draw_rectangle = lambda *args: None

        with patch(
            "enemy.pico2d.SDL_SetTextureColorMod", return_value=0
        ) as color_mod:
            enemy.draw()

        color_mod.assert_not_called()


class EnemyHitboxSizeTests(unittest.TestCase):
    def test_basic_and_explosive_hit_boxes_are_eighty_pixels_wide(self):
        self.assertEqual(SMALL_ENEMY_HITBOX_RADIUS, 40.0)
        for enemy_type in (EnemyType.BASIC, EnemyType.EXPLOSIVE):
            with self.subTest(enemy_type=enemy_type):
                stats = ENEMY_STATS[enemy_type]
                self.assertEqual(stats.hitbox_radius * 2, 80.0)
                self.assertEqual(stats.radius, ENEMY_DEFAULT_RADIUS)

    def test_other_enemy_hit_boxes_are_unchanged(self):
        self.assertEqual(ENEMY_STATS[EnemyType.TANKER].radius, ENEMY_DEFAULT_RADIUS * 2)
        assassin_stats = ENEMY_STATS[EnemyType.ASSASSIN]
        self.assertEqual(assassin_stats.radius, ENEMY_DEFAULT_RADIUS)
        self.assertEqual(assassin_stats.hitbox_radius, ASSASSIN_HITBOX_RADIUS)
        archer_stats = ENEMY_STATS[EnemyType.ARCHER]
        self.assertEqual(archer_stats.radius, ENEMY_DEFAULT_RADIUS)
        self.assertIsNone(archer_stats.hitbox_radius)

    def test_enemy_instances_keep_visual_size_but_use_small_hit_box(self):
        for enemy_class in (BasicEnemy, ExplosiveEnemy):
            with self.subTest(enemy_class=enemy_class.__name__):
                enemy = enemy_class(0, 0)
                self.assertEqual(enemy.radius, ENEMY_DEFAULT_RADIUS)
                self.assertEqual(enemy.hitbox_radius, 40.0)

    def test_enemy_draw_size_is_not_shrunk(self):
        class RecordingImage:
            def __init__(self):
                self.draws = []

            def draw(self, x, y, width=None, height=None):
                self.draws.append((width, height))

        image = RecordingImage()
        enemy = BasicEnemy(0, 0, image=image)
        enemy.draw_rectangle = lambda *args: None

        enemy.draw()

        self.assertEqual(image.draws, [(ENEMY_DEFAULT_RADIUS * 2,) * 2])

    def test_bullet_collision_uses_the_hit_box_not_the_visual_size(self):
        enemy = BasicEnemy(0, 0)
        bullet = Bullet(
            enemy.hitbox_radius + BULLET_SIZE / 2 + 1.0,
            0.0,
            0.0,
            image=object(),
        )

        self.assertFalse(bullet.collides_with(enemy))

        bullet.x -= 2.0

        self.assertTrue(bullet.collides_with(enemy))

    def test_dead_enemy_is_not_hittable(self):
        enemy = Enemy(0.0, 0.0, ENEMY_STATS[EnemyType.BASIC])
        bullet = Bullet(0.0, 0.0, 0.0, image=object())

        enemy.take_damage(enemy.hp)

        self.assertFalse(enemy.is_hittable)
        self.assertFalse(bullet.collides_with(enemy))

    def test_reviving_enemy_is_not_hittable(self):
        class AlwaysRevive:
            def random(self):
                return 0.0

        enemy = BasicEnemy(0, 0, revive_random_source=AlwaysRevive())
        bullet = Bullet(0.0, 0.0, 0.0, image=object())

        enemy.take_damage(enemy.hp)

        self.assertTrue(enemy.is_reviving)
        self.assertFalse(enemy.is_hittable)
        self.assertFalse(bullet.collides_with(enemy))

    def test_reviving_enemy_ignores_further_damage(self):
        class AlwaysRevive:
            def random(self):
                return 0.0

        enemy = BasicEnemy(0, 0, revive_random_source=AlwaysRevive())
        enemy.take_damage(enemy.hp)
        enemy.last_damage_source = DAMAGE_SOURCE_EXPLOSION

        self.assertFalse(enemy.take_damage(10))
        self.assertEqual(enemy.hp, 0.0)
        self.assertEqual(enemy.last_damage_source, DAMAGE_SOURCE_EXPLOSION)


class EnemyHpTrailTests(unittest.TestCase):
    def _enemy(self):
        return Enemy(0.0, 0.0, ENEMY_STATS[EnemyType.BASIC])

    def test_damage_keeps_the_trailing_hp_during_the_delay(self):
        enemy = self._enemy()

        enemy.take_damage(enemy.max_hp / 2)
        enemy.update_hp_trail(0.1)

        self.assertEqual(enemy.hp, 15)
        self.assertEqual(enemy.hp_trail.value, 30)

    def test_trailing_hp_drains_after_the_delay(self):
        enemy = self._enemy()
        enemy.take_damage(enemy.max_hp / 2)
        enemy.update_hp_trail(enemy.hp_trail.delay)

        enemy.update_hp_trail(0.05)

        self.assertLess(enemy.hp_trail.value, 30)
        self.assertGreater(enemy.hp_trail.value, 15)

    def test_stat_multiplier_resets_the_trailing_hp(self):
        enemy = self._enemy()
        enemy.take_damage(10)

        enemy.apply_stat_multiplier(2.0)

        self.assertEqual(enemy.hp_trail.value, enemy.max_hp)
        self.assertEqual(enemy.hp_trail.max_hp, enemy.max_hp)

    def test_health_bar_draws_the_trailing_hp_behind_the_current_hp(self):
        enemy = self._enemy()
        rectangles = []
        enemy.draw_rectangle = lambda *args: rectangles.append(args)
        enemy.take_damage(enemy.max_hp / 2)
        enemy.update_hp_trail(0.0)

        enemy.draw_health_bar(0.0, 0.0)

        trailing, current = rectangles
        bar_left = -enemy.radius
        bar_width = enemy.radius * 2
        self.assertAlmostEqual(trailing[2], bar_left + bar_width)
        self.assertAlmostEqual(current[2], bar_left + bar_width * 0.5)


class EnemyDamageSourceTests(unittest.TestCase):
    def _enemy(self):
        return Enemy(0.0, 0.0, ENEMY_STATS[EnemyType.BASIC])

    def test_default_damage_source_is_none(self):
        self.assertIsNone(self._enemy().last_damage_source)

    def test_damage_source_is_recorded(self):
        enemy = self._enemy()

        enemy.take_damage(5, source=DAMAGE_SOURCE_EXPLOSION)

        self.assertEqual(enemy.last_damage_source, DAMAGE_SOURCE_EXPLOSION)

    def test_zero_damage_keeps_the_previous_source(self):
        enemy = self._enemy()
        enemy.take_damage(5, source=DAMAGE_SOURCE_EXPLOSION)

        enemy.take_damage(0)

        self.assertEqual(enemy.last_damage_source, DAMAGE_SOURCE_EXPLOSION)

    def test_damage_after_death_keeps_the_lethal_source(self):
        enemy = self._enemy()
        enemy.take_damage(enemy.hp, source=DAMAGE_SOURCE_EXPLOSION)

        enemy.take_damage(5)

        self.assertEqual(enemy.last_damage_source, DAMAGE_SOURCE_EXPLOSION)


class BasicEnemyRevivalTests(unittest.TestCase):
    def _enemy(self, rolls, grave_image=None, on_revive=None):
        return BasicEnemy(
            0.0,
            0.0,
            revive_random_source=ReviveRandomStub(rolls),
            grave_image=grave_image,
            on_revive=on_revive,
        )

    def test_revival_chance_is_embedded_when_spawned(self):
        reviver = self._enemy([0.05, 0.0])
        survivor = self._enemy([0.15])

        self.assertEqual(BASIC_ENEMY_REVIVE_CHANCE, 0.15)
        self.assertTrue(reviver.will_revive)
        self.assertFalse(survivor.will_revive)
        self.assertIsNone(survivor.revive_type)

    def test_revival_type_is_chosen_at_spawn_from_the_allowed_types(self):
        for roll, expected in zip(
            (0.0, 0.3, 0.6, 0.9), BASIC_ENEMY_REVIVE_TYPES
        ):
            with self.subTest(expected=expected):
                enemy = self._enemy([0.05, roll])
                self.assertEqual(enemy.revive_type, expected)

    def test_player_kill_starts_the_grave_state(self):
        grave_image = FakeGraveImage()
        enemy = self._enemy([0.05, 0.0], grave_image=grave_image)

        defeated = enemy.take_damage(enemy.hp)

        self.assertTrue(defeated)
        self.assertFalse(enemy.is_alive)
        self.assertTrue(enemy.is_reviving)
        self.assertEqual(
            enemy.revival_remaining, BASIC_ENEMY_REVIVE_DELAY_SECONDS
        )
        self.assertIs(enemy.image, grave_image)

    def test_hitting_a_grave_does_not_restart_the_revival_delay(self):
        enemy = self._enemy([0.05, 0.0], grave_image=FakeGraveImage())
        enemy.take_damage(enemy.hp)
        enemy.update(0.4)

        enemy.take_damage(5)
        enemy.update(0.6)

        self.assertFalse(enemy.is_reviving)
        self.assertEqual(enemy.revival_remaining, 0.0)

    def test_explosion_kill_does_not_start_the_grave_state(self):
        enemy = self._enemy([0.05, 0.0], grave_image=FakeGraveImage())

        enemy.take_damage(enemy.hp, source=DAMAGE_SOURCE_EXPLOSION)

        self.assertFalse(enemy.is_reviving)

    def test_revival_callback_runs_after_one_second(self):
        calls = []
        enemy = self._enemy(
            [0.05, 0.0],
            grave_image=FakeGraveImage(),
            on_revive=lambda fallen, enemy_type: calls.append(
                (fallen, enemy_type)
            ),
        )
        enemy.take_damage(enemy.hp)

        enemy.update(0.5)
        self.assertEqual(calls, [])
        self.assertEqual(enemy.revival_remaining, 0.5)

        enemy.update(0.5)

        self.assertEqual(calls, [(enemy, EnemyType.ARCHER)])
        self.assertFalse(enemy.is_reviving)

    def test_grave_state_draws_only_the_grave_image(self):
        grave_image = FakeGraveImage()
        enemy = self._enemy([0.05, 0.0], grave_image=grave_image)
        rectangles = []
        enemy.draw_rectangle = lambda *args: rectangles.append(args)
        enemy.take_damage(enemy.hp)

        enemy.draw()

        self.assertEqual(grave_image.draws, [(0.0, 0.0, 96.0, 96.0)])
        self.assertEqual(rectangles, [])


class AssassinStealthTests(unittest.TestCase):
    def setUp(self):
        self.player = FakePlayer()
        self.assassin = AssassinEnemy(
            0, 0, player=self.player, animation_sheet=FakeSheet()
        )

    def test_reveal_range_is_extended_by_fifty(self):
        self.assertEqual(AssassinEnemy.FADE_DISTANCE, 350.0)

    def test_assassin_is_visible_at_the_previous_reveal_edge(self):
        self.assassin.x = self.player.x - 300.0

        self.assertGreater(self.assassin.opacity_alpha, 0)

    def test_assassin_is_hidden_at_the_new_reveal_edge(self):
        self.assassin.x = self.player.x - AssassinEnemy.FADE_DISTANCE

        self.assertEqual(self.assassin.opacity_alpha, 0)

    def test_assassin_is_fully_visible_up_close(self):
        self.assassin.x = self.player.x

        self.assertEqual(self.assassin.opacity_alpha, 255)

    def test_assassin_draw_applies_and_restores_the_stat_tint(self):
        self.assassin.x = self.player.x
        self.assassin.image = FakeAssassinImage()
        self.assassin.draw_rectangle = lambda *args: None
        self.assassin.apply_stat_multiplier(4.0)

        with patch("enemy_types.pico2d.SDL_SetTextureBlendMode", return_value=0), patch(
            "enemy_types.pico2d.SDL_SetTextureAlphaMod", return_value=0
        ), patch(
            "enemy_types.pico2d.SDL_SetTextureColorMod", return_value=0
        ) as color_mod:
            self.assassin.draw()

        self.assertEqual(
            color_mod.call_args_list,
            [
                call("assassin-texture", *ENEMY_STAT_TINT_COLORS[4]),
                call("assassin-texture", *ENEMY_WHITE_TINT),
            ],
        )

    def test_assassin_falls_back_when_animation_clip_is_not_callable(self):
        image = MagicMock()
        image.texture = "assassin-texture"
        self.assassin.x = self.player.x
        self.assassin.image = image
        self.assassin.animation_sheet = SimpleNamespace(
            clip_composite_draw="not callable"
        )
        self.assassin.draw_rectangle = lambda *args: None

        with patch("enemy_types.pico2d.SDL_SetTextureBlendMode", return_value=0), patch(
            "enemy_types.pico2d.SDL_SetTextureAlphaMod", return_value=0
        ):
            self.assassin.draw()

        image.draw.assert_called_once()

    def test_opacity_is_maximal_when_health_bar_is_visible(self):
        self.assassin.x = self.player.x - AssassinEnemy.HEALTH_BAR_DISTANCE

        self.assertEqual(self.assassin.health_bar_alpha, 255)
        self.assertEqual(self.assassin.opacity_alpha, 255)

    def test_opacity_fades_when_health_bar_is_hidden(self):
        self.assassin.x = self.player.x - AssassinEnemy.HEALTH_BAR_DISTANCE - 1.0

        self.assertEqual(self.assassin.health_bar_alpha, 0)
        self.assertLess(self.assassin.opacity_alpha, 255)


class AssassinAttackTests(unittest.TestCase):
    def setUp(self):
        self.player = FakePlayer()
        self.assassin = AssassinEnemy(
            0, 0, player=self.player, animation_sheet=FakeSheet()
        )

    def test_strike_width_is_five_pixels_and_length_is_unchanged(self):
        self.assertEqual(self.assassin.STRIKE_WIDTH, 5.0)
        self.assertEqual(self.assassin.ATTACK_LENGTH, 400.0)

    def test_straight_attack_locks_the_direction_for_zero_point_three_seconds(self):
        self.assertAlmostEqual(AssassinEnemy.TRACK_DURATION_SECONDS, 0.5)
        self.assertAlmostEqual(
            AssassinEnemy.PREPARE_DURATION_SECONDS
            - AssassinEnemy.TRACK_DURATION_SECONDS,
            0.3,
        )

    def test_attack_starts_only_inside_the_faint_detection_radius(self):
        self.player.x = self.assassin.FADE_DISTANCE + 50.0
        self.assassin.update(0.1)
        self.assertFalse(self.assassin.is_preparing_attack)

        self.player.x = self.assassin.FADE_DISTANCE - 50.0
        self.assassin.update(0.1)
        self.assertTrue(self.assassin.is_preparing_attack)

    def test_attack_timer_starts_at_the_faint_detection_boundary(self):
        visible_player = FakePlayer()
        visible_player.x = AssassinEnemy.FADE_DISTANCE - 1.0
        visible_assassin = AssassinEnemy(0.0, 0.0, player=visible_player)
        visible_assassin.update(0.1)
        self.assertTrue(visible_assassin.is_preparing_attack)

        hidden_player = FakePlayer()
        hidden_player.x = AssassinEnemy.FADE_DISTANCE + 1.0
        hidden_assassin = AssassinEnemy(0.0, 0.0, player=hidden_player)
        hidden_assassin.update(0.1)
        self.assertFalse(hidden_assassin.is_preparing_attack)

    def test_hit_flash_does_not_start_a_straight_attack(self):
        self.player.x = self.assassin.FADE_DISTANCE + 100.0
        self.assassin.take_damage(1)

        self.assassin.update(0.05)

        self.assertTrue(self.assassin.health_bar_alpha > 0)
        self.assertFalse(self.assassin.is_preparing_attack)

    def test_hit_flash_inside_the_reveal_radius_can_still_start_an_attack(self):
        self.player.x = self.assassin.FADE_DISTANCE - 50.0
        self.assassin.take_damage(1)

        self.assassin.update(0.55)

        self.assertTrue(self.assassin.is_preparing_attack)

    def test_assassin_does_not_move_during_preparation(self):
        self.player.x = 150.0
        self.assassin.update(0.1)
        position = (self.assassin.x, self.assassin.y)

        remaining_after_start = (
            self.assassin.PREPARE_DURATION_SECONDS - 0.1
        )
        self.assassin.update(remaining_after_start - 0.01)

        self.assertEqual((self.assassin.x, self.assassin.y), position)
        self.assertTrue(self.assassin.is_preparing_attack)

        self.assassin.update(0.02)
        self.assertFalse(self.assassin.is_preparing_attack)
        self.assertAlmostEqual(self.assassin.x, 400.0)
        self.assertAlmostEqual(self.assassin.y, 0.0)

    def test_assassin_stays_visible_during_preparation_outside_reveal_range(self):
        self.player.x = 150.0
        self.assassin.update(0.1)
        self.player.x = 1000.0

        self.assertTrue(self.assassin.is_preparing_attack)
        self.assertEqual(self.assassin.opacity_alpha, 255)
        self.assertEqual(self.assassin.health_bar_alpha, 255)

    def test_assassin_stays_visible_during_the_strike_outside_reveal_range(self):
        self.player.x = 150.0
        self.assassin.update(0.1)
        self.assassin.update(1.0)

        self.assertTrue(self.assassin.is_strike_visible)
        self.assertEqual(self.assassin.opacity_alpha, 255)
        self.assertEqual(self.assassin.health_bar_alpha, 255)

    def test_direction_tracks_player_until_the_attack_is_locked(self):
        self.player.x = 150.0
        self.assassin.update(0.1)
        self.assertEqual(self.assassin.attack_direction, (1.0, 0.0))

        self.player.x = 0.0
        self.player.y = 150.0
        self.assassin.update(0.25)
        self.assertEqual(self.assassin.attack_direction, (0.0, 1.0))

        self.player.x = -150.0
        self.player.y = 0.0
        self.assassin.update(0.25)
        self.assertEqual(self.assassin.attack_direction, (-1.0, 0.0))

        # 추적 시간을 넘긴 뒤에는 플레이어가 움직여도 방향이 바뀌지 않는다.
        self.assassin.update(0.2)
        self.player.x = 0.0
        self.player.y = -150.0
        self.assassin.update(0.2)
        self.assertEqual(self.assassin.attack_direction, (-1.0, 0.0))

    def test_strike_hits_player_on_the_line_after_one_second(self):
        self.player.x = 150.0
        self.assassin.update(0.1)
        self.assassin.update(1.0)

        self.assertEqual(self.player.damage_taken, [self.assassin.attack_damage])
        self.assertIsNone(self.assassin.last_damage_source)
        self.assertFalse(self.assassin.is_preparing_attack)
        self.assertTrue(self.assassin.is_strike_visible)
        self.assertAlmostEqual(self.assassin.x, 400.0)
        self.assertAlmostEqual(self.assassin.y, 0.0)

    def test_strike_does_not_hit_player_beyond_four_hundred(self):
        self.player.x = 150.0
        self.assassin.update(0.1)
        self.assassin.update(0.6)
        self.player.x = 600.0
        self.assassin.update(0.4)

        self.assertEqual(self.player.damage_taken, [])
        self.assertAlmostEqual(self.assassin.x, 400.0)
        self.assertAlmostEqual(self.assassin.y, 0.0)

    def test_strike_does_not_hit_just_outside_the_five_pixel_width(self):
        self.player.x = 150.0
        self.assassin.update(0.1)
        self.assassin.update(0.6)
        self.player.y = self.player.radius + 3.0
        self.assassin.update(0.3)

        self.assertEqual(self.player.damage_taken, [])

    def test_dash_uses_the_locked_direction_even_after_the_player_moves(self):
        self.player.x = 0.0
        self.player.y = 150.0
        self.assassin.update(0.1)
        self.assassin.update(0.5)
        self.assassin.update(0.2)
        self.player.x = -300.0
        self.player.y = 0.0
        self.assassin.update(0.2)

        self.assertEqual(self.player.damage_taken, [])
        self.assertAlmostEqual(self.assassin.x, 0.0)
        self.assertAlmostEqual(self.assassin.y, 400.0)

    def test_melee_attack_is_restored_at_contact(self):
        self.player.x = self.assassin.radius + self.player.radius

        self.assassin.update(0.05)
        self.assassin.update(1.0)

        self.assertEqual(self.player.damage_taken, [self.assassin.attack_damage])
        self.assertFalse(self.assassin.is_preparing_attack)
        self.assertAlmostEqual(
            self.assassin._attack_cooldown_remaining,
            self.assassin.attack_interval,
        )

    def test_melee_does_not_trigger_just_outside_100px_range(self):
        self.player.x = 101.0

        self.assassin.update(0.05)

        self.assertEqual(self.player.damage_taken, [])
        self.assertTrue(self.assassin.is_preparing_attack)

    def test_attack_cooldown_delays_the_next_preparation(self):
        self.player.x = 150.0
        with patch("enemy_types.random.uniform", return_value=0.5):
            self.assassin.update(0.1)
            self.assassin.update(1.0)
            self.assertEqual(len(self.player.damage_taken), 1)

            self.assassin.move_speed = 0.0
            self.assassin.update(ASSASSIN_STRAIGHT_ATTACK_SECONDS)
            self.assassin.update(0.1)
            self.assertFalse(self.assassin.is_preparing_attack)

            self.assassin.update(0.5)
            self.assassin.update(0.1)
            self.assertTrue(self.assassin.is_preparing_attack)

    def test_straight_attack_uses_a_random_cooldown(self):
        self.player.x = 150.0
        with patch(
            "enemy_types.random.uniform", return_value=1.2
        ) as random_uniform:
            self.assassin.update(0.1)
            self.assassin.update(1.0)

        random_uniform.assert_called_once_with(
            AssassinEnemy.STRAIGHT_ATTACK_INTERVAL_MIN_SECONDS,
            AssassinEnemy.STRAIGHT_ATTACK_INTERVAL_MAX_SECONDS,
        )
        self.assertAlmostEqual(self.assassin._attack_cooldown_remaining, 1.2)

    def test_strike_line_is_drawn_five_pixels_wide_with_the_same_range(self):
        self.assassin.draw_rectangle = lambda *args: None
        self.assassin.image = FakeAssassinImage()
        self.assassin._screen_position = (100.0, 200.0)
        self.player.x = 150.0
        self.assassin.update(0.1)

        with patch("enemy_types.pico2d.SDL_SetTextureBlendMode", return_value=0), patch(
            "enemy_types.pico2d.SDL_SetTextureAlphaMod", return_value=0
        ), patch("enemy_types.pico2d.draw_line") as draw_line:
            self.assassin.draw()
        self.assertEqual(
            draw_line.call_args_list,
            [call(100.0, 198.0 + offset, 500.0, 198.0 + offset, 255, 200, 60, 255) for offset in range(5)],
        )

        self.assassin.update(1.0)
        self.assassin.set_screen_position(500.0, 200.0)
        with patch("enemy_types.pico2d.SDL_SetTextureBlendMode", return_value=0), patch(
            "enemy_types.pico2d.SDL_SetTextureAlphaMod", return_value=0
        ), patch("enemy_types.pico2d.draw_line") as draw_line:
            self.assassin.draw()
        self.assertEqual(
            draw_line.call_args_list,
            [call(100.0, 198.0 + offset, 500.0, 198.0 + offset, 255, 245, 150, 255) for offset in range(5)],
        )


class EnemyCollisionTests(unittest.TestCase):
    def tearDown(self):
        game_world.clear()

    def move_past(self, mover, blocker):
        game_world.add_object(mover)
        game_world.add_object(blocker)
        moved = mover.move_towards(200.0, 0.0, 100.0)
        return moved, (mover.x, mover.y)

    def assert_passed_through(self, mover, blocker):
        moved, position = self.move_past(mover, blocker)

        self.assertTrue(moved)
        self.assertAlmostEqual(position[0], 100.0)
        self.assertAlmostEqual(position[1], 0.0)

    def assert_avoided(self, mover, blocker):
        moved, position = self.move_past(mover, blocker)

        self.assertTrue(moved)
        self.assertLess(position[0], 0.0)

    def test_same_type_filter_uses_enemy_archetype(self):
        basic = BasicEnemy(0, 0, player=FakePlayer())
        explosive = ExplosiveEnemy(0, 0, player=FakePlayer())

        self.assertTrue(basic.shares_collision_type(BasicEnemy(0, 0)))
        self.assertTrue(explosive.shares_collision_type(ExplosiveEnemy(0, 0)))
        self.assertFalse(basic.shares_collision_type(explosive))
        self.assertFalse(explosive.shares_collision_type(basic))

    def test_explosive_enemies_avoid_each_other(self):
        self.assert_avoided(
            ExplosiveEnemy(0, 0, player=FakePlayer()),
            ExplosiveEnemy(50, 0, player=FakePlayer()),
        )

    def test_explosive_enemies_ignore_other_enemy_types_when_moving(self):
        self.assert_passed_through(
            ExplosiveEnemy(0, 0, player=FakePlayer()),
            BasicEnemy(50, 0, player=FakePlayer()),
        )

    def test_other_enemies_ignore_explosive_enemies_when_moving(self):
        self.assert_passed_through(
            BasicEnemy(0, 0, player=FakePlayer()),
            ExplosiveEnemy(50, 0, player=FakePlayer()),
        )

    def test_assassin_ignores_other_enemies_when_moving(self):
        self.assert_passed_through(
            AssassinEnemy(0, 0, player=FakePlayer()),
            BasicEnemy(50, 0, player=FakePlayer()),
        )

    def test_other_enemies_ignore_assassins_when_moving(self):
        self.assert_passed_through(
            BasicEnemy(0, 0, player=FakePlayer()),
            AssassinEnemy(50, 0, player=FakePlayer()),
        )

    def test_assassins_ignore_each_other_when_moving(self):
        self.assert_passed_through(
            AssassinEnemy(0, 0, player=FakePlayer()),
            AssassinEnemy(50, 0, player=FakePlayer()),
        )

    def test_non_assassins_still_avoid_each_other(self):
        mover = BasicEnemy(0, 0, player=FakePlayer())
        game_world.add_object(mover)
        game_world.add_object(BasicEnemy(50, 0, player=FakePlayer()))

        mover.move_towards(200.0, 0.0, 100.0)

        self.assertLess(mover.x, 0.0)

    def test_assassins_are_excluded_from_the_spatial_index(self):
        assassin = AssassinEnemy(0, 0, player=FakePlayer())
        observer = BasicEnemy(0, 0, player=FakePlayer())
        other = BasicEnemy(10, 0, player=FakePlayer())
        for enemy in (assassin, observer, other):
            game_world.add_object(enemy)

        game_world._build_spatial_index()
        candidates = game_world.nearby_spatial_objects(observer, 200.0)

        self.assertNotIn(assassin, candidates)
        self.assertIn(other, candidates)

    def test_assassin_is_still_hit_by_bullet_collision_checks(self):
        assassin = AssassinEnemy(0, 0, player=FakePlayer())
        basic = BasicEnemy(0, 0, player=FakePlayer())

        self.assertTrue(assassin.collides_with(basic))


class FakeExplosion:
    calls = []

    def __init__(self, x, y, radius, damage, target, owner=None):
        self.x = x
        self.y = y
        self.radius = radius
        self.damage = damage
        self.target = target
        self.owner = owner
        FakeExplosion.calls.append(self)

    def apply(self, player=None, enemies=()):
        self.player = player
        self.enemies = tuple(enemies)
        return ()


class ExplosiveEnemyRadiusTests(unittest.TestCase):
    def setUp(self):
        game_world.clear()
        FakeExplosion.calls.clear()
        self.player = FakePlayer()

    def tearDown(self):
        game_world.clear()

    def test_explosive_recognition_range_is_200px_and_both_radii_are_300px(self):
        self.assertEqual(ENEMY_STATS[EnemyType.EXPLOSIVE].attack_range, 200.0)
        self.assertEqual(ExplosiveEnemy.PLAYER_ATTACK_RADIUS, 300.0)
        self.assertEqual(ExplosiveEnemy.DEATH_EXPLOSION_RADIUS, 300.0)

    def test_player_attack_uses_the_new_radius(self):
        enemy = ExplosiveEnemy(
            self.player.x,
            self.player.y,
            player=self.player,
        )

        with patch("enemy_types.Explosion", FakeExplosion):
            enemy.update(0.0)
            enemy.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertEqual(len(FakeExplosion.calls), 1)
        explosion = FakeExplosion.calls[0]
        self.assertEqual(explosion.radius, 300.0)
        self.assertEqual(explosion.target.value, "player")
        self.assertFalse(enemy.is_alive)

    def test_death_explosion_uses_the_new_radius(self):
        enemy = ExplosiveEnemy(
            self.player.x + 400,
            self.player.y,
            player=self.player,
        )

        with patch("enemy_types.Explosion", FakeExplosion):
            enemy.take_damage(enemy.hp)
            enemy.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertEqual(len(FakeExplosion.calls), 1)
        explosion = FakeExplosion.calls[0]
        self.assertEqual(explosion.radius, 300.0)
        self.assertEqual(explosion.target.value, "enemies")
        self.assertEqual(
            explosion.damage,
            enemy.attack_damage
            * EXPLOSIVE_PLAYER_KILL_ENEMY_DAMAGE_MULTIPLIER,
        )


class ExplosiveAnimationTests(unittest.TestCase):
    def setUp(self):
        game_world.clear()
        FakeExplosion.calls.clear()

    def tearDown(self):
        game_world.clear()

    def make_enemy(
        self,
        x=300.0,
        y=400.0,
        player=None,
        sheet=None,
        on_explode=None,
        draw_circle=None,
    ):
        enemy = ExplosiveEnemy(
            x,
            y,
            image=None,
            player=player if player is not None else FakePlayer(),
            draw_rectangle=lambda *args: None,
            on_explode=on_explode,
            draw_circle=draw_circle,
            animation_sheet=sheet,
        )
        enemy.set_screen_position(10.0, 20.0)
        return enemy

    def test_timing_constants_match_the_sheet(self):
        self.assertEqual(EXPLOSIVE_ANIMATION_FRAME_WIDTH, 128)
        self.assertEqual(EXPLOSIVE_ANIMATION_FRAME_HEIGHT, 170)
        self.assertEqual(EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION, 16)
        self.assertEqual(EXPLOSIVE_ANIMATION_SHEET_HEIGHT, 682)
        self.assertEqual(EXPLOSIVE_ATTACK_SECONDS, 0.8)
        self.assertEqual(EXPLOSIVE_ATTACK_FRAMES, 10)
        self.assertEqual(EXPLOSIVE_ATTACK_HIT_FRAME, 9)
        self.assertAlmostEqual(EXPLOSIVE_ATTACK_ANIMATION_SECONDS, 1.28)
        self.assertEqual(EXPLOSIVE_BULLET_HIT_SECONDS, 0.3)
        self.assertEqual(EXPLOSIVE_DIE_SECONDS, 0.8)
        self.assertEqual(EXPLOSIVE_DIE_FRAMES, 14)
        self.assertEqual(EXPLOSIVE_DIE_EXPLOSION_FRAME, 13)
        self.assertAlmostEqual(
            EXPLOSIVE_DIE_ANIMATION_SECONDS,
            0.8 * 16 / 14,
        )

    def test_action_rows_match_the_boom_sheet(self):
        self.assertEqual(ExplosiveAnimation.WALK.row, 0)
        self.assertEqual(ExplosiveAnimation.BASIC_ATTACK.row, 1)
        self.assertEqual(ExplosiveAnimation.BULLET_HIT.row, 2)
        self.assertEqual(ExplosiveAnimation.DIE.row, 3)

        sheet = FakeAnimationSheet()
        enemy = self.make_enemy(sheet=sheet)
        expected_bottoms = {
            ExplosiveAnimation.WALK: 512,
            ExplosiveAnimation.BASIC_ATTACK: 342,
            ExplosiveAnimation.BULLET_HIT: 172,
            ExplosiveAnimation.DIE: 2,
        }
        for action, bottom in expected_bottoms.items():
            sheet.clips.clear()
            enemy._animation_action = action
            enemy._animation_frame = 0

            enemy.draw()

            clip = sheet.clips[-1]
            self.assertEqual(clip[0], 0)
            self.assertEqual(clip[1], bottom)
            self.assertEqual(clip[2], EXPLOSIVE_ANIMATION_FRAME_WIDTH)
            self.assertEqual(clip[3], EXPLOSIVE_ANIMATION_FRAME_HEIGHT)
            self.assertAlmostEqual(clip[8], 96.0)
            self.assertAlmostEqual(
                clip[9],
                96.0
                * EXPLOSIVE_ANIMATION_FRAME_HEIGHT
                / EXPLOSIVE_ANIMATION_FRAME_WIDTH,
            )

    def test_self_detonation_draws_attack_range_during_attack(self):
        circles = []
        player = FakePlayer()
        player.x = 390.0
        player.y = 400.0
        enemy = self.make_enemy(
            player=player,
            sheet=FakeAnimationSheet(),
            draw_circle=lambda *args: circles.append(args),
        )

        enemy.update(0.0)

        self.assertTrue(enemy.shows_attack_range)
        enemy.draw()
        self.assertEqual(
            circles,
            [
                (
                    10,
                    20,
                    round(ExplosiveEnemy.PLAYER_ATTACK_RADIUS),
                    *ExplosiveEnemy.SELF_DETONATION_RANGE_COLOR,
                )
            ],
        )

        enemy.update(EXPLOSIVE_ATTACK_ANIMATION_SECONDS)

        self.assertFalse(enemy.shows_attack_range)
        enemy.draw()
        self.assertEqual(len(circles), 1)

    def test_self_detonation_starts_at_200px_recognition_range(self):
        player = FakePlayer()
        player.x = 201.0
        enemy = self.make_enemy(
            x=0.0,
            y=0.0,
            player=player,
            sheet=FakeAnimationSheet(),
        )
        enemy.move_speed = 0.0

        enemy.update(0.0)
        self.assertFalse(enemy.is_attack_animating)

        player.x = 200.0
        enemy.update(0.0)
        self.assertTrue(enemy.is_attack_animating)

    def test_self_destruct_attack_is_not_hittable(self):
        player = FakePlayer()
        player.x = 390.0
        player.y = 400.0
        enemy = self.make_enemy(player=player, sheet=FakeAnimationSheet())

        self.assertTrue(enemy.is_hittable)

        enemy.update(0.0)

        self.assertTrue(enemy.is_attack_animating)
        self.assertFalse(enemy.is_hittable)

    def test_player_kill_does_not_draw_self_detonation_range(self):
        circles = []
        enemy = self.make_enemy(
            sheet=FakeAnimationSheet(),
            draw_circle=lambda *args: circles.append(args),
        )

        enemy.take_damage(enemy.hp)
        enemy.draw()

        self.assertFalse(enemy.shows_attack_range)
        self.assertEqual(circles, [])

    def test_walk_cycles_frames_and_flips_toward_the_player(self):
        sheet = FakeAnimationSheet()
        player = FakePlayer()
        player.x = 900.0
        player.y = 400.0
        enemy = self.make_enemy(player=player, sheet=sheet)

        enemy.update(0.25)
        self.assertEqual(enemy._animation_action, ExplosiveAnimation.WALK)
        self.assertEqual(enemy._animation_frame, 2)
        enemy.draw()
        self.assertEqual(sheet.clips[-1][5], "")

        player.x = -300.0
        enemy.update(0.1)
        self.assertTrue(enemy.facing_left)
        self.assertEqual(enemy._animation_frame, 3)
        enemy.draw()
        self.assertEqual(sheet.clips[-1][5], "h")

    def test_attack_damages_player_and_stops_counting_on_the_tenth_frame(self):
        sheet = FakeAnimationSheet()
        player = FakePlayer()
        player.x = 390.0
        player.y = 400.0
        exploded = []
        enemy = self.make_enemy(player=player, sheet=sheet, on_explode=lambda: exploded.append(1))

        with patch("enemy_types.Explosion", FakeExplosion):
            enemy.update(0.0)
            self.assertTrue(enemy.is_alive)
            self.assertEqual(enemy._animation_frame, 0)
            self.assertEqual(FakeExplosion.calls, [])

            enemy.update(0.71)
            self.assertEqual(enemy._animation_frame, 8)
            self.assertTrue(enemy.is_alive)
            self.assertEqual(FakeExplosion.calls, [])

            enemy.update(0.01)

        self.assertEqual(enemy._animation_frame, 9)
        self.assertFalse(enemy.is_alive)
        self.assertEqual(len(FakeExplosion.calls), 1)
        explosion = FakeExplosion.calls[0]
        self.assertEqual(explosion.radius, ExplosiveEnemy.PLAYER_ATTACK_RADIUS)
        self.assertEqual(explosion.target.value, "player")
        self.assertIs(explosion.player, player)
        self.assertEqual(explosion.damage, enemy.attack_damage)
        self.assertEqual(explosion.x, 300.0)
        self.assertEqual(explosion.y, 400.0)
        self.assertEqual(exploded, [1])

        with patch("enemy_types.Explosion", FakeExplosion):
            enemy.update(0.08)
            self.assertEqual(enemy._animation_frame, 10)
            self.assertTrue(enemy.is_attack_animating)

            enemy.update(
                EXPLOSIVE_ATTACK_ANIMATION_SECONDS - 0.8 - 2e-9,
            )
            self.assertEqual(
                enemy._animation_frame,
                EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION - 1,
            )
            self.assertTrue(enemy.is_attack_animating)

            enemy.update(2e-9)

        self.assertEqual(len(FakeExplosion.calls), 1)
        self.assertFalse(enemy.is_attack_animating)

    def test_player_kill_starts_die_animation_and_explodes_on_the_fourteenth_frame(self):
        sheet = FakeAnimationSheet()
        exploded = []
        enemy = self.make_enemy(sheet=sheet, on_explode=lambda: exploded.append(1))
        frame_seconds = EXPLOSIVE_DIE_SECONDS / EXPLOSIVE_DIE_FRAMES

        with patch("enemy_types.Explosion", FakeExplosion):
            enemy.take_damage(enemy.hp)
            self.assertFalse(enemy.is_alive)
            self.assertTrue(enemy.is_die_animating)
            self.assertEqual(enemy._animation_frame, 0)
            self.assertEqual(FakeExplosion.calls, [])

            enemy.update(frame_seconds * (EXPLOSIVE_DIE_EXPLOSION_FRAME - 1))
            self.assertEqual(enemy._animation_frame, EXPLOSIVE_DIE_EXPLOSION_FRAME - 1)
            self.assertEqual(FakeExplosion.calls, [])

            enemy.update(frame_seconds + 1e-9)

        self.assertEqual(enemy._animation_frame, EXPLOSIVE_DIE_EXPLOSION_FRAME)
        self.assertEqual(len(FakeExplosion.calls), 1)
        explosion = FakeExplosion.calls[0]
        self.assertEqual(explosion.radius, ExplosiveEnemy.DEATH_EXPLOSION_RADIUS)
        self.assertEqual(explosion.target.value, "enemies")
        self.assertEqual(explosion.x, 300.0)
        self.assertEqual(explosion.y, 400.0)
        self.assertEqual(
            explosion.damage,
            enemy.attack_damage
            * EXPLOSIVE_PLAYER_KILL_ENEMY_DAMAGE_MULTIPLIER,
        )
        self.assertEqual(exploded, [1])

        with patch("enemy_types.Explosion", FakeExplosion):
            enemy.update(frame_seconds * 2)
            self.assertEqual(
                enemy._animation_frame,
                EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION - 1,
            )
            self.assertTrue(enemy.is_die_animating)

            enemy.update(EXPLOSIVE_DIE_ANIMATION_SECONDS)

        self.assertEqual(len(FakeExplosion.calls), 1)
        self.assertFalse(enemy.is_die_animating)

    def test_bullet_hit_interrupts_attack_and_resumes_it(self):
        sheet = FakeAnimationSheet()
        player = FakePlayer()
        player.x = 390.0
        player.y = 400.0
        enemy = self.make_enemy(player=player, sheet=sheet)

        enemy.update(0.0)
        enemy.update(0.24)
        self.assertEqual(enemy._animation_action, ExplosiveAnimation.BASIC_ATTACK)
        self.assertEqual(enemy._animation_frame, 3)

        enemy.take_damage(5)
        self.assertEqual(enemy._animation_action, ExplosiveAnimation.BULLET_HIT)
        self.assertEqual(enemy._animation_duration, EXPLOSIVE_BULLET_HIT_SECONDS)
        self.assertAlmostEqual(enemy._pending_attack_resume_elapsed, 0.24)

        enemy.update(EXPLOSIVE_BULLET_HIT_SECONDS)
        self.assertEqual(enemy._animation_action, ExplosiveAnimation.BASIC_ATTACK)
        self.assertEqual(enemy._animation_frame, 3)
        self.assertTrue(enemy.is_attack_animating)

    def test_explosion_source_death_starts_die_animation_and_explodes_on_the_fourteenth_frame(self):
        sheet = FakeAnimationSheet()
        exploded = []
        enemy = self.make_enemy(sheet=sheet, on_explode=lambda: exploded.append(1))
        frame_seconds = EXPLOSIVE_DIE_SECONDS / EXPLOSIVE_DIE_FRAMES

        with patch("enemy_types.Explosion", FakeExplosion):
            enemy.take_damage(
                enemy.hp,
                source=DAMAGE_SOURCE_EXPLOSION,
            )
            self.assertFalse(enemy.is_alive)
            self.assertTrue(enemy.is_die_animating)
            self.assertEqual(enemy._animation_frame, 0)
            self.assertEqual(FakeExplosion.calls, [])

            enemy.update(frame_seconds * (EXPLOSIVE_DIE_EXPLOSION_FRAME - 1))
            self.assertEqual(enemy._animation_frame, EXPLOSIVE_DIE_EXPLOSION_FRAME - 1)
            self.assertEqual(FakeExplosion.calls, [])

            enemy.update(frame_seconds + 1e-9)

        self.assertEqual(enemy._animation_frame, EXPLOSIVE_DIE_EXPLOSION_FRAME)
        self.assertEqual(len(FakeExplosion.calls), 1)
        explosion = FakeExplosion.calls[0]
        self.assertEqual(explosion.radius, ExplosiveEnemy.DEATH_EXPLOSION_RADIUS)
        self.assertEqual(explosion.target.value, "enemies")
        self.assertEqual(explosion.x, 300.0)
        self.assertEqual(explosion.y, 400.0)
        self.assertEqual(explosion.damage, enemy.attack_damage)
        self.assertEqual(exploded, [1])

    def test_explosion_source_death_without_a_sheet_waits_for_the_legacy_delay(self):
        enemy = self.make_enemy()

        with patch("enemy_types.Explosion", FakeExplosion):
            enemy.take_damage(
                enemy.hp,
                source=DAMAGE_SOURCE_EXPLOSION,
            )
            self.assertFalse(enemy.is_alive)
            self.assertTrue(enemy.is_explosion_animating)
            self.assertEqual(FakeExplosion.calls, [])

            enemy.update(LEGACY_EXPLOSION_ANIMATION_SECONDS / 2)
            self.assertEqual(FakeExplosion.calls, [])

            enemy.update(LEGACY_EXPLOSION_ANIMATION_SECONDS / 2)

        self.assertEqual(len(FakeExplosion.calls), 1)
        self.assertEqual(FakeExplosion.calls[0].target.value, "enemies")
        self.assertEqual(FakeExplosion.calls[0].damage, enemy.attack_damage)
        self.assertFalse(enemy.is_explosion_animating)


class BasicAnimationTests(unittest.TestCase):

    def setUp(self):
        self.player = FakePlayer()
        self.sheet = FakeAnimationSheet()
        self.grave_image = FakeGraveImage()
        self.revived = []
        self.enemy = BasicEnemy(
            0.0,
            0.0,
            image=None,
            player=self.player,
            draw_rectangle=lambda *args: None,
            grave_image=self.grave_image,
            revive_random_source=ReviveRandomStub([0.0, 0.0]),
            on_revive=lambda enemy, enemy_type: self.revived.append(
                (enemy, enemy_type)
            ),
            animation_sheet=self.sheet,
        )
        self.enemy.set_screen_position(300.0, 300.0)

    def move_player_to_contact(self):
        self.player.x = self.enemy.radius + self.player.radius
        self.player.y = self.enemy.y

    def test_non_callable_animation_renderers_disable_enemy_sheet_animations(self):
        broken_sheet = SimpleNamespace(clip_composite_draw=None)
        player = FakePlayer()
        enemies = (
            BasicEnemy(
                0.0,
                0.0,
                image=FakeAssassinImage(),
                player=player,
                draw_rectangle=lambda *args: None,
                animation_sheet=broken_sheet,
            ),
            TankerEnemy(
                0.0,
                0.0,
                image=FakeAssassinImage(),
                player=player,
                draw_rectangle=lambda *args: None,
                animation_sheet=broken_sheet,
            ),
            ArcherEnemy(
                0.0,
                0.0,
                image=FakeAssassinImage(),
                player=player,
                draw_rectangle=lambda *args: None,
                arrow_image=None,
                animation_sheet=broken_sheet,
            ),
            ExplosiveEnemy(
                0.0,
                0.0,
                image=FakeAssassinImage(),
                player=player,
                draw_rectangle=lambda *args: None,
                animation_sheet=broken_sheet,
            ),
        )

        for enemy in enemies:
            with self.subTest(enemy=type(enemy).__name__):
                self.assertFalse(enemy._animation_enabled)

    def test_basic_enemy_attack_is_not_blocked_by_a_broken_animation_sheet(self):
        player = FakePlayer()
        player.x = 0.0
        enemy = BasicEnemy(
            0.0,
            0.0,
            image=FakeAssassinImage(),
            player=player,
            draw_rectangle=lambda *args: None,
            animation_sheet=SimpleNamespace(clip_composite_draw=None),
        )

        enemy.update(0.0)

        self.assertEqual(player.damage_taken, [enemy.attack_damage])

    def test_walk_advances_frames_on_the_configured_interval(self):
        self.enemy.update(0.1)

        self.assertIs(self.enemy._animation_action, BasicAnimation.WALK)
        self.assertEqual(self.enemy._animation_frame, 1)

    def test_draw_flips_when_moving_left(self):
        self.player.x = -200.0
        self.enemy.update(0.1)
        self.enemy.draw()
        self.assertEqual(self.sheet.clips[-1][5], "h")

        self.player.x = 200.0
        self.enemy.update(0.1)
        self.enemy.draw()
        self.assertEqual(self.sheet.clips[-1][5], "")

    def test_action_rows_select_the_configured_clips(self):
        self.assertEqual(BasicAnimation.WALK.row, 0)
        self.assertEqual(BasicAnimation.BASIC_ATTACK.row, 1)
        self.assertEqual(BasicAnimation.BULLET_HIT.row, 2)
        self.assertEqual(BasicAnimation.DIE.row, 3)
        self.assertEqual(BasicAnimation.DIE2.row, 4)
        expected_bottoms = {
            BasicAnimation.WALK: 546,
            BasicAnimation.BASIC_ATTACK: 410,
            BasicAnimation.BULLET_HIT: 274,
            BasicAnimation.DIE: 138,
            BasicAnimation.DIE2: 2,
        }
        for action, bottom in expected_bottoms.items():
            self.sheet.clips.clear()
            self.enemy._animation_action = action
            self.enemy._animation_frame = 0

            self.enemy.draw()

            clip = self.sheet.clips[-1]
            self.assertEqual(clip[0], 0)
            self.assertEqual(clip[1], bottom)
            self.assertEqual(clip[2], BASIC_ANIMATION_FRAME_WIDTH)
            self.assertEqual(clip[3], BASIC_ANIMATION_FRAME_HEIGHT)

    def test_basic_attack_damages_on_the_tenth_frame(self):
        self.move_player_to_contact()
        self.assertEqual(self.enemy.attack_interval, 0.8)
        hit_seconds = (
            self.enemy.attack_interval
            / 16
            * BASIC_BASIC_ATTACK_HIT_FRAME
        )

        self.enemy.update(0.05)
        self.assertTrue(self.enemy.is_basic_attack_animating)
        self.assertEqual(self.player.damage_taken, [])

        self.enemy.update(hit_seconds - 0.05 - 0.01)
        self.assertEqual(self.player.damage_taken, [])

        self.enemy.update(0.02)
        self.assertEqual(self.player.damage_taken, [self.enemy.attack_damage])

    def test_basic_attack_starts_at_100px_range(self):
        self.enemy.move_speed = 0.0
        self.player.x = 101.0
        self.enemy.update(0.016)
        self.assertFalse(self.enemy.is_basic_attack_animating)

        self.player.x = 100.0
        self.enemy.update(0.016)

        self.assertTrue(self.enemy.is_basic_attack_animating)

    def test_bullet_hit_last_three_tenths_of_a_second(self):
        self.assertEqual(BASIC_BULLET_HIT_SECONDS, 0.3)
        self.enemy.take_damage(1)

        self.enemy.update(BASIC_BULLET_HIT_SECONDS - 0.01)
        self.assertTrue(self.enemy.is_bullet_hit_animating)

        self.enemy.update(0.02)
        self.assertFalse(self.enemy.is_bullet_hit_animating)

    def test_bullet_hit_interrupts_then_resumes_basic_attack(self):
        self.move_player_to_contact()
        self.enemy.update(0.05)
        self.assertTrue(self.enemy.is_basic_attack_animating)

        self.enemy.take_damage(1)
        self.assertTrue(self.enemy.is_bullet_hit_animating)
        self.assertEqual(self.player.damage_taken, [])

        self.enemy.update(BASIC_BULLET_HIT_SECONDS + 0.01)
        self.assertTrue(self.enemy.is_basic_attack_animating)
        self.assertEqual(self.player.damage_taken, [])

        self.enemy.update(0.5)
        self.assertEqual(self.player.damage_taken, [self.enemy.attack_damage])

    def test_player_kill_uses_die_then_grave_then_revive(self):
        self.enemy.take_damage(self.enemy.hp)

        self.assertTrue(self.enemy.is_reviving)
        self.assertTrue(self.enemy.is_die_animating)
        self.sheet.clips.clear()
        self.enemy.draw()
        self.assertEqual(
            self.sheet.clips[-1][1],
            BASIC_ANIMATION_SHEET_HEIGHT
            - (BasicAnimation.DIE.row + 1) * BASIC_ANIMATION_FRAME_HEIGHT,
        )
        self.assertEqual(self.grave_image.draws, [])

        self.enemy.update(BASIC_DIE_SECONDS - 0.02)
        self.assertTrue(self.enemy.is_die_animating)
        self.enemy.update(0.02)
        self.assertFalse(self.enemy.is_die_animating)
        self.assertAlmostEqual(
            self.enemy.revival_remaining,
            BASIC_ENEMY_REVIVE_DELAY_SECONDS - BASIC_DIE_SECONDS,
        )

        self.sheet.clips.clear()
        self.enemy.draw()
        self.assertEqual(self.sheet.clips, [])
        self.assertEqual(
            self.grave_image.draws,
            [(300.0, 300.0, self.enemy.radius * 2, self.enemy.radius * 2)],
        )

        self.enemy.update(BASIC_ENEMY_REVIVE_DELAY_SECONDS - BASIC_DIE_SECONDS)
        self.assertEqual(len(self.revived), 1)
        self.assertIs(self.revived[0][0], self.enemy)

    def test_explosion_kill_uses_die2_without_a_grave(self):
        self.enemy.take_damage(
            self.enemy.hp,
            source=DAMAGE_SOURCE_EXPLOSION,
        )

        self.assertFalse(self.enemy.is_reviving)
        self.assertTrue(self.enemy.is_die_animating)
        self.assertIs(self.enemy._animation_action, BasicAnimation.DIE2)

        self.enemy.update(BASIC_DIE_SECONDS + 0.01)

        self.assertFalse(self.enemy.is_die_animating)
        self.assertEqual(self.grave_image.draws, [])
        self.assertEqual(self.revived, [])

    def test_non_reviving_player_kill_uses_die2(self):
        enemy = BasicEnemy(
            0.0,
            0.0,
            player=self.player,
            draw_rectangle=lambda *args: None,
            revive_random_source=ReviveRandomStub([1.0]),
            animation_sheet=self.sheet,
        )

        enemy.take_damage(enemy.hp)

        self.assertFalse(enemy.is_reviving)
        self.assertTrue(enemy.is_die_animating)
        self.assertIs(enemy._animation_action, BasicAnimation.DIE2)


class ArcherAnimationTests(unittest.TestCase):
    def setUp(self):
        game_world.clear()
        self.sheet = FakeAnimationSheet()
        self.player = FakePlayer()

    def tearDown(self):
        game_world.clear()
        del game_world.world[2:]

    def make_enemy(self, x=0.0, player=None):
        return ArcherEnemy(
            x,
            0.0,
            image=FakeAssassinImage(),
            player=self.player if player is None else player,
            draw_rectangle=lambda *args: None,
            arrow_image=None,
            animation_sheet=self.sheet,
        )

    def test_sheet_rows_follow_walk_attack_hit_die_order(self):
        enemy = self.make_enemy()
        expected_bottoms = {
            ArcherAnimation.WALK: ARCHER_ANIMATION_SHEET_HEIGHT
            - ARCHER_ANIMATION_FRAME_HEIGHT,
            ArcherAnimation.ATTACK: ARCHER_ANIMATION_SHEET_HEIGHT
            - 2 * ARCHER_ANIMATION_FRAME_HEIGHT,
            ArcherAnimation.HIT: ARCHER_ANIMATION_SHEET_HEIGHT
            - 3 * ARCHER_ANIMATION_FRAME_HEIGHT,
            ArcherAnimation.DIE: ARCHER_ANIMATION_SHEET_HEIGHT
            - 4 * ARCHER_ANIMATION_FRAME_HEIGHT,
        }
        for action, bottom in expected_bottoms.items():
            with self.subTest(action=action):
                enemy.animation_action = action
                enemy.animation_frame = 3
                self.assertEqual(
                    enemy.animation_frame_rect,
                    (
                        3 * ARCHER_ANIMATION_FRAME_WIDTH,
                        bottom,
                        ARCHER_ANIMATION_FRAME_WIDTH,
                        ARCHER_ANIMATION_FRAME_HEIGHT,
                    ),
                )

    def test_walk_repeats_frames_and_flips_towards_the_player(self):
        self.player.x = 5000.0
        enemy = self.make_enemy()
        self.assertIs(enemy.animation_action, ArcherAnimation.WALK)

        frames = []
        for _ in range(ARCHER_ANIMATION_FRAMES_PER_ACTION):
            enemy.update(ARCHER_ANIMATION_FRAME_SECONDS)
            frames.append(enemy.animation_frame)

        self.assertEqual(frames, list(range(1, 16)) + [0])
        self.assertFalse(enemy.facing_left)
        self.assertGreater(enemy.x, 0.0)

        self.player.x = -1000.0
        enemy.update(ARCHER_ANIMATION_FRAME_SECONDS)
        self.assertTrue(enemy.facing_left)
        enemy.draw()
        self.assertEqual(self.sheet.clips[-1][5], "h")

    def test_entering_range_switches_directly_to_attack_charge_frames(self):
        self.player.x = 300.0
        enemy = self.make_enemy()

        enemy.update(ARCHER_ANIMATION_FRAME_SECONDS)

        self.assertIs(enemy.animation_action, ArcherAnimation.ATTACK)
        self.assertEqual(enemy.animation_frame, 1)
        self.assertAlmostEqual(enemy.attack_charge, 1.0 / 6.0)

        enemy.update(ARCHER_ANIMATION_FRAME_SECONDS * 4)
        self.assertEqual(enemy.animation_frame, 6)
        self.assertEqual(self._arrow_count(), 0)

    def _arrow_count(self):
        from arrow import Arrow

        return sum(
            1
            for layer in game_world.world
            for obj in layer
            if isinstance(obj, Arrow)
        )

    def test_warning_frame_9_runs_before_the_arrow_and_fire_frames_follow(self):
        self.player.x = 300.0
        enemy = self.make_enemy()
        charge_duration = enemy.attack_interval / enemy.CHARGE_SPEED_MULTIPLIER

        enemy.update(charge_duration)

        self.assertTrue(enemy.is_attack_warning)
        self.assertIs(enemy.animation_action, ArcherAnimation.ATTACK)
        self.assertEqual(enemy.animation_frame, ARCHER_ATTACK_WARNING_FRAME)
        self.assertEqual(self._arrow_count(), 0)

        enemy.update(enemy.WARNING_DURATION_SECONDS)

        self.assertEqual(self._arrow_count(), 1)
        self.assertIsNotNone(enemy._attack_fire_elapsed)
        self.assertEqual(
            enemy.animation_frame,
            ARCHER_ATTACK_FIRE_FIRST_FRAME,
        )

        enemy.update(ARCHER_ANIMATION_FRAME_SECONDS)
        self.assertEqual(
            enemy.animation_frame,
            ARCHER_ATTACK_FIRE_FIRST_FRAME + 1,
        )
        for _ in range(ARCHER_ATTACK_FIRE_FRAMES):
            enemy.update(ARCHER_ANIMATION_FRAME_SECONDS)
        self.assertIsNone(enemy._attack_fire_elapsed)
        self.assertIs(enemy.animation_action, ArcherAnimation.WALK)

    def test_leaving_range_reverses_charge_frames_then_returns_to_walk(self):
        self.player.x = 300.0
        enemy = self.make_enemy()
        enemy.update(ARCHER_ANIMATION_FRAME_SECONDS * 4)
        self.assertGreater(enemy.animation_frame, 2)

        self.player.x = 1000.0
        enemy.update(ARCHER_ANIMATION_FRAME_SECONDS * 2)
        reversed_frame = enemy.animation_frame
        self.assertIs(enemy.animation_action, ArcherAnimation.ATTACK)
        self.assertLess(reversed_frame, ARCHER_ATTACK_CHARGE_FRAMES - 1)

        for _ in range(4):
            enemy.update(ARCHER_ANIMATION_FRAME_SECONDS)
        self.assertEqual(enemy.attack_charge, 0.0)
        self.assertIs(enemy.animation_action, ArcherAnimation.WALK)

    def test_hit_plays_once_then_resumes_the_charge_frame(self):
        self.player.x = 300.0
        enemy = self.make_enemy()
        enemy.update(ARCHER_ANIMATION_FRAME_SECONDS * 3)
        expected_frame = enemy.animation_frame

        enemy.take_damage(1)

        self.assertIs(enemy.animation_action, ArcherAnimation.HIT)
        self.assertTrue(enemy.is_bullet_hit_animating)
        self.assertEqual(enemy._animation_duration, ARCHER_BULLET_HIT_SECONDS)
        self.assertEqual(enemy.animation_frame, 0)

        enemy.update(ARCHER_BULLET_HIT_SECONDS / 2)
        self.assertEqual(enemy.animation_frame, 8)

        enemy.update(ARCHER_BULLET_HIT_SECONDS / 2)

        self.assertFalse(enemy.is_bullet_hit_animating)
        self.assertIs(enemy.animation_action, ArcherAnimation.ATTACK)
        self.assertEqual(enemy.animation_frame, expected_frame)

    def test_die_plays_for_half_a_second_and_stays_animating_until_finished(self):
        self.player.x = 300.0
        enemy = self.make_enemy()

        self.assertTrue(enemy.take_damage(enemy.hp))

        self.assertFalse(enemy.is_alive)
        self.assertIs(enemy.animation_action, ArcherAnimation.DIE)
        self.assertTrue(enemy.is_die_animating)
        self.assertEqual(enemy._animation_duration, ARCHER_DIE_SECONDS)

        enemy.update(ARCHER_DIE_SECONDS / 2)
        self.assertEqual(enemy.animation_frame, 8)
        self.assertTrue(enemy.is_die_animating)

        enemy.update(ARCHER_DIE_SECONDS / 2)
        self.assertEqual(enemy.animation_frame, 15)
        self.assertFalse(enemy.is_die_animating)
        self.assertIs(enemy.animation_action, ArcherAnimation.DIE)

    def test_enemy_without_a_sheet_keeps_the_legacy_attack_behavior(self):
        self.player.x = 300.0
        enemy = ArcherEnemy(
            0.0,
            0.0,
            image=FakeAssassinImage(),
            player=self.player,
            draw_rectangle=lambda *args: None,
            arrow_image=None,
        )

        enemy.update(ARCHER_ANIMATION_FRAME_SECONDS)

        self.assertIs(enemy.animation_action, ArcherAnimation.WALK)
        self.assertEqual(enemy.animation_frame, 0)
        self.assertFalse(enemy.facing_left)
        self.assertAlmostEqual(enemy.attack_charge, 1.0 / 6.0)


if __name__ == "__main__":
    unittest.main()
