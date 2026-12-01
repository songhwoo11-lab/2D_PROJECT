import math
import random
import unittest
from unittest import mock

from audio import (
    BATTLE_MUSIC_FILE,
    BATTLE_PORTAL_EXIT_SOUND_FILE,
    BOOM_SOUND_FILE,
    COUNTDOWN_SOUND_FILE,
    DAMAGE_SOUND_FILE,
    DEFEAT_MUSIC_FILE,
    FIRE_MODE_SWITCH_SOUND_FILE,
    MACHINE_GUN_SHOT_SOUND_FILE,
    OVERHEAT_SOUND_FILE,
    PISTOL_SHOT_SOUND_FILE,
    RELOAD_SOUND_FILE,
    RIFLE_SHOT_SOUND_FILE,
    VICTORY_MUSIC_FILE,
)
from battle_scene import (
    VICTORY_SCREEN_DELAY_SECONDS,
    BattleResult,
    BattleScene,
)
import battle_scene
from bullet import Bullet
from enemy import (
    DAMAGE_SOURCE_EXPLOSION,
    ENEMY_STAT_TINT_COLORS,
    ENEMY_STATS,
    ENEMY_WHITE_TINT,
    Enemy,
    EnemyType,
    enemy_stat_tint_color,
)
from enemy_types import (
    ARCHER_DIE_SECONDS,
    ASSASSIN_DIE_SECONDS,
    BASIC_DIE_SECONDS,
    BASIC_ENEMY_REVIVE_HEALTH_RATIO,
    EXPLOSIVE_ATTACK_FRAMES,
    EXPLOSIVE_ATTACK_HIT_FRAME,
    EXPLOSIVE_ATTACK_SECONDS,
    EXPLOSIVE_DIE_ANIMATION_SECONDS,
    EXPLOSIVE_DIE_EXPLOSION_FRAME,
    EXPLOSIVE_DIE_FRAMES,
    EXPLOSIVE_DIE_SECONDS,
    LEGACY_EXPLOSION_ANIMATION_SECONDS,
    ArcherAnimation,
    ArcherEnemy,
    AssassinEnemy,
    BasicEnemy,
    ExplosiveEnemy,
    TankerEnemy,
)
from game_config import (
    AIM_CURSOR_RADIUS,
    DIFFICULTY_EASY,
    DIFFICULTY_HARD,
    DIFFICULTY_NORMAL,
    PICKUP_DRAW_SIZE,
    PLAYER_RADIUS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TOTAL_WAVES,
    WORLD_HEIGHT,
    WORLD_WIDTH,
    player_max_hp,
)
from explosion import Explosion, ExplosionTarget
import game_world
import hud
from player import (
    PLAYER_ANIMATION_FRAMES_PER_ACTION,
    PLAYER_ANIMATION_FRAME_SECONDS,
    PLAYER_DIE_ANIMATION_SECONDS,
    PLAYER_DIE_HOLD_SECONDS,
    PLAYER_DIE_INTRO_HOLD_SECONDS,
    PLAYER_DIE_ZOOM_SCALE,
    Player,
    PlayerAnimation,
)
from pickup import CoolingPickup, HealthPickup, MagazinePickup
from weapon import (
    DEFAULT_GUN_ID,
    Gun,
    MACHINE_GUN_GUN_ID,
    RIFLE_GUN_ID,
)
from waves import WaveDirector, wave_composition, wave_enemy_count, wave_stat_multiplier

PLAYER_DEFEAT_DELAY_SECONDS = (
    PLAYER_DIE_INTRO_HOLD_SECONDS
    + PLAYER_DIE_ANIMATION_SECONDS
    + PLAYER_DIE_HOLD_SECONDS
)


class FakeBackground:
    def draw(self, *args):
        pass


class RecordingBackground:
    def __init__(self):
        self.draws = []

    def draw(self, x, y, width=None, height=None):
        self.draws.append((x, y, width, height))


class FakeImage:
    def __init__(self):
        self.draws = []

    def draw(self, x, y, w=None, h=None):
        self.draws.append((x, y, w, h))


class FakeGunImage(FakeImage):
    def __init__(self, texture="gun-texture"):
        super().__init__()
        self.texture = texture
        self.composite_draws = []

    def composite_draw(self, rad, flip, x, y, w=None, h=None):
        self.composite_draws.append((rad, flip, x, y, w, h))


class FakeFont:
    def draw(self, *args):
        pass


class RecordingAudio:
    def __init__(self):
        self.events = []

    def play(self, name):
        self.events.append(("play", name))

    def play_once(self, name):
        self.events.append(("play_once", name))

    def play_sound(self, name, target_duration=None):
        if target_duration is None:
            self.events.append(("play_sound", name))
        else:
            self.events.append(("play_sound", name, target_duration))

    def pause_sound(self, name):
        self.events.append(("pause_sound", name))

    def resume_sound(self, name):
        self.events.append(("resume_sound", name))

    def stop_sound(self, name):
        self.events.append(("stop_sound", name))

    def stop(self):
        self.events.append(("stop",))


class StubRandom:
    def __init__(self, coin=1, roll=1.0):
        self.coin = coin
        self.roll = roll

    def randint(self, minimum, maximum):
        return self.coin

    def random(self):
        return self.roll

    def uniform(self, minimum, maximum):
        return self.roll * (maximum - minimum) + minimum


class FakeSheet:
    h = 682


class AnimationSheetStub(FakeSheet):
    texture = "explosive-animation-texture"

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


class ReviveRandomStub:
    def __init__(self, rolls):
        self.rolls = list(rolls)

    def random(self):
        if self.rolls:
            return self.rolls.pop(0)
        return 1.0


class SequenceStubRandom(StubRandom):
    """Random stub that returns a fixed sequence of roll values."""

    def __init__(self, coin=1, rolls=None):
        super().__init__(coin=coin, roll=1.0)
        self.rolls = list(rolls or [])

    def random(self):
        if self.rolls:
            return self.rolls.pop(0)
        return self.roll


def make_scene(
    total_waves,
    spawn_rate,
    skip_countdown=True,
    audio=None,
    difficulty=None,
    grave_image=None,
    revive_random_source=None,
    assassin_animation_sheet=None,
    basic_animation_sheet=None,
    explosive_animation_sheet=None,
    archer_animation_sheet=None,
    tanker_animation_sheet=None,
):
    scene = BattleScene(
        Player(WORLD_WIDTH / 2, WORLD_HEIGHT / 2),
        Gun(),
        FakeBackground(),
        hud_font=FakeFont(),
        enemy_images={enemy_type: FakeImage() for enemy_type in EnemyType},
        enemy_draw_rectangle=lambda *args: None,
        enemy_draw_circle=lambda *args: None,
        random_source=random.Random(0),
        difficulty=difficulty,
        grave_image=grave_image,
        revive_random_source=revive_random_source,
        audio=audio,
        assassin_animation_sheet=assassin_animation_sheet,
        basic_animation_sheet=basic_animation_sheet,
        explosive_animation_sheet=explosive_animation_sheet,
        archer_animation_sheet=archer_animation_sheet,
        tanker_animation_sheet=tanker_animation_sheet,
    )
    scene.wave_director = WaveDirector(
        total_waves=total_waves,
        spawn_rate=spawn_rate,
        random_source=random.Random(0),
    )
    scene.spawn_warnings = []
    scene.waves_cleared = False
    if skip_countdown:
        scene.start_countdown_remaining = 0.0
        scene._announce_wave()
    return scene


def make_portal_transition_scene(portal_image=None, gun_image=None, audio=None):
    scene = BattleScene(
        Player(WORLD_WIDTH / 2, WORLD_HEIGHT / 2),
        Gun(),
        FakeBackground(),
        gun_image=gun_image,
        hud_font=FakeFont(),
        enemy_images={enemy_type: FakeImage() for enemy_type in EnemyType},
        enemy_draw_rectangle=lambda *args: None,
        enemy_draw_circle=lambda *args: None,
        random_source=random.Random(0),
        portal_image=portal_image,
        portal_transition=True,
        audio=audio,
    )
    return scene


def alive_enemies():
    return [
        obj
        for layer in game_world.world
        for obj in layer
        if isinstance(obj, Enemy) and obj.is_alive
    ]


class BattleSceneWaveTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)

    def tearDown(self):
        game_world.clear()

    def test_battle_starts_without_spawned_enemies(self):
        self.assertEqual(alive_enemies(), [])
        self.assertEqual(self.scene.spawn_warnings, [])
        self.assertEqual(self.scene.wave_director.current_wave, 1)

    def test_spawning_creates_warnings_before_enemies(self):
        self.scene.update(0.1)

        self.assertEqual(len(self.scene.spawn_warnings), 10)
        self.assertEqual(alive_enemies(), [])

    def test_enemies_appear_after_warning_expires(self):
        self.scene.update(0.1)

        self.scene.update(0.5)

        self.assertEqual(self.scene.spawn_warnings, [])
        self.assertEqual(len(alive_enemies()), 10)

    def test_basic_animation_sheet_is_passed_to_spawned_basic_enemies(self):
        sheet = FakeSheet()
        scene = make_scene(total_waves=1, spawn_rate=1000, basic_animation_sheet=sheet)

        enemy = scene.spawn_enemy(EnemyType.BASIC, 100.0, 100.0)

        self.assertIs(enemy.animation_sheet, sheet)

    def test_tanker_animation_sheet_is_passed_to_spawned_tanker_enemies(self):
        sheet = AnimationSheetStub()
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            tanker_animation_sheet=sheet,
        )

        enemy = scene.spawn_enemy(
            EnemyType.TANKER,
            scene.player.x + 400.0,
            scene.player.y,
        )

        self.assertIs(enemy.animation_sheet, sheet)

    def test_final_wave_animation_sheets_run_through_scene_update_and_draw(self):
        sheets = {
            enemy_type: AnimationSheetStub()
            for enemy_type in EnemyType
        }
        scene = make_scene(
            total_waves=TOTAL_WAVES,
            spawn_rate=1000,
            assassin_animation_sheet=sheets[EnemyType.ASSASSIN],
            basic_animation_sheet=sheets[EnemyType.BASIC],
            explosive_animation_sheet=sheets[EnemyType.EXPLOSIVE],
            archer_animation_sheet=sheets[EnemyType.ARCHER],
            tanker_animation_sheet=sheets[EnemyType.TANKER],
        )
        self.addCleanup(scene.close)
        scene.player.animation_sheet = AnimationSheetStub()
        scene.wave_director.current_wave = TOTAL_WAVES
        scene.wave_director._queue.clear()
        scene.wave_director.spawned_count = wave_enemy_count(TOTAL_WAVES)
        scene.wave_banner_remaining = 0.0
        enemy_count = 0
        for enemy_type, count in wave_composition(TOTAL_WAVES).items():
            for index in range(count):
                angle = (enemy_count + index) * 2 * math.pi / wave_enemy_count(
                    TOTAL_WAVES
                )
                scene.spawn_enemy(
                    enemy_type,
                    scene.player.x + math.cos(angle) * 200,
                    scene.player.y + math.sin(angle) * 200,
                )
            enemy_count += count

        scene.update(1 / 60)

        self.assertEqual(len(alive_enemies()), wave_enemy_count(TOTAL_WAVES))
        with mock.patch("battle_scene.draw_hud"), mock.patch(
            "battle_scene.draw_centered_text"
        ), mock.patch(
            "enemy_types.pico2d.SDL_SetTextureBlendMode",
            return_value=0,
        ), mock.patch(
            "enemy_types.pico2d.SDL_SetTextureAlphaMod",
            return_value=0,
        ), mock.patch(
            "enemy_types.pico2d.draw_line",
        ):
            scene.draw(lambda *args: None)

        self.assertTrue(all(sheet.clips for sheet in sheets.values()))

    def test_explosive_animation_sheet_is_passed_to_spawned_explosive_enemies(self):
        sheet = AnimationSheetStub()
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            explosive_animation_sheet=sheet,
        )

        enemy = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 90.0,
            scene.player.y,
        )

        self.assertIs(enemy.animation_sheet, sheet)
        self.assertIs(enemy.draw_circle, scene.enemy_draw_circle)

    def test_archer_animation_sheet_is_passed_to_spawned_archer_enemies(self):
        sheet = AnimationSheetStub()
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            archer_animation_sheet=sheet,
        )

        enemy = scene.spawn_enemy(
            EnemyType.ARCHER,
            scene.player.x + 400.0,
            scene.player.y,
        )

        self.assertIs(enemy.animation_sheet, sheet)

    def test_archer_die_decrements_remaining_count_at_action_start(self):
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            archer_animation_sheet=AnimationSheetStub(),
        )
        enemy = scene.spawn_enemy(
            EnemyType.ARCHER,
            scene.player.x + 400.0,
            scene.player.y,
        )
        baseline = scene._remaining_enemy_count()

        enemy.take_damage(enemy.hp)

        self.assertIs(enemy.animation_action, ArcherAnimation.DIE)
        self.assertTrue(enemy.is_die_animating)
        self.assertEqual(scene._remaining_enemy_count(), baseline - 1)

        scene.update(1.0 / 60.0)
        self.assertTrue(
            any(
                obj is enemy
                for layer in game_world.world
                for obj in layer
            )
        )

        for _ in range(int((ARCHER_DIE_SECONDS + 0.1) * 60)):
            scene.update(1.0 / 60.0)

        self.assertFalse(
            any(
                obj is enemy
                for layer in game_world.world
                for obj in layer
            )
        )

    def test_explosive_attack_decrements_remaining_count_on_tenth_frame(self):
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            explosive_animation_sheet=AnimationSheetStub(),
        )
        enemy = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 90.0,
            scene.player.y,
        )
        baseline = scene._remaining_enemy_count()
        frame_seconds = EXPLOSIVE_ATTACK_SECONDS / EXPLOSIVE_ATTACK_FRAMES

        enemy.update(0.0)
        enemy.update(frame_seconds * (EXPLOSIVE_ATTACK_HIT_FRAME - 1))
        self.assertEqual(scene._remaining_enemy_count(), baseline)

        enemy.update(frame_seconds + 1e-9)
        self.assertEqual(scene._remaining_enemy_count(), baseline - 1)
        self.assertFalse(enemy.is_alive)

    def test_bullets_do_not_hit_an_explosive_enemy_during_self_destruct(self):
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            explosive_animation_sheet=AnimationSheetStub(),
        )
        enemy = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 90.0,
            scene.player.y,
        )
        enemy.update(0.0)
        self.assertTrue(enemy.is_attack_animating)
        hp_before = enemy.hp

        bullet = Bullet(enemy.x, enemy.y, 0.0, image=object(), damage=5)
        game_world.add_object(bullet, depth=1)
        bullet.update(0.0)

        self.assertEqual(enemy.hp, hp_before)
        self.assertIsNone(bullet.hit_target)
        self.assertEqual(bullet.damage_dealt, 0)
        self.assertIn(
            bullet,
            [obj for layer in game_world.world for obj in layer],
        )
        scene.close()

    def test_explosive_die_decrements_remaining_count_at_action_start(self):
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            explosive_animation_sheet=AnimationSheetStub(),
        )
        enemy = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 400.0,
            scene.player.y,
        )
        baseline = scene._remaining_enemy_count()

        enemy.take_damage(enemy.hp)

        self.assertEqual(scene._remaining_enemy_count(), baseline - 1)
        self.assertTrue(enemy.is_die_animating)

    def test_explosion_kill_also_plays_the_explosive_die_action(self):
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            explosive_animation_sheet=AnimationSheetStub(),
        )
        enemy = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 400.0,
            scene.player.y,
        )
        frame_seconds = EXPLOSIVE_DIE_SECONDS / EXPLOSIVE_DIE_FRAMES

        enemy.take_damage(
            enemy.hp,
            source=DAMAGE_SOURCE_EXPLOSION,
        )

        self.assertFalse(enemy.is_alive)
        self.assertTrue(enemy.is_die_animating)
        self.assertEqual(enemy._animation_frame, 0)

        enemy.update(frame_seconds * (EXPLOSIVE_DIE_EXPLOSION_FRAME - 1))
        self.assertEqual(enemy._animation_frame, EXPLOSIVE_DIE_EXPLOSION_FRAME - 1)
        self.assertTrue(enemy.is_die_animating)

        enemy.update(frame_seconds + 1e-9)
        self.assertEqual(enemy._animation_frame, EXPLOSIVE_DIE_EXPLOSION_FRAME)
        self.assertTrue(enemy.is_die_animating)
        game_world.clear()

    def test_clearing_every_enemy_finishes_the_last_wave(self):
        self.scene.update(0.1)
        self.scene.update(0.5)
        for enemy in alive_enemies():
            enemy.hp = 0

        self.scene.update(0.0)

        self.assertEqual(alive_enemies(), [])
        self.assertTrue(self.scene.waves_cleared)
        self.assertEqual(self.scene.wave_banner_text, "ALL WAVES CLEARED")

    def test_defeated_assassin_reduces_remaining_enemy_count_immediately(self):
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            assassin_animation_sheet=FakeSheet(),
        )
        scene.wave_director._queue.clear()
        enemy = scene._spawn_wave_enemy(
            EnemyType.ASSASSIN,
            scene.player.x + 300,
            scene.player.y,
        )
        remaining_before = scene._remaining_enemy_count()
        enemy.take_damage(enemy.hp)

        scene.update(0.0)

        self.assertEqual(scene._remaining_enemy_count(), remaining_before - 1)
        self.assertIn(
            enemy,
            [obj for layer in game_world.world for obj in layer],
        )
        self.assertTrue(enemy.is_die_animating)
        self.assertTrue(scene.waves_cleared)
        scene.close()

    def test_death_animation_holds_defeated_assassin_until_it_finishes(self):
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            assassin_animation_sheet=FakeSheet(),
        )
        scene.wave_director._queue.clear()
        enemy = scene._spawn_wave_enemy(
            EnemyType.ASSASSIN,
            scene.player.x + 300,
            scene.player.y,
        )
        scene._spawn_wave_enemy(
            EnemyType.BASIC,
            scene.player.x + 600,
            scene.player.y,
        )
        enemy.take_damage(enemy.hp)

        scene.update(0.0)

        self.assertIn(
            enemy,
            [obj for layer in game_world.world for obj in layer],
        )
        self.assertTrue(enemy.is_die_animating)
        self.assertFalse(scene.waves_cleared)

        scene.update(ASSASSIN_DIE_SECONDS)

        self.assertNotIn(
            enemy,
            [obj for layer in game_world.world for obj in layer],
        )
        self.assertFalse(scene.waves_cleared)
        scene.close()

    def test_clearing_a_wave_advances_to_the_next_wave(self):
        scene = make_scene(total_waves=2, spawn_rate=1000)
        scene.update(0.1)
        scene.update(0.5)
        for enemy in alive_enemies():
            enemy.hp = 0

        scene.update(0.0)

        self.assertFalse(scene.waves_cleared)
        self.assertEqual(scene.wave_director.current_wave, 2)
        self.assertEqual(scene.reached_wave, 2)
        self.assertEqual(scene.wave_banner_text, "WAVE 2")

    def test_wave_enemies_use_the_difficulty_stat_multiplier(self):
        expected = {
            DIFFICULTY_EASY: (30, 8, 1, ENEMY_WHITE_TINT),
            DIFFICULTY_NORMAL: (60, 16, 2, ENEMY_STAT_TINT_COLORS[2]),
            DIFFICULTY_HARD: (120, 32, 4, ENEMY_STAT_TINT_COLORS[4]),
        }
        for difficulty, (
            max_hp,
            attack_damage,
            multiplier,
            tint,
        ) in expected.items():
            with self.subTest(difficulty=difficulty):
                scene = make_scene(
                    total_waves=1, spawn_rate=1000, difficulty=difficulty
                )
                scene.wave_director.current_wave = 10

                enemy = scene._spawn_wave_enemy(
                    EnemyType.BASIC,
                    scene.player.x + 500,
                    scene.player.y,
                )

                self.assertEqual(enemy.max_hp, max_hp)
                self.assertEqual(enemy.attack_damage, attack_damage)
                self.assertEqual(enemy.stat_multiplier, multiplier)
                self.assertEqual(enemy.stat_tint_color(), tint)
                scene.close()

    def test_wave_enemies_use_the_early_wave_multiplier(self):
        expected = {
            DIFFICULTY_EASY: (15, 4, 0.5, ENEMY_WHITE_TINT),
            DIFFICULTY_NORMAL: (30, 8, 1, ENEMY_WHITE_TINT),
            DIFFICULTY_HARD: (60, 16, 2, ENEMY_STAT_TINT_COLORS[2]),
        }
        for difficulty, (
            max_hp,
            attack_damage,
            multiplier,
            tint,
        ) in expected.items():
            with self.subTest(difficulty=difficulty):
                scene = make_scene(
                    total_waves=1, spawn_rate=1000, difficulty=difficulty
                )

                enemy = scene._spawn_wave_enemy(
                    EnemyType.BASIC,
                    scene.player.x + 500,
                    scene.player.y,
                )

                self.assertEqual(enemy.max_hp, max_hp)
                self.assertEqual(enemy.attack_damage, attack_damage)
                self.assertEqual(enemy.stat_multiplier, multiplier)
                self.assertEqual(enemy.stat_tint_color(), tint)
                scene.close()

    def test_default_battle_difficulty_is_normal(self):
        self.assertEqual(self.scene.difficulty, DIFFICULTY_NORMAL)

    def test_player_hp_follows_the_selected_difficulty(self):
        expected = {
            DIFFICULTY_EASY: 100,
            DIFFICULTY_NORMAL: 150,
            DIFFICULTY_HARD: 200,
        }
        for difficulty, max_hp in expected.items():
            with self.subTest(difficulty=difficulty):
                scene = make_scene(
                    total_waves=1, spawn_rate=1000, difficulty=difficulty
                )

                self.assertEqual(player_max_hp(difficulty), max_hp)
                self.assertEqual(scene.player.max_hp, max_hp)
                self.assertEqual(scene.player.hp, max_hp)
                self.assertEqual(scene.player.hp_trail.max_hp, max_hp)
                scene.close()

    def test_default_battle_player_has_normal_hp(self):
        self.assertEqual(self.scene.player.max_hp, 150)
        self.assertEqual(self.scene.player.hp, 150)

    def test_reset_map_reapplies_the_difficulty_hp(self):
        scene = make_scene(
            total_waves=1, spawn_rate=1000, difficulty=DIFFICULTY_HARD
        )
        scene.player.hp = 1

        scene.reset_map()

        self.assertEqual(scene.player.max_hp, 200)
        self.assertEqual(scene.player.hp, 200)
        self.assertEqual(scene.player.hp_trail.max_hp, 200)
        self.assertEqual(scene.player.hp_trail.value, 200)
        scene.close()

    def test_remaining_enemy_count_includes_queued_warnings_and_alive(self):
        total = self.scene.wave_director.total_to_spawn
        self.assertEqual(self.scene._remaining_enemy_count(), total)

        self.scene.update(0.1)
        self.assertEqual(self.scene._remaining_enemy_count(), total)

        self.scene.update(0.5)
        enemies = alive_enemies()
        self.assertEqual(len(enemies), total)

        for enemy in enemies[:3]:
            enemy.hp = 0

        self.assertEqual(self.scene._remaining_enemy_count(), total - 3)

    def test_reset_map_restores_the_first_wave(self):
        self.scene.update(0.1)
        self.scene.waves_cleared = True
        self.scene.coins = 12
        self.scene.pickups.append(
            MagazinePickup(self.scene.player.x, self.scene.player.y, 5)
        )

        self.scene.reset_map()

        self.assertEqual(self.scene.wave_director.current_wave, 1)
        self.assertEqual(self.scene.spawn_warnings, [])
        self.assertFalse(self.scene.waves_cleared)
        self.assertTrue(self.scene.is_counting_down)
        self.assertEqual(self.scene.wave_banner_text, "")
        self.assertEqual(alive_enemies(), [])
        self.assertEqual(self.scene.coins, 0)
        self.assertEqual(self.scene.pickups, [])


class BattleSceneStartCountdownTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            skip_countdown=False,
        )

    def tearDown(self):
        game_world.clear()

    def test_battle_starts_after_three_seconds(self):
        self.assertTrue(self.scene.is_counting_down)
        self.assertEqual(self.scene.start_countdown_remaining, 3.0)
        self.assertEqual(self.scene.wave_banner_text, "")

        self.scene.update(2.9)

        self.assertTrue(self.scene.is_counting_down)
        self.assertEqual(self.scene.spawn_warnings, [])
        self.assertEqual(self.scene.elapsed_time, 0.0)

        self.scene.update(0.2)

        self.assertFalse(self.scene.is_counting_down)
        self.assertEqual(self.scene.wave_banner_text, "WAVE 1")

        self.scene.update(0.1)

        self.assertEqual(len(self.scene.spawn_warnings), 10)
        self.assertAlmostEqual(self.scene.elapsed_time, 0.1)

    def test_player_can_move_during_the_countdown(self):
        start_x = self.scene.player.x
        self.scene.keys.add("d")

        self.scene.update(1.0)

        self.assertGreater(self.scene.player.x, start_x)
        self.assertTrue(self.scene.is_counting_down)

    def test_gun_does_not_fire_during_the_countdown(self):
        magazine_ammo = self.scene.gun.magazine_ammo
        self.scene.mouse_down("left")

        self.scene.update(0.0)

        self.assertEqual(self.scene.gun_recoil_remaining, 0.0)
        self.assertEqual(self.scene.gun.magazine_ammo, magazine_ammo)

    def test_gun_fires_after_the_countdown(self):
        self.scene.update(3.0)
        self.scene.mouse_down("left")

        self.scene.update(0.0)

        self.assertEqual(
            self.scene.gun_recoil_remaining,
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS,
        )

    def test_escape_does_not_pause_during_the_countdown(self):
        self.scene.key_down("escape")
        self.assertFalse(self.scene.paused)

        self.scene.key_up("escape")
        self.scene.update(3.0)
        self.scene.key_down("escape")

        self.assertTrue(self.scene.paused)

    def test_countdown_number_is_drawn(self):
        self.scene.player.image = FakeImage()
        with mock.patch("battle_scene.draw_hud"), mock.patch(
            "battle_scene.draw_centered_text"
        ) as draw_text:
            self.scene.draw(lambda *args: None)

        draw_text.assert_any_call(
            self.scene.hud_font,
            SCREEN_HEIGHT * 3 / 4,
            "3",
            (255, 220, 100),
        )


class BattleSceneMusicTests(unittest.TestCase):
    def tearDown(self):
        game_world.clear()

    def make_audio_scene(self, total_waves=1, skip_countdown=True):
        audio = RecordingAudio()
        scene = make_scene(
            total_waves=total_waves,
            spawn_rate=1000,
            skip_countdown=skip_countdown,
            audio=audio,
        )
        return scene, audio

    def test_music_starts_immediately_when_there_is_no_entry_animation(self):
        _scene, audio = self.make_audio_scene(skip_countdown=False)

        self.assertEqual(audio.events, [("play", BATTLE_MUSIC_FILE)])

    def test_countdown_sound_plays_once_when_battle_countdown_starts(self):
        scene, audio = self.make_audio_scene(skip_countdown=False)
        audio.events.clear()

        scene.update(0.0)
        scene.update(1.0)

        self.assertEqual(
            audio.events,
            [("play_sound", COUNTDOWN_SOUND_FILE)],
        )

    def test_music_starts_when_the_portal_entry_animation_ends(self):
        audio = RecordingAudio()
        scene = make_portal_transition_scene(audio=audio)
        audio.events.clear()

        scene.update(battle_scene.BATTLE_PORTAL_EXIT_SECONDS)
        scene.update(battle_scene.BATTLE_PORTAL_FADE_SECONDS)

        self.assertEqual(audio.events, [])

        scene.update(battle_scene.BATTLE_PORTAL_CAMERA_PAN_SECONDS)

        self.assertEqual(audio.events, [("play", BATTLE_MUSIC_FILE)])
        self.assertTrue(scene.is_counting_down)

        audio.events.clear()
        scene.update(3.0)

        self.assertEqual(
            audio.events,
            [("play_sound", COUNTDOWN_SOUND_FILE)],
        )

    def test_music_continues_through_wave_advances(self):
        scene, audio = self.make_audio_scene(total_waves=2)
        audio.events.clear()

        scene.update(0.1)
        scene.update(0.5)
        for enemy in alive_enemies():
            enemy.hp = 0
        scene.update(0.0)

        self.assertEqual(audio.events, [])

    def test_pause_stops_music_and_resume_starts_it_again(self):
        scene, audio = self.make_audio_scene()
        audio.events.clear()

        scene.key_down("escape")
        self.assertEqual(
            audio.events,
            [("stop",), ("pause_sound", RELOAD_SOUND_FILE)],
        )

        scene.key_up("escape")
        scene.key_down("escape")

        self.assertEqual(
            audio.events[2:],
            [("play", BATTLE_MUSIC_FILE), ("resume_sound", RELOAD_SOUND_FILE)],
        )

    def test_defeat_plays_the_lose_track_once(self):
        scene, audio = self.make_audio_scene()
        scene.player.hp = 0
        audio.events.clear()

        scene.update(0.0)
        self.assertEqual(audio.events, [])

        scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS + PLAYER_DIE_ANIMATION_SECONDS)
        self.assertEqual(audio.events, [])

        scene.update(PLAYER_DIE_HOLD_SECONDS)

        self.assertEqual(
            audio.events,
            [
                ("stop",),
                ("stop_sound", RELOAD_SOUND_FILE),
                ("play_sound", DEFEAT_MUSIC_FILE),
            ],
        )

    def test_defeat_does_not_replay_the_lose_track_on_later_updates(self):
        scene, audio = self.make_audio_scene()
        scene.player.hp = 0
        audio.events.clear()

        scene.update(0.0)
        scene.update(0.5)
        self.assertEqual(audio.events, [])

        scene.update(PLAYER_DEFEAT_DELAY_SECONDS)

        expected_events = [
            ("stop",),
            ("stop_sound", RELOAD_SOUND_FILE),
            ("play_sound", DEFEAT_MUSIC_FILE),
        ]
        self.assertEqual(audio.events, expected_events)

        scene.update(0.5)
        self.assertEqual(audio.events, expected_events)

    def test_victory_plays_the_win_track_once(self):
        scene, audio = self.make_audio_scene()
        scene.waves_cleared = True
        audio.events.clear()

        scene.update(0.0)
        self.assertEqual(audio.events, [])

        scene.update(VICTORY_SCREEN_DELAY_SECONDS)

        self.assertEqual(
            audio.events,
            [
                ("stop",),
                ("stop_sound", RELOAD_SOUND_FILE),
                ("play_sound", VICTORY_MUSIC_FILE),
            ],
        )

    def test_victory_does_not_replay_the_win_track_on_later_updates(self):
        scene, audio = self.make_audio_scene()
        scene.waves_cleared = True
        audio.events.clear()

        scene.update(0.0)
        scene.update(VICTORY_SCREEN_DELAY_SECONDS)
        scene.update(0.5)

        self.assertEqual(
            audio.events,
            [
                ("stop",),
                ("stop_sound", RELOAD_SOUND_FILE),
                ("play_sound", VICTORY_MUSIC_FILE),
            ],
        )

    def test_quit_stops_music(self):
        scene, audio = self.make_audio_scene()
        scene.paused = True
        scene.pause_menu_index = 2
        audio.events.clear()

        scene.key_down("space")

        self.assertEqual(
            audio.events,
            [("stop",), ("stop_sound", RELOAD_SOUND_FILE)],
        )

    def test_reset_map_restarts_music_without_an_entry_animation(self):
        scene, audio = self.make_audio_scene()
        audio.events.clear()

        scene.reset_map()

        self.assertEqual(
            audio.events,
            [
                ("stop",),
                ("stop_sound", RELOAD_SOUND_FILE),
                ("play", BATTLE_MUSIC_FILE),
            ],
        )

        audio.events.clear()
        scene.update(3.0)

        self.assertEqual(
            audio.events,
            [("play_sound", COUNTDOWN_SOUND_FILE)],
        )


class BattleSceneShotSoundTests(unittest.TestCase):
    def tearDown(self):
        game_world.clear()

    def make_audio_scene(self, gun_id=DEFAULT_GUN_ID):
        audio = RecordingAudio()
        scene = make_scene(total_waves=1, spawn_rate=1000, audio=audio)
        scene.gun = Gun.from_gun_id(gun_id)
        audio.events.clear()
        return scene, audio

    def fire_once(self, scene):
        scene.mouse_down("left")
        scene.update(0.0)
        scene.mouse_up("left")
        scene.gun.cooldown_remaining = 0.0

    def test_fire_mode_switch_plays_sound_once_per_change(self):
        scene, audio = self.make_audio_scene()

        scene.key_down("e")
        scene.key_up("e")
        scene.key_down("e")

        self.assertEqual(
            audio.events,
            [
                ("play_sound", FIRE_MODE_SWITCH_SOUND_FILE),
                ("play_sound", FIRE_MODE_SWITCH_SOUND_FILE),
            ],
        )

    def test_every_pistol_shot_plays_the_sound_once(self):
        scene, audio = self.make_audio_scene()

        self.fire_once(scene)
        self.fire_once(scene)

        self.assertEqual(
            audio.events,
            [
                ("play_sound", PISTOL_SHOT_SOUND_FILE),
                ("play_sound", PISTOL_SHOT_SOUND_FILE),
            ],
        )

    def test_every_rifle_shot_plays_the_sound_once(self):
        scene, audio = self.make_audio_scene(gun_id=RIFLE_GUN_ID)

        self.fire_once(scene)
        self.fire_once(scene)

        self.assertEqual(
            audio.events,
            [
                ("play_sound", RIFLE_SHOT_SOUND_FILE),
                ("play_sound", RIFLE_SHOT_SOUND_FILE),
            ],
        )

    def test_every_machine_gun_shot_plays_the_sound_once(self):
        scene, audio = self.make_audio_scene(gun_id=MACHINE_GUN_GUN_ID)

        self.fire_once(scene)
        self.fire_once(scene)

        self.assertEqual(
            audio.events,
            [
                ("play_sound", MACHINE_GUN_SHOT_SOUND_FILE),
                ("play_sound", MACHINE_GUN_SHOT_SOUND_FILE),
            ],
        )

    def test_rifle_auto_fire_emits_every_shot_then_the_reload_sound(self):
        scene, audio = self.make_audio_scene(gun_id=RIFLE_GUN_ID)
        scene.start_countdown_remaining = 0.0
        scene.key_down("e")
        scene.mouse_down("left")

        for _ in range(scene.gun.magazine_size):
            scene.update(scene.gun.fire_interval_seconds + 0.001)
        scene.update(scene.gun.fire_interval_seconds + 0.001)

        self.assertEqual(
            [
                event
                for event in audio.events
                if event == ("play_sound", RIFLE_SHOT_SOUND_FILE)
            ],
            [("play_sound", RIFLE_SHOT_SOUND_FILE)] * scene.gun.magazine_size,
        )
        self.assertEqual(
            audio.events[-1],
            ("play_sound", RELOAD_SOUND_FILE, scene.gun.reload_seconds),
        )


class BattleSceneExplosionSoundTests(unittest.TestCase):
    def tearDown(self):
        game_world.clear()

    def make_audio_scene(self, audio=None):
        scene = make_scene(total_waves=1, spawn_rate=1000, audio=audio)
        if audio is not None:
            audio.events.clear()
        return scene

    def test_self_destruct_on_the_player_plays_boom_once(self):
        audio = RecordingAudio()
        scene = self.make_audio_scene(audio)
        scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x,
            scene.player.y,
        )

        scene.update(0.0)
        scene.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertEqual(
            audio.events,
            [
                ("play_sound", DAMAGE_SOUND_FILE),
                ("play_sound", BOOM_SOUND_FILE),
            ],
        )

    def test_killing_an_explosive_enemy_plays_boom_once(self):
        audio = RecordingAudio()
        scene = self.make_audio_scene(audio)
        enemy = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 400,
            scene.player.y + 400,
        )

        enemy.take_damage(enemy.hp)
        scene.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertEqual(audio.events, [("play_sound", BOOM_SOUND_FILE)])

    def test_chained_explosions_play_boom_for_each_enemy(self):
        audio = RecordingAudio()
        scene = self.make_audio_scene(audio)
        bomber = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 400,
            scene.player.y + 400,
        )
        victim = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 430,
            scene.player.y + 400,
        )
        victim.hp = 1

        bomber.take_damage(bomber.hp)
        scene.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertEqual(
            audio.events,
            [("play_sound", BOOM_SOUND_FILE), ("play_sound", BOOM_SOUND_FILE)],
        )

    def test_non_explosive_death_is_silent(self):
        audio = RecordingAudio()
        scene = self.make_audio_scene(audio)
        enemy = scene.spawn_enemy(
            EnemyType.BASIC,
            scene.player.x + 400,
            scene.player.y + 400,
        )

        enemy.take_damage(enemy.hp)

        self.assertEqual(audio.events, [])

    def test_explosion_without_audio_is_safe(self):
        scene = self.make_audio_scene()
        enemy = scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 400,
            scene.player.y + 400,
        )

        enemy.take_damage(enemy.hp)
        scene.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertFalse(enemy.is_alive)


class BattleSceneOverheatSoundTests(unittest.TestCase):
    def tearDown(self):
        game_world.clear()

    def make_audio_scene(self):
        audio = RecordingAudio()
        scene = make_scene(total_waves=1, spawn_rate=1000, audio=audio)
        audio.events.clear()
        return scene, audio

    def overheat_with_one_shot(self, scene):
        scene.gun.temperature = scene.gun.temperature_limit - 0.2
        scene.gun.cooldown_remaining = 0.0
        scene.mouse_down("left")
        scene.update(0.0)
        scene.mouse_up("left")

    def test_overheat_plays_the_sound_once(self):
        scene, audio = self.make_audio_scene()

        self.overheat_with_one_shot(scene)

        self.assertTrue(scene.gun.overheated)
        self.assertEqual(
            audio.events,
            [
                ("play_sound", OVERHEAT_SOUND_FILE),
                ("play_sound", PISTOL_SHOT_SOUND_FILE),
            ],
        )

    def test_blocked_shots_do_not_replay_the_overheat_sound(self):
        scene, audio = self.make_audio_scene()
        self.overheat_with_one_shot(scene)
        audio.events.clear()

        scene.mouse_down("left")
        scene.update(0.0)
        scene.mouse_up("left")

        self.assertEqual(audio.events, [])


class BattleSceneReloadSoundTests(unittest.TestCase):
    def tearDown(self):
        game_world.clear()

    def make_audio_scene(self, gun_id=DEFAULT_GUN_ID):
        audio = RecordingAudio()
        scene = make_scene(total_waves=1, spawn_rate=1000, audio=audio)
        scene.gun = Gun.from_gun_id(gun_id)
        audio.events.clear()
        return scene, audio

    def test_pressing_r_plays_the_reload_sound_once(self):
        scene, audio = self.make_audio_scene()
        scene.gun.magazine_ammo = 0

        scene.key_down("r")

        self.assertTrue(scene.gun.reloading)
        self.assertEqual(
            audio.events,
            [("play_sound", RELOAD_SOUND_FILE, scene.gun.reload_seconds)],
        )

    def test_repeated_r_while_reloading_does_not_replay_the_sound(self):
        scene, audio = self.make_audio_scene()
        scene.gun.magazine_ammo = 0

        scene.key_down("r")
        scene.key_up("r")
        scene.key_down("r")

        self.assertEqual(
            audio.events,
            [("play_sound", RELOAD_SOUND_FILE, scene.gun.reload_seconds)],
        )

    def test_reload_without_needed_ammo_plays_no_sound(self):
        scene, audio = self.make_audio_scene()

        scene.key_down("r")

        self.assertFalse(scene.gun.reloading)
        self.assertEqual(audio.events, [])

    def test_automatic_reload_plays_the_sound_once(self):
        scene, audio = self.make_audio_scene(gun_id=RIFLE_GUN_ID)
        scene.gun.magazine_ammo = 0

        scene.mouse_down("left")
        scene.update(0.0)
        scene.mouse_up("left")

        self.assertTrue(scene.gun.reloading)
        self.assertEqual(
            audio.events,
            [("play_sound", RELOAD_SOUND_FILE, scene.gun.reload_seconds)],
        )

    def test_firing_with_ammo_plays_no_reload_sound(self):
        scene, audio = self.make_audio_scene()

        scene.mouse_down("left")
        scene.update(0.0)
        scene.mouse_up("left")

        self.assertEqual(
            audio.events,
            [("play_sound", PISTOL_SHOT_SOUND_FILE)],
        )

    def test_each_gun_uses_its_own_reload_duration(self):
        for gun_id in (DEFAULT_GUN_ID, RIFLE_GUN_ID, MACHINE_GUN_GUN_ID):
            with self.subTest(gun_id=gun_id):
                game_world.clear()
                scene, audio = self.make_audio_scene(gun_id=gun_id)
                scene.gun.magazine_ammo = 0

                scene.key_down("r")

                self.assertEqual(
                    audio.events,
                    [("play_sound", RELOAD_SOUND_FILE, scene.gun.reload_seconds)],
                )

    def test_reload_without_audio_is_safe(self):
        scene = make_scene(total_waves=1, spawn_rate=1000)
        scene.gun.magazine_ammo = 0

        scene.key_down("r")

        self.assertTrue(scene.gun.reloading)

    def test_pausing_pauses_the_reload_sound(self):
        scene, audio = self.make_audio_scene()
        scene.gun.magazine_ammo = 0
        scene.key_down("r")
        audio.events.clear()

        scene.key_down("escape")

        self.assertEqual(
            audio.events,
            [("stop",), ("pause_sound", RELOAD_SOUND_FILE)],
        )

    def test_resuming_resumes_the_reload_sound(self):
        scene, audio = self.make_audio_scene()
        scene.gun.magazine_ammo = 0
        scene.key_down("r")
        scene.key_down("escape")
        scene.key_up("escape")
        audio.events.clear()

        scene.key_down("escape")

        self.assertEqual(
            audio.events,
            [("play", BATTLE_MUSIC_FILE), ("resume_sound", RELOAD_SOUND_FILE)],
        )

    def test_resuming_from_the_pause_menu_resumes_the_reload_sound(self):
        scene, audio = self.make_audio_scene()
        scene.key_down("escape")
        scene.key_up("escape")
        audio.events.clear()

        scene.key_down("space")

        self.assertEqual(
            audio.events,
            [("play", BATTLE_MUSIC_FILE), ("resume_sound", RELOAD_SOUND_FILE)],
        )


class BattleScenePortalTransitionTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_portal_transition_scene()

    def tearDown(self):
        game_world.clear()

    def test_transition_starts_at_the_center_with_the_system_cursor(self):
        start_x, start_y = self.scene.portal_transition_start_position
        end_x, end_y = self.scene.portal_transition_end_position

        self.assertEqual(
            self.scene.portal_transition_start_position,
            self.scene.initial_player_position,
        )
        self.assertTrue(self.scene.portal_transition_active)
        self.assertEqual((self.scene.player.x, self.scene.player.y), (start_x, start_y))
        self.assertGreater(start_y, end_y)
        self.assertFalse(self.scene.portal_fade_active)
        self.assertFalse(self.scene.is_counting_down)
        self.assertFalse(self.scene.shows_aim_cursor)
        self.assertTrue(self.scene.shows_system_cursor)
        self.assertEqual(self.scene.start_countdown_remaining, 3.0)

    def test_transition_starts_the_stand_animation_from_frame_zero(self):
        player = self.scene.player

        self.assertIs(player.animation_action, PlayerAnimation.STAND)
        self.assertEqual(player.animation_frame, 0)

        # 포털 페이드/팬 단계에서도 stand 프레임이 계속 전진한다.
        self.scene.update(PLAYER_ANIMATION_FRAME_SECONDS)
        self.assertIs(player.animation_action, PlayerAnimation.STAND)
        self.assertEqual(player.animation_frame, 1)

        self.scene.update(PLAYER_ANIMATION_FRAME_SECONDS)
        self.assertEqual(player.animation_frame, 2)

    def test_stand_animation_keeps_playing_through_the_whole_portal_transition(self):
        player = self.scene.player
        total = battle_scene.BATTLE_PORTAL_EXIT_SECONDS
        total += battle_scene.BATTLE_PORTAL_FADE_SECONDS
        total += battle_scene.BATTLE_PORTAL_CAMERA_PAN_SECONDS
        step = 1.0 / 60.0

        elapsed = 0.0
        while self.scene.portal_transition_active:
            self.scene.update(step)
            elapsed += step
            self.assertIs(player.animation_action, PlayerAnimation.STAND)
        self.assertLessEqual(elapsed, total + step * 2)

        self.assertFalse(self.scene.portal_transition_active)

    def test_transition_plays_the_portal_exit_sound_once(self):
        audio = RecordingAudio()

        make_portal_transition_scene(audio=audio)

        self.assertEqual(
            audio.events,
            [("play_sound", BATTLE_PORTAL_EXIT_SOUND_FILE)],
        )

    def test_transition_without_audio_is_safe(self):
        scene = make_portal_transition_scene(audio=None)

        self.assertTrue(scene.portal_transition_active)

    def test_transition_moves_down_and_decelerates_geometrically(self):
        start_y = self.scene.portal_transition_start_position[1]
        end_y = self.scene.portal_transition_end_position[1]
        total_distance = start_y - end_y

        self.scene.update(battle_scene.BATTLE_PORTAL_EXIT_SECONDS / 2)
        first_half_distance = start_y - self.scene.player.y
        mid_transition_angle = self.scene.portal_transition_angle

        self.scene.update(battle_scene.BATTLE_PORTAL_EXIT_SECONDS / 2)
        second_half_distance = (start_y - first_half_distance) - self.scene.player.y

        self.assertGreater(first_half_distance, second_half_distance * 3.0)
        self.assertGreater(first_half_distance, total_distance * 0.7)
        self.assertGreater(mid_transition_angle, 0.0)
        self.assertTrue(self.scene.portal_fade_active)
        self.assertTrue(self.scene.portal_transition_active)
        self.assertFalse(self.scene.is_counting_down)

    def test_portal_fades_out_before_the_countdown_starts(self):
        self.scene.update(battle_scene.BATTLE_PORTAL_EXIT_SECONDS)

        self.assertEqual(
            (self.scene.player.x, self.scene.player.y),
            self.scene.portal_transition_end_position,
        )
        self.assertIsNone(self.scene.player.render_angle)
        self.assertIsNone(self.scene.player.render_opacity)
        self.assertIsNone(self.scene.player.render_scale)
        self.assertTrue(self.scene.portal_transition_active)
        self.assertFalse(self.scene.is_counting_down)
        camera_during_fade = (self.scene.camera.x, self.scene.camera.y)

        self.scene.update(battle_scene.BATTLE_PORTAL_FADE_SECONDS / 2)

        self.assertTrue(self.scene.portal_transition_active)
        self.assertFalse(self.scene.is_counting_down)
        self.assertFalse(self.scene.shows_aim_cursor)
        self.assertTrue(self.scene.shows_system_cursor)
        self.assertEqual((self.scene.camera.x, self.scene.camera.y), camera_during_fade)

        self.scene.update(battle_scene.BATTLE_PORTAL_FADE_SECONDS / 2)

        end_x, end_y = self.scene.portal_transition_end_position
        expected_camera_y = min(
            max(end_y - SCREEN_HEIGHT / 2, 0.0),
            WORLD_HEIGHT - SCREEN_HEIGHT,
        )
        self.assertTrue(self.scene.portal_camera_pan_active)
        self.assertEqual((self.scene.camera.x, self.scene.camera.y), camera_during_fade)
        self.assertTrue(self.scene.portal_transition_active)
        self.assertFalse(self.scene.portal_fade_active)
        self.assertFalse(self.scene.is_counting_down)

        self.scene.update(battle_scene.BATTLE_PORTAL_CAMERA_PAN_SECONDS / 2)

        self.assertLess(self.scene.camera.y, camera_during_fade[1])
        self.assertGreater(self.scene.camera.y, expected_camera_y)
        self.assertTrue(self.scene.portal_camera_pan_active)
        self.assertFalse(self.scene.is_counting_down)

        self.scene.update(battle_scene.BATTLE_PORTAL_CAMERA_PAN_SECONDS / 2)

        self.assertAlmostEqual(self.scene.camera.y, expected_camera_y)
        self.assertFalse(self.scene.portal_camera_pan_active)
        self.assertFalse(self.scene.portal_transition_active)
        self.assertFalse(self.scene.portal_fade_active)
        self.assertTrue(self.scene.is_counting_down)
        self.assertEqual(self.scene.start_countdown_remaining, 3.0)
        self.assertTrue(self.scene.shows_aim_cursor)
        self.assertFalse(self.scene.shows_system_cursor)

        self.scene.update(3.0)

        self.assertFalse(self.scene.is_counting_down)
        self.assertEqual(self.scene.wave_banner_text, "WAVE 1")

    def test_fading_portal_image_becomes_transparent_then_is_restored(self):
        portal_image = mock.MagicMock()
        scene = make_portal_transition_scene(portal_image)
        scene.player.image = mock.MagicMock()
        scene.update(battle_scene.BATTLE_PORTAL_EXIT_SECONDS)
        scene.update(battle_scene.BATTLE_PORTAL_FADE_SECONDS / 2)
        portal_image.opacify.reset_mock()

        scene.draw(lambda *args: None)

        self.assertEqual(
            portal_image.opacify.call_args_list,
            [mock.call(0.5), mock.call(1.0)],
        )

    def test_portal_image_is_not_drawn_during_the_camera_pan(self):
        portal_image = mock.MagicMock()
        scene = make_portal_transition_scene(portal_image)
        scene.player.image = mock.MagicMock()
        scene.update(battle_scene.BATTLE_PORTAL_EXIT_SECONDS)
        scene.update(battle_scene.BATTLE_PORTAL_FADE_SECONDS)

        scene.draw(lambda *args: None)

        portal_image.draw.assert_not_called()

    def test_transition_draws_the_equipped_gun_with_the_player_transform(self):
        gun_image = mock.MagicMock()
        gun_image.texture = None
        scene = make_portal_transition_scene(gun_image=gun_image)
        scene.player.image = mock.MagicMock()
        scene.update(battle_scene.BATTLE_PORTAL_EXIT_SECONDS / 2)

        scene.draw(lambda *args: None)

        angle, flip, x, y, width, height = gun_image.composite_draw.call_args.args
        player_x, player_y = scene.player.screen_position
        reverse_angle = -(
            battle_scene.BATTLE_PORTAL_EXIT_ROTATIONS * math.tau
            - scene.portal_transition_angle
        )
        final_x = (
            math.cos(scene.player.aim_angle) * PLAYER_RADIUS * 0.6
            - scene._gun_pivot_left_offset()
        )
        final_y = (
            math.sin(scene.player.aim_angle) * PLAYER_RADIUS * 0.6
            - scene._gun_pivot_y_offset()
        )
        cosine = math.cos(reverse_angle)
        sine = math.sin(reverse_angle)
        expected_offset_x = (
            final_x * cosine - final_y * sine
        ) * scene.portal_transition_scale
        expected_offset_y = (
            final_x * sine + final_y * cosine
        ) * scene.portal_transition_scale

        self.assertAlmostEqual(angle, reverse_angle)
        self.assertEqual(flip, "")
        self.assertAlmostEqual(x, player_x + expected_offset_x)
        self.assertAlmostEqual(y, player_y + expected_offset_y)
        self.assertLess(
            math.hypot(x - player_x, y - player_y),
            PLAYER_RADIUS * 0.6 + 1.0,
        )
        self.assertAlmostEqual(width, 126 * scene.portal_transition_scale)
        self.assertAlmostEqual(height, 72 * scene.portal_transition_scale)
        self.assertEqual(
            gun_image.opacify.call_args_list,
            [mock.call(scene.portal_transition_opacity), mock.call(1.0)],
        )

    def test_gun_returns_to_the_battle_position_after_player_animation(self):
        gun_image = mock.MagicMock()
        gun_image.texture = None
        scene = make_portal_transition_scene(gun_image=gun_image)
        scene.player.image = mock.MagicMock()
        scene.update(battle_scene.BATTLE_PORTAL_EXIT_SECONDS)
        gun_image.composite_draw.reset_mock()

        scene.draw(lambda *args: None)

        angle, flip, x, y, width, height = gun_image.composite_draw.call_args.args
        player_x, player_y = scene.player.screen_position
        expected_x = (
            player_x
            + math.cos(scene.player.aim_angle) * PLAYER_RADIUS * 0.6
            - scene._gun_pivot_left_offset()
        )
        expected_y = (
            player_y
            + math.sin(scene.player.aim_angle) * PLAYER_RADIUS * 0.6
            - scene._gun_pivot_y_offset()
        )
        self.assertAlmostEqual(x, expected_x)
        self.assertAlmostEqual(y, expected_y)
        self.assertAlmostEqual(width, 126)
        self.assertAlmostEqual(height, 72)
        gun_image.opacify.assert_not_called()

    def test_transition_ignores_gameplay_input(self):
        self.scene.key_down("d")
        self.scene.mouse_down("left")

        self.assertEqual(self.scene.keys, set())
        self.assertFalse(self.scene.mouse_held)
        self.assertFalse(self.scene.paused)

    def test_transition_draws_the_portal_image_and_no_hud(self):
        portal_image = mock.MagicMock()
        scene = make_portal_transition_scene(portal_image)
        scene.player.image = mock.MagicMock()

        with mock.patch("battle_scene.draw_hud") as draw_hud, mock.patch(
            "battle_scene.draw_centered_text"
        ) as draw_text:
            scene.draw(lambda *args: None)

        portal_image.draw.assert_called_once_with(
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT / 2,
            battle_scene.BATTLE_PORTAL_IMAGE_WIDTH,
            battle_scene.BATTLE_PORTAL_IMAGE_HEIGHT,
        )
        draw_hud.assert_not_called()
        draw_text.assert_not_called()


class BattleSceneRewardTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)

    def tearDown(self):
        game_world.clear()

    def _defeat_one_enemy(self):
        enemy = self.scene._spawn_wave_enemy(
            EnemyType.BASIC,
            self.scene.player.x + 300,
            self.scene.player.y,
        )
        enemy.hp = 0
        self.scene.update(0.0)

    def test_defeating_an_enemy_awards_coins_and_can_drop_a_magazine(self):
        self.scene.random_source = SequenceStubRandom(coin=4, rolls=[0.9, 0.9, 0.0])

        self._defeat_one_enemy()

        self.assertEqual(self.scene.coins, 4)
        self.assertEqual(len(self.scene.pickups), 1)
        self.assertEqual(self.scene.pickups[0].amount, 10)

    def test_magazine_can_drop_at_three_hundred_or_more_ammo(self):
        self.scene.random_source = SequenceStubRandom(coin=2, rolls=[0.9, 0.9, 0.0])
        self.scene.gun.magazine_ammo = 10
        self.scene.gun.reserve_ammo = 290

        self._defeat_one_enemy()

        self.assertEqual(self.scene.coins, 2)
        self.assertEqual(len(self.scene.pickups), 1)

    def test_no_magazine_drops_when_the_roll_reaches_thirty_percent(self):
        self.scene.random_source = StubRandom(coin=2, roll=0.30)
        self.scene.gun.magazine_ammo = 10
        self.scene.gun.reserve_ammo = 290

        self._defeat_one_enemy()

        self.assertEqual(self.scene.coins, 2)
        self.assertEqual(self.scene.pickups, [])

    def test_health_drop_replaces_the_magazine_drop(self):
        self.scene.player.hp = 50
        self.scene.random_source = SequenceStubRandom(coin=1, rolls=[0.0])

        self._defeat_one_enemy()

        self.assertEqual(len(self.scene.health_pickups), 1)
        self.assertEqual(self.scene.pickups, [])

    def test_magazine_drop_replaces_the_health_drop(self):
        self.scene.player.hp = 50
        self.scene.random_source = SequenceStubRandom(
            coin=1,
            rolls=[0.9, 0.9, 0.0],
        )

        self._defeat_one_enemy()

        self.assertEqual(len(self.scene.pickups), 1)
        self.assertEqual(self.scene.health_pickups, [])

    def test_only_one_drop_type_appears_per_enemy(self):
        self.scene.player.hp = 50

        for rolls in ([0.0, 0.9, 0.9], [0.9, 0.0, 0.9], [0.9, 0.9, 0.0], [0.0, 0.0, 0.9]):
            self.scene.pickups = []
            self.scene.health_pickups = []
            self.scene.cooling_pickups = []
            self.scene.random_source = SequenceStubRandom(coin=1, rolls=list(rolls))

            self._defeat_one_enemy()

            total = (
                len(self.scene.pickups)
                + len(self.scene.health_pickups)
                + len(self.scene.cooling_pickups)
            )
            self.assertLessEqual(total, 1, "한 번의 처치로 두 종류가 함께 드롭되면 안 된다")

    def test_health_drop_is_skipped_when_the_map_limit_is_reached(self):
        self.scene.player.hp = 50
        self.scene.health_pickups = [
            HealthPickup(0.0, 0.0),
            HealthPickup(10.0, 10.0),
        ]
        self.scene.cooling_pickups = []
        self.scene.random_source = SequenceStubRandom(coin=1, rolls=[0.9, 0.0])

        self._defeat_one_enemy()

        self.assertEqual(len(self.scene.health_pickups), 2)
        self.assertEqual(len(self.scene.pickups), 1)

    def test_explosive_self_destruct_still_drops_items(self):
        self.scene.player.hp = 50
        self.scene.random_source = StubRandom(coin=1, roll=0.0)
        enemy = self.scene._spawn_wave_enemy(
            EnemyType.EXPLOSIVE,
            self.scene.player.x,
            self.scene.player.y,
        )

        with mock.patch.object(
            self.scene,
            "_drop_health_pickup",
            wraps=self.scene._drop_health_pickup,
        ) as drop:
            self.scene.update(0.0)
            self.assertTrue(enemy.is_explosion_animating)
            self.scene.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertFalse(enemy.is_alive)
        drop.assert_called_once()

    def test_explosive_killed_by_player_still_drops_items(self):
        self.scene.player.hp = 50
        self.scene.random_source = StubRandom(coin=1, roll=0.0)
        enemy = self.scene._spawn_wave_enemy(
            EnemyType.EXPLOSIVE,
            self.scene.player.x + 300,
            self.scene.player.y,
        )

        enemy.take_damage(enemy.hp)
        self.scene.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertEqual(len(self.scene.health_pickups), 1)

    def test_enemy_killed_by_an_explosion_still_drops_items(self):
        self.scene.player.hp = 50
        self.scene.random_source = StubRandom(coin=1, roll=0.0)
        victim = self.scene._spawn_wave_enemy(
            EnemyType.BASIC,
            self.scene.player.x + 300,
            self.scene.player.y,
        )
        victim.hp = 5
        victim.move_speed = 0.0
        bomber = self.scene._spawn_wave_enemy(
            EnemyType.EXPLOSIVE,
            victim.x + 10,
            victim.y,
        )

        bomber.take_damage(bomber.hp)
        self.scene.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertFalse(victim.is_alive)
        self.assertEqual(len(self.scene.health_pickups), 2)
        self.assertTrue(
            any(
                pickup.x == victim.x and pickup.y == victim.y
                for pickup in self.scene.health_pickups
            )
        )
        self.assertEqual(self.scene.pickups, [])

    def test_explosive_enemy_killed_by_an_explosion_still_drops_items(self):
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            explosive_animation_sheet=AnimationSheetStub(),
        )
        scene.player.hp = 50
        scene.random_source = StubRandom(coin=1, roll=0.0)
        victim = scene._spawn_wave_enemy(
            EnemyType.EXPLOSIVE,
            scene.player.x + 400,
            scene.player.y,
        )
        victim.hp = 5
        victim.move_speed = 0.0
        bomber = scene._spawn_wave_enemy(
            EnemyType.EXPLOSIVE,
            victim.x + 10,
            victim.y,
        )

        bomber.take_damage(bomber.hp)
        self.assertTrue(victim.is_alive)
        for _ in range(150):
            scene.update(1.0 / 60.0)
            if not victim.is_alive:
                self.assertTrue(victim.is_die_animating)
                break

        self.assertFalse(victim.is_alive)
        for _ in range(int((EXPLOSIVE_DIE_ANIMATION_SECONDS + 0.1) * 60)):
            scene.update(1.0 / 60.0)

        self.assertEqual(len(scene.health_pickups), 2)
        self.assertTrue(
            any(
                pickup.x == victim.x and pickup.y == victim.y
                for pickup in scene.health_pickups
            )
        )

    def test_walking_over_a_magazine_adds_reserve_ammo(self):
        self.scene.gun.magazine_ammo = 2
        self.scene.gun.reserve_ammo = 40
        self.scene.pickups.append(
            MagazinePickup(
                self.scene.player.x,
                self.scene.player.y,
                10,
            )
        )

        self.scene._update_pickups(0.0)

        self.assertEqual(self.scene.gun.magazine_ammo, 2)
        self.assertEqual(self.scene.gun.reserve_ammo, 50)
        self.assertEqual(self.scene.pickups, [])

    def test_full_magazine_still_takes_the_pickup(self):
        self.scene.gun.magazine_ammo = self.scene.gun.spec.magazine_size
        self.scene.gun.reserve_ammo = 40
        self.scene.pickups.append(
            MagazinePickup(
                self.scene.player.x,
                self.scene.player.y,
                10,
            )
        )

        self.scene._update_pickups(0.0)

        self.assertEqual(
            self.scene.gun.magazine_ammo,
            self.scene.gun.spec.magazine_size,
        )
        self.assertEqual(self.scene.gun.reserve_ammo, 50)
        self.assertEqual(len(self.scene.pickups), 0)


class BattleSceneEnemyRevivalTests(unittest.TestCase):
    def tearDown(self):
        game_world.clear()

    def _make_scene(self, revive_type_index=0):
        grave_image = FakeImage()
        scene = make_scene(
            total_waves=1,
            spawn_rate=1000,
            grave_image=grave_image,
            revive_random_source=ReviveRandomStub(
                [0.05, revive_type_index / 4.0]
            ),
        )
        # 부활 동작만 확인하도록 남은 웨이브 스폰 큐를 비운다.
        scene.wave_director.pending_spawns(1e9)
        scene.spawn_warnings = []
        return scene, grave_image

    def _spawn_basic(self, scene):
        return scene.spawn_enemy(
            EnemyType.BASIC, scene.player.x + 300, scene.player.y
        )

    def _all_enemies(self):
        return [
            obj
            for layer in game_world.world
            for obj in layer
            if isinstance(obj, Enemy)
        ]

    def test_player_kill_enters_grave_state_without_reward(self):
        scene, grave_image = self._make_scene()
        enemy = self._spawn_basic(scene)
        scene.random_source = StubRandom(coin=4, roll=0.0)
        remaining_before = scene._remaining_enemy_count()

        enemy.take_damage(enemy.hp)
        scene.update(0.0)

        self.assertIn(enemy, self._all_enemies())
        self.assertTrue(enemy.is_reviving)
        self.assertIs(enemy.image, grave_image)
        self.assertEqual(scene.coins, 0)
        self.assertEqual(scene.pickups, [])
        self.assertEqual(scene.health_pickups, [])
        self.assertEqual(scene._remaining_enemy_count(), remaining_before)
        scene.close()

    def test_grave_image_is_drawn_during_revival_delay(self):
        scene, grave_image = self._make_scene()
        enemy = self._spawn_basic(scene)
        enemy.set_screen_position(100.0, 200.0)
        enemy.take_damage(enemy.hp)

        enemy.draw()

        self.assertEqual(grave_image.draws, [(100.0, 200.0, 96.0, 96.0)])
        scene.close()

    def test_bullets_pass_through_a_grave_without_hit_feedback(self):
        scene, _ = self._make_scene()
        enemy = self._spawn_basic(scene)
        enemy.take_damage(enemy.hp)

        bullet = Bullet(enemy.x, enemy.y, 0.0, image=object(), damage=5)
        # depth 2 레이어를 새로 만들면 테스트 종료 후 world 구조가 남으므로
        # 기존 적 레이어에 넣어 순회 판정만 확인한다.
        game_world.add_object(bullet, depth=1)
        bullet.update(0.0)

        all_objects = [obj for layer in game_world.world for obj in layer]
        self.assertIn(bullet, all_objects)
        self.assertIsNone(bullet.hit_target)
        self.assertIsNone(bullet.hit_result)
        self.assertEqual(bullet.damage_dealt, 0)
        self.assertEqual(enemy.hp, 0.0)
        self.assertTrue(enemy.is_reviving)
        scene._record_shot_feedback([bullet])
        self.assertEqual(scene.shot_feedbacks, [])
        scene.close()

    def test_explosion_does_not_hit_a_grave(self):
        scene, _ = self._make_scene()
        enemy = self._spawn_basic(scene)
        enemy.take_damage(enemy.hp)

        explosion = Explosion(
            enemy.x,
            enemy.y,
            200.0,
            10.0,
            ExplosionTarget.ENEMIES_ONLY,
        )

        self.assertEqual(explosion.apply(enemies=self._all_enemies()), ())
        self.assertEqual(enemy.hp, 0.0)
        self.assertTrue(enemy.is_reviving)
        scene.close()

    def test_revives_after_one_second_as_chosen_type_with_half_scaled_hp(self):
        cases = (
            (0, EnemyType.ARCHER, ArcherEnemy),
            (1, EnemyType.ASSASSIN, AssassinEnemy),
            (2, EnemyType.TANKER, TankerEnemy),
            (3, EnemyType.EXPLOSIVE, ExplosiveEnemy),
        )
        for index, enemy_type, enemy_class in cases:
            with self.subTest(enemy_type=enemy_type.value):
                game_world.clear()
                scene, _ = self._make_scene(revive_type_index=index)
                enemy = self._spawn_basic(scene)
                x, y = enemy.x, enemy.y
                enemy.take_damage(enemy.hp)

                scene.update(0.5)
                self.assertTrue(enemy.is_reviving)
                self.assertEqual(
                    [obj for obj in self._all_enemies() if obj is not enemy], []
                )

                scene.update(0.5)

                revived = [
                    obj for obj in self._all_enemies() if obj is not enemy
                ]
                self.assertEqual(len(revived), 1)
                self.assertIsInstance(revived[0], enemy_class)
                self.assertNotIn(enemy, self._all_enemies())
                self.assertEqual(revived[0].x, x)
                self.assertEqual(revived[0].y, y)
                multiplier = wave_stat_multiplier(
                    scene.wave_director.current_wave, scene.difficulty
                )
                scaled_max_hp = ENEMY_STATS[enemy_type].max_hp * multiplier
                self.assertEqual(revived[0].stat_multiplier, multiplier)
                self.assertEqual(revived[0].max_hp, scaled_max_hp)
                self.assertEqual(
                    revived[0].hp,
                    scaled_max_hp * BASIC_ENEMY_REVIVE_HEALTH_RATIO,
                )
                self.assertAlmostEqual(revived[0].hp / revived[0].max_hp, 0.5)
                scene.close()

    def test_revival_stats_follow_current_wave_and_difficulty(self):
        cases = (
            (DIFFICULTY_EASY, 1, 0.5),
            (DIFFICULTY_EASY, 10, 1),
            (DIFFICULTY_NORMAL, 1, 1),
            (DIFFICULTY_NORMAL, 10, 2),
            (DIFFICULTY_HARD, 1, 2),
            (DIFFICULTY_HARD, 10, 4),
        )
        for difficulty, wave, multiplier in cases:
            with self.subTest(difficulty=difficulty, wave=wave):
                game_world.clear()
                scene, _ = self._make_scene()
                scene.difficulty = difficulty
                scene.wave_director.current_wave = wave
                enemy = self._spawn_basic(scene)
                enemy.take_damage(enemy.hp)

                scene.update(1.0)

                revived = self._all_enemies()
                self.assertEqual(len(revived), 1)
                archer = revived[0]
                base = ENEMY_STATS[EnemyType.ARCHER]
                scaled_max_hp = base.max_hp * multiplier
                expected_hp = scaled_max_hp * BASIC_ENEMY_REVIVE_HEALTH_RATIO
                self.assertEqual(archer.stat_multiplier, multiplier)
                self.assertEqual(archer.max_hp, scaled_max_hp)
                self.assertEqual(archer.hp, expected_hp)
                self.assertAlmostEqual(archer.hp / archer.max_hp, 0.5)
                self.assertEqual(
                    archer.attack_damage, base.attack_damage * multiplier
                )
                self.assertEqual(
                    archer.stat_tint_color(),
                    enemy_stat_tint_color(multiplier),
                )
                scene.close()

    def test_revived_enemy_health_bar_shows_fifty_percent(self):
        scene, _ = self._make_scene()
        enemy = self._spawn_basic(scene)
        enemy.take_damage(enemy.hp)
        scene.update(1.0)

        revived = self._all_enemies()[0]
        rectangles = []
        revived.draw_rectangle = lambda *args: rectangles.append(args)
        revived.set_screen_position(100.0, 200.0)
        revived.draw()

        trailing, current = rectangles[:2]
        bar_left = 100.0 - revived.radius
        bar_width = revived.radius * 2
        self.assertAlmostEqual(trailing[2], bar_left + bar_width * 0.5)
        self.assertAlmostEqual(current[2], bar_left + bar_width * 0.5)
        self.assertAlmostEqual(revived.hp / revived.max_hp, 0.5)
        scene.close()

    def test_wave_clear_waits_for_the_revival_to_finish(self):
        scene, _ = self._make_scene()
        enemy = self._spawn_basic(scene)

        enemy.take_damage(enemy.hp)
        scene.update(0.0)
        self.assertTrue(enemy.is_reviving)
        self.assertEqual(scene._remaining_enemy_count(), 1)
        self.assertFalse(scene.waves_cleared)

        scene.update(1.0)
        revived = self._all_enemies()
        self.assertEqual(len(revived), 1)
        revived[0].take_damage(revived[0].hp)
        scene.update(0.0)

        self.assertTrue(scene.waves_cleared)
        scene.close()

    def test_explosion_kill_does_not_leave_a_grave(self):
        scene, _ = self._make_scene()
        victim = self._spawn_basic(scene)
        bomber = scene.spawn_enemy(
            EnemyType.EXPLOSIVE, victim.x + 10, victim.y
        )
        victim.hp = 5
        victim.move_speed = 0.0

        bomber.take_damage(bomber.hp)
        scene.update(LEGACY_EXPLOSION_ANIMATION_SECONDS)

        self.assertFalse(victim.is_reviving)
        self.assertNotIn(victim, self._all_enemies())
        scene.close()


class BattleScenePickupImageTests(unittest.TestCase):
    def setUp(self):
        self.ammo_image = FakeImage()
        self.health_image = FakeImage()
        self.scene = make_scene(total_waves=1, spawn_rate=1000)
        self.scene.ammo_image = self.ammo_image
        self.scene.health_image = self.health_image

    def tearDown(self):
        game_world.clear()

    def _defeat_one_enemy(self):
        enemy = self.scene._spawn_wave_enemy(
            EnemyType.BASIC,
            self.scene.player.x + 300,
            self.scene.player.y,
        )
        enemy.hp = 0
        self.scene.update(0.0)

    def test_magazine_drop_uses_the_ammo_image(self):
        self.scene.random_source = SequenceStubRandom(coin=1, rolls=[0.9, 0.9, 0.0])

        self._defeat_one_enemy()

        self.assertEqual(len(self.scene.pickups), 1)
        self.assertIs(self.scene.pickups[0].image, self.ammo_image)

    def test_health_drop_uses_the_health_image(self):
        self.scene.player.hp = 50
        self.scene.random_source = StubRandom(coin=1, roll=0.0)

        self._defeat_one_enemy()

        self.assertEqual(len(self.scene.health_pickups), 1)
        self.assertIs(self.scene.health_pickups[0].image, self.health_image)

    def test_pickups_are_drawn_with_their_images(self):
        self.scene.pickups.append(
            MagazinePickup(
                self.scene.player.x,
                self.scene.player.y,
                10,
                image=self.ammo_image,
            )
        )
        self.scene.health_pickups.append(
            HealthPickup(
                self.scene.player.x,
                self.scene.player.y,
                image=self.health_image,
            )
        )
        rectangles = []

        self.scene._draw_pickups(
            lambda x1, y1, x2, y2, *args: rectangles.append((x1, y1, x2, y2))
        )

        self.assertEqual(len(self.ammo_image.draws), 1)
        self.assertEqual(len(self.health_image.draws), 1)
        self.assertEqual(rectangles, [])

    def test_pickup_images_are_drawn_at_the_pickup_position(self):
        pickup = MagazinePickup(
            self.scene.player.x,
            self.scene.player.y,
            10,
            image=self.ammo_image,
        )
        self.scene.pickups.append(pickup)

        self.scene._draw_pickups(lambda *args: None)

        screen_x, screen_y, width, height = self.ammo_image.draws[0]
        expected_x, expected_y = self.scene.camera.world_to_screen(
            self.scene.player.x,
            self.scene.player.y,
        )
        self.assertAlmostEqual(screen_x, expected_x)
        self.assertAlmostEqual(screen_y, expected_y)
        self.assertEqual(width, PICKUP_DRAW_SIZE)
        self.assertEqual(height, PICKUP_DRAW_SIZE)

    def test_pickup_without_image_falls_back_to_a_rectangle(self):
        self.scene.pickups.append(
            MagazinePickup(self.scene.player.x, self.scene.player.y, 10)
        )
        rectangles = []

        self.scene._draw_pickups(
            lambda x1, y1, x2, y2, *args: rectangles.append((x1, y1, x2, y2))
        )

        self.assertEqual(len(rectangles), 1)


class BattleSceneHealthDropTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)

    def tearDown(self):
        game_world.clear()

    def _defeat_one_enemy(self):
        enemy = self.scene._spawn_wave_enemy(
            EnemyType.BASIC,
            self.scene.player.x + 300,
            self.scene.player.y,
        )
        enemy.hp = 0
        self.scene.update(0.0)

    def test_damaged_player_can_receive_a_health_drop(self):
        self.scene.player.hp = 50
        self.scene.random_source = StubRandom(coin=1, roll=0.0)

        self._defeat_one_enemy()

        self.assertEqual(len(self.scene.health_pickups), 1)
        self.assertEqual(self.scene.health_pickups[0].amount, 10)

    def test_full_hp_player_never_receives_a_health_drop(self):
        self.scene.random_source = StubRandom(coin=1, roll=0.0)

        self._defeat_one_enemy()

        self.assertEqual(self.scene.health_pickups, [])

    def test_no_health_drop_when_two_are_already_on_the_map(self):
        self.scene.player.hp = 50
        self.scene.random_source = StubRandom(coin=1, roll=0.0)
        self.scene.health_pickups = [
            HealthPickup(0.0, 0.0),
            HealthPickup(10.0, 10.0),
        ]

        self._defeat_one_enemy()

        self.assertEqual(len(self.scene.health_pickups), 2)

    def test_collected_health_items_no_longer_count_toward_the_limit(self):
        self.scene.player.hp = 50
        self.scene.random_source = StubRandom(coin=1, roll=0.0)
        self.scene.health_pickups = [
            HealthPickup(0.0, 0.0),
            HealthPickup(10.0, 10.0),
        ]
        self.scene.health_pickups.pop()

        self._defeat_one_enemy()

        self.assertEqual(len(self.scene.health_pickups), 2)

    def test_walking_over_health_restores_ten_hp(self):
        self.scene.player.hp = 50
        self.scene.health_pickups.append(
            HealthPickup(self.scene.player.x, self.scene.player.y)
        )

        self.scene._update_pickups(0.0)

        self.assertEqual(self.scene.player.hp, 60)
        self.assertEqual(self.scene.health_pickups, [])

    def test_health_pickup_respects_the_max_hp(self):
        self.scene.player.hp = self.scene.player.max_hp - 5
        self.scene.health_pickups.append(
            HealthPickup(self.scene.player.x, self.scene.player.y)
        )

        self.scene._update_pickups(0.0)

        self.assertEqual(self.scene.player.hp, self.scene.player.max_hp)
        self.assertEqual(self.scene.health_pickups, [])

    def test_full_hp_player_leaves_the_health_pickup_on_the_map(self):
        self.scene.health_pickups.append(
            HealthPickup(self.scene.player.x, self.scene.player.y)
        )

        self.scene._update_pickups(0.0)

        self.assertEqual(len(self.scene.health_pickups), 1)

    def test_overheated_gun_leaves_the_cooling_pickup_on_the_map(self):
        self.scene.gun.temperature = 100.0
        self.scene.gun.overheated = True
        self.scene.cooling_pickups.append(
            CoolingPickup(self.scene.player.x, self.scene.player.y)
        )

        self.scene._update_pickups(0.0)

        self.assertEqual(self.scene.gun.temperature, 100.0)
        self.assertEqual(len(self.scene.cooling_pickups), 1)

    def test_walking_over_cooling_item_reduces_temperature(self):
        self.scene.gun.temperature = 100.0
        self.scene.cooling_pickups.append(
            CoolingPickup(self.scene.player.x, self.scene.player.y)
        )

        self.scene._update_pickups(0.0)

        self.assertLess(self.scene.gun.temperature, 100.0)
        self.assertEqual(self.scene.cooling_pickups, [])


class BattleSceneFlowTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)

    def tearDown(self):
        game_world.clear()

    def test_tanker_jump_attack_warning_draws_yellow_then_red_circle(self):
        tanker = TankerEnemy(
            self.scene.player.x + 1000,
            self.scene.player.y,
            player=self.scene.player,
            animation_sheet=AnimationSheetStub(),
        )
        game_world.add_object(tanker, depth=1)
        circles = []
        self.scene.enemy_draw_circle = lambda *args: circles.append(args)
        with mock.patch("enemy_types.random.uniform", side_effect=[0.0, 0.0]):
            self.assertTrue(tanker.play_jump_attack())

        self.scene._draw_tanker_jump_attack_warnings()
        self.assertEqual(
            circles[-1],
            (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, 200, 255, 255, 0, 160),
        )

        tanker.update(0.5)
        self.scene._draw_tanker_jump_attack_warnings()
        self.assertEqual(
            circles[-1],
            (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, 200, 255, 0, 0, 200),
        )

    def test_escape_pauses_the_battle_and_freezes_updates(self):
        self.scene.key_down("escape")

        self.scene.update(0.1)

        self.assertTrue(self.scene.paused)
        self.assertEqual(self.scene.spawn_warnings, [])
        self.assertEqual(self.scene.gun.temperature, self.scene.gun.temperature)

    def test_escape_resumes_the_battle(self):
        self.scene.key_down("escape")
        self.scene.key_up("escape")

        self.scene.key_down("escape")

        self.assertFalse(self.scene.paused)

    def test_q_no_longer_pauses_the_battle(self):
        self.scene.key_down("q")

        self.assertFalse(self.scene.paused)

    def test_gameplay_keys_are_ignored_while_paused(self):
        original_mode = self.scene.gun.fire_mode
        self.scene.key_down("escape")

        self.scene.key_down("e")

        self.assertEqual(self.scene.gun.fire_mode, original_mode)

    def test_pause_menu_navigation_wraps_around(self):
        self.scene.key_down("escape")

        self.scene.key_down("s")
        self.assertEqual(self.scene.pause_menu_index, 1)
        self.scene.key_up("s")
        self.scene.key_down("s")
        self.assertEqual(self.scene.pause_menu_index, 2)
        self.scene.key_up("s")
        self.scene.key_down("s")
        self.assertEqual(self.scene.pause_menu_index, 0)
        self.scene.key_up("s")
        self.scene.key_down("w")
        self.assertEqual(self.scene.pause_menu_index, 2)

    def test_settings_option_requests_the_settings_panel(self):
        self.scene.key_down("escape")
        self.scene.key_down("s")

        self.scene.key_down("space")

        self.assertTrue(self.scene.settings_requested)
        self.assertTrue(self.scene.paused)
        self.assertFalse(self.scene.finished)

    def test_resume_option_closes_the_pause_menu(self):
        self.scene.key_down("escape")

        self.scene.key_down("space")

        self.assertFalse(self.scene.paused)
        self.assertFalse(self.scene.finished)

    def test_quit_option_finishes_the_battle(self):
        self.scene.key_down("escape")
        self.scene.key_down("s")
        self.scene.key_up("s")
        self.scene.key_down("s")
        self.scene.key_up("s")

        self.scene.key_down("space")

        self.assertTrue(self.scene.finished)
        self.assertFalse(self.scene.paused)
        self.assertIs(self.scene.result, BattleResult.QUIT)
        self.assertFalse(self.scene.exit_requested)

    def test_player_death_finishes_the_battle_as_a_defeat(self):
        self.scene.player.hp = 0

        self.scene.update(0.0)
        self.assertFalse(self.scene.finished)

        self.scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS + PLAYER_DIE_ANIMATION_SECONDS)
        self.assertFalse(self.scene.finished)
        self.assertIsNone(self.scene.result)

        self.scene.update(PLAYER_DIE_HOLD_SECONDS)

        self.assertTrue(self.scene.finished)
        self.assertIs(self.scene.result, BattleResult.DEFEAT)

    def test_clearing_all_waves_finishes_the_battle_as_a_victory(self):
        self.scene.waves_cleared = True

        self.scene.update(0.0)
        self.assertFalse(self.scene.finished)

        self.scene.update(VICTORY_SCREEN_DELAY_SECONDS)

        self.assertTrue(self.scene.finished)
        self.assertIs(self.scene.result, BattleResult.VICTORY)

    def test_finished_battle_ignores_further_updates(self):
        self.scene.waves_cleared = True
        self.scene.update(0.0)
        warnings = list(self.scene.spawn_warnings)

        self.scene.update(VICTORY_SCREEN_DELAY_SECONDS)
        self.assertTrue(self.scene.finished)
        self.scene.update(1.0)

        self.assertEqual(self.scene.spawn_warnings, warnings)

    def test_enter_after_the_result_requests_leaving(self):
        self.scene.waves_cleared = True
        self.scene.update(0.0)
        self.scene.update(VICTORY_SCREEN_DELAY_SECONDS)

        self.scene.key_down("space")

        self.assertTrue(self.scene.exit_requested)

    def test_player_defeat_during_victory_delay_does_not_override_victory(self):
        self.scene.waves_cleared = True
        self.scene.update(0.0)
        self.scene.player.hp = 0

        self.scene.update(VICTORY_SCREEN_DELAY_SECONDS)

        self.assertTrue(self.scene.finished)
        self.assertIs(self.scene.result, BattleResult.VICTORY)

    def test_victory_waits_for_last_enemy_death_animation_then_0_3_seconds(self):
        enemy = BasicEnemy(
            self.scene.player.x + 100,
            self.scene.player.y,
            player=self.scene.player,
            animation_sheet=AnimationSheetStub(),
            revive_random_source=ReviveRandomStub([1.0]),
        )
        enemy.take_damage(enemy.hp)
        game_world.add_object(enemy, depth=1)
        self.scene.waves_cleared = True

        self.scene.update(BASIC_DIE_SECONDS / 2)

        self.assertTrue(enemy.is_die_animating)
        self.assertFalse(self.scene.finished)

        self.scene.update(BASIC_DIE_SECONDS / 2)

        self.assertFalse(self.scene.finished)
        self.assertIsNone(self.scene.result)

        self.scene.update(VICTORY_SCREEN_DELAY_SECONDS - 0.01)
        self.assertFalse(self.scene.finished)

        self.scene.update(0.01)

        self.assertTrue(self.scene.finished)
        self.assertIs(self.scene.result, BattleResult.VICTORY)

    def test_reset_map_clears_pause_and_result_state(self):
        self.scene.paused = True
        self.scene.finished = True
        self.scene.result = BattleResult.QUIT
        self.scene.exit_requested = True
        self.scene.victory_screen_delay_remaining = 0.1

        self.scene.reset_map()

        self.assertFalse(self.scene.paused)
        self.assertFalse(self.scene.finished)
        self.assertIsNone(self.scene.result)
        self.assertFalse(self.scene.exit_requested)
        self.assertIsNone(self.scene.victory_screen_delay_remaining)


class BattleSceneHpTrailTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)

    def tearDown(self):
        game_world.clear()

    def test_player_hp_trail_lingers_after_damage(self):
        max_hp = self.scene.player.max_hp
        self.scene.player.take_damage(20)

        self.scene.update(0.1)

        self.assertEqual(self.scene.player.hp, max_hp - 20)
        self.assertEqual(self.scene.player.hp_trail.value, max_hp)

    def test_enemy_damage_plays_damage_sound_once_per_successful_hit(self):
        audio = RecordingAudio()
        scene = make_scene(total_waves=1, spawn_rate=1000, audio=audio)
        audio.events.clear()
        player = scene.player
        enemy = scene.spawn_enemy(
            EnemyType.BASIC,
            player.x + 1,
            player.y,
        )

        enemy._apply_melee_damage()
        enemy._apply_melee_damage()

        self.assertEqual(
            audio.events,
            [("play_sound", DAMAGE_SOUND_FILE)],
        )

        player._invulnerability_remaining = 0.0
        enemy._apply_melee_damage()

        self.assertEqual(
            audio.events,
            [
                ("play_sound", DAMAGE_SOUND_FILE),
                ("play_sound", DAMAGE_SOUND_FILE),
            ],
        )
        scene.close()

    def test_enemy_hp_trail_lingers_after_damage(self):
        enemy = self.scene.spawn_enemy(
            EnemyType.BASIC,
            WORLD_WIDTH / 2,
            WORLD_HEIGHT / 2,
        )
        enemy.take_damage(15)

        self.scene.update(0.1)

        self.assertEqual(enemy.hp, 15)
        self.assertEqual(enemy.hp_trail.value, enemy.max_hp)


class BattleSceneDebugTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)

    def tearDown(self):
        game_world.clear()

    def test_debug_mode_enables_infinite_ammo_and_disables_heat(self):
        gun = self.scene.gun
        temperature = gun.temperature

        self.scene.key_down("f1")

        self.assertTrue(self.scene.debug_mode)
        self.assertTrue(gun.infinite_ammo)
        self.assertFalse(gun.heat_enabled)
        self.assertTrue(gun.try_fire())
        self.assertEqual(gun.temperature, temperature)

    def test_leaving_debug_mode_restores_heat(self):
        self.scene.key_down("f1")
        self.scene.key_up("f1")

        self.scene.key_down("f1")

        self.assertFalse(self.scene.debug_mode)
        self.assertFalse(self.scene.gun.infinite_ammo)
        self.assertTrue(self.scene.gun.heat_enabled)

    def test_reset_map_keeps_heat_disabled_in_debug_mode(self):
        self.scene.key_down("f1")

        self.scene.reset_map()

        self.assertTrue(self.scene.debug_mode)
        self.assertTrue(self.scene.gun.infinite_ammo)
        self.assertFalse(self.scene.gun.heat_enabled)

    def test_debug_menu_has_add_coins_item(self):
        self.assertIn(("add_coins", "+10000 Coins"), battle_scene.DEBUG_MENU_ITEMS)

    def test_debug_menu_click_adds_ten_thousand_coins(self):
        self.scene.key_down("f1")
        self.scene.coins = 3
        index = [
            action for action, _ in battle_scene.DEBUG_MENU_ITEMS
        ].index("add_coins")
        left, top, right, bottom = self.scene._debug_button_bounds(index)

        self.scene.mouse_down("left", (left + right) / 2, (top + bottom) / 2)

        self.assertEqual(self.scene.coins, 10003)

    def test_debug_menu_draws_add_coins_label(self):
        self.scene.debug_mode = True

        with mock.patch.object(self.scene.debug_font, "draw") as draw:
            self.scene._draw_debug_menu(lambda *args: None)

        labels = [call.args[2] for call in draw.call_args_list]
        self.assertIn("+10000 Coins", labels)

    def test_debug_menu_has_explosion_radii_item(self):
        self.assertIn(
            ("toggle_explosion_radii", "Explosion Radii: OFF"),
            battle_scene.DEBUG_MENU_ITEMS,
        )

    def test_explosion_radii_label_shows_current_toggle_state(self):
        self.scene.show_explosion_radii = True

        labels = [label for _, label in self.scene._debug_menu_items()]

        self.assertIn("Explosion Radii: ON", labels)

    def test_debug_menu_click_toggles_explosion_radii(self):
        self.scene.key_down("f1")
        index = [
            action for action, _ in battle_scene.DEBUG_MENU_ITEMS
        ].index("toggle_explosion_radii")
        left, top, right, bottom = self.scene._debug_button_bounds(index)

        self.scene.mouse_down("left", (left + right) / 2, (top + bottom) / 2)

        self.assertTrue(self.scene.show_explosion_radii)

    def test_reset_map_turns_explosion_radii_off(self):
        self.scene.show_explosion_radii = True

        self.scene.reset_map()

        self.assertFalse(self.scene.show_explosion_radii)

    def test_explosion_radii_are_drawn_for_explosive_enemies(self):
        enemy = ExplosiveEnemy(0.0, 0.0)
        enemy._screen_position = (500.0, 600.0)
        game_world.add_object(enemy)
        circles = []
        self.scene.enemy_draw_circle = lambda *args: circles.append(args)
        self.scene.show_explosion_radii = True

        self.scene._draw_enemy_debug_circles()

        explosion_circles = [
            circle
            for circle in circles
            if circle[2]
            in (
                ExplosiveEnemy.PLAYER_ATTACK_RADIUS,
                ExplosiveEnemy.DEATH_EXPLOSION_RADIUS,
            )
        ]
        self.assertEqual(
            [circle[2] for circle in explosion_circles],
            [
                ExplosiveEnemy.PLAYER_ATTACK_RADIUS,
                ExplosiveEnemy.DEATH_EXPLOSION_RADIUS,
            ],
        )
        self.assertEqual(
            [circle[3:7] for circle in explosion_circles],
            [
                battle_scene.DEBUG_PLAYER_EXPLOSION_COLOR,
                battle_scene.DEBUG_DEATH_EXPLOSION_COLOR,
            ],
        )
        for circle in explosion_circles:
            self.assertEqual(circle[0:2], (500.0, 600.0))

    def test_explosion_radii_are_not_drawn_for_other_enemies(self):
        enemy = BasicEnemy(0.0, 0.0)
        enemy._screen_position = (500.0, 600.0)
        game_world.add_object(enemy)
        circles = []
        self.scene.enemy_draw_circle = lambda *args: circles.append(args)
        self.scene.show_explosion_radii = True

        self.scene._draw_enemy_debug_circles()

        self.assertEqual(circles, [])

    def test_hitbox_circle_uses_the_small_enemy_hitbox_radius(self):
        for enemy_class in (BasicEnemy, ExplosiveEnemy):
            with self.subTest(enemy_class=enemy_class.__name__):
                game_world.clear()
                enemy = enemy_class(0.0, 0.0)
                enemy._screen_position = (500.0, 600.0)
                game_world.add_object(enemy)
                circles = []
                self.scene.enemy_draw_circle = lambda *args: circles.append(args)
                self.scene.show_hitboxes = True

                self.scene._draw_enemy_debug_circles()

                enemy_circles = [
                    circle for circle in circles if circle[0:2] == (500.0, 600.0)
                ]
                self.assertEqual([circle[2] for circle in enemy_circles], [40])
                self.assertEqual(enemy_circles[0][3:7], (0, 0, 255, 255))


class BattleSceneAimCursorTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)
        self.rectangles = []

    def tearDown(self):
        game_world.clear()

    def _draw_cursor(self):
        self.scene._draw_aim_cursor(
            lambda x1, y1, x2, y2, *args: self.rectangles.append((x1, y1, x2, y2))
        )
        return self.rectangles

    def test_cursor_position_follows_the_mouse(self):
        self.scene.mouse_move(300.0, 200.0)

        cursor_x, cursor_y = self.scene.aim_cursor_position

        self.assertEqual(cursor_x, 300.0)
        self.assertEqual(cursor_y, SCREEN_HEIGHT - 200.0)

    def test_aim_cursor_is_hidden_while_paused_or_finished(self):
        self.assertTrue(self.scene.shows_aim_cursor)

        self.scene.paused = True
        self.assertFalse(self.scene.shows_aim_cursor)

        self.scene.paused = False
        self.scene.finished = True
        self.assertFalse(self.scene.shows_aim_cursor)

    def test_system_cursor_shows_while_paused_or_finished(self):
        self.assertFalse(self.scene.shows_system_cursor)

        self.scene.paused = True
        self.assertTrue(self.scene.shows_system_cursor)

        self.scene.paused = False
        self.scene.finished = True
        self.assertTrue(self.scene.shows_system_cursor)

    def test_system_cursor_shows_over_the_debug_menu(self):
        self.scene.debug_mode = True
        self.scene.mouse_move(battle_scene.DEBUG_MENU_LEFT + 50, 30)

        self.assertTrue(self.scene.shows_system_cursor)

        self.scene.mouse_move(100, 100)

        self.assertFalse(self.scene.shows_system_cursor)

    def test_cursor_is_drawn_as_four_segments_and_a_center_dot(self):
        self.scene.mouse_move(300.0, 200.0)

        rectangles = self._draw_cursor()

        self.assertEqual(len(rectangles), 5)

    def test_cursor_segments_are_centered_on_the_cursor(self):
        self.scene.mouse_move(300.0, 200.0)

        rectangles = self._draw_cursor()

        for x1, y1, x2, y2 in rectangles:
            center_x = (x1 + x2) / 2.0
            center_y = (y1 + y2) / 2.0
            if abs(center_x - 300.0) < 1e-9 and abs(center_y - 300.0) < 1e-9:
                continue
            self.assertTrue(
                abs(center_x - 300.0) <= AIM_CURSOR_RADIUS + 1e-9
                or abs(center_y - 300.0) <= AIM_CURSOR_RADIUS + 1e-9,
                "조준점 선분은 커서를 중심으로 대칭이어야 한다",
            )

    def test_cursor_moves_with_the_mouse(self):
        self.scene.mouse_move(300.0, 200.0)
        first = self._draw_cursor()
        first_center = (
            (first[0][0] + first[0][2]) / 2.0,
            (first[0][1] + first[0][3]) / 2.0,
        )

        self.rectangles = []
        self.scene.mouse_move(500.0, 300.0)
        second = self._draw_cursor()
        second_center = (
            (second[0][0] + second[0][2]) / 2.0,
            (second[0][1] + second[0][3]) / 2.0,
        )

        self.assertNotEqual(first_center, second_center)
        self.assertAlmostEqual(second_center[0] - first_center[0], 200.0)
        self.assertAlmostEqual(second_center[1] - first_center[1], -100.0)

    def test_cursor_is_drawn_with_the_scene(self):
        self.scene.mouse_move(300.0, 200.0)
        self.scene.player.image = FakeImage()

        with mock.patch.object(hud, "_measure_text_width", return_value=60):
            self.scene.draw(
                lambda x1, y1, x2, y2, *args: self.rectangles.append((x1, y1, x2, y2))
            )

        self.assertTrue(self.rectangles)


class BattleSceneBackgroundTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)
        self.scene.background = RecordingBackground()
        self.scene.player.image = FakeImage()

    def tearDown(self):
        game_world.clear()

    def _draw_scene(self):
        with mock.patch.object(hud, "_measure_text_width", return_value=60):
            self.scene.draw(lambda *args: None)

    def test_background_is_drawn_once_for_the_whole_map(self):
        self._draw_scene()

        self.assertEqual(len(self.scene.background.draws), 1)

    def test_background_covers_the_entire_world(self):
        self._draw_scene()

        _, _, width, height = self.scene.background.draws[0]
        self.assertEqual(width, WORLD_WIDTH)
        self.assertEqual(height, WORLD_HEIGHT)

    def test_background_scrolls_with_the_camera(self):
        self.scene.camera.x = 300.0
        self.scene.camera.y = 200.0

        self._draw_scene()

        x, y, _, _ = self.scene.background.draws[0]
        self.assertEqual(x, WORLD_WIDTH / 2 - 300.0)
        self.assertEqual(y, WORLD_HEIGHT / 2 - 200.0)


class BattleSceneGunTintTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)
        self.scene.player.image = FakeImage()
        self.gun_image = FakeGunImage()
        self.scene.gun_image = self.gun_image

    def tearDown(self):
        game_world.clear()

    def _draw_scene(self):
        with mock.patch.object(hud, "_measure_text_width", return_value=60):
            self.scene.draw(lambda *args: None)

    def _draw_with_calls(self):
        calls = []
        with mock.patch.object(
            battle_scene.pico2d,
            "SDL_SetTextureColorMod",
            side_effect=lambda *args: calls.append(args),
        ):
            self._draw_scene()
        return calls

    def _drawn_gun_position(self, gun_id):
        image = FakeGunImage(texture=None)
        self.scene.gun_image = image
        self.scene.player.set_screen_position(500, 500)
        self.scene.player.aim_angle = 0.0
        self.scene.gun = Gun.from_gun_id(gun_id)
        self.scene._draw_gun()
        return image.composite_draws[-1][2:4]

    def test_draw_uses_the_image_for_the_current_gun_id(self):
        pistol_image = FakeGunImage(texture=None)
        rifle_image = FakeGunImage(texture=None)
        self.scene.gun_image = pistol_image
        self.scene.gun_images = {"rifle": rifle_image}
        self.scene.gun = Gun.from_gun_id("rifle", 0)

        self.scene._draw_gun()

        self.assertEqual(len(rifle_image.composite_draws), 1)
        self.assertEqual(pistol_image.composite_draws, [])

    def test_pistol_pivot_is_unchanged(self):
        self.assertEqual(
            battle_scene.GUN_PIVOT_Y_OFFSETS[DEFAULT_GUN_ID],
            0.0,
        )
        self.assertEqual(
            battle_scene.GUN_PIVOT_LEFT_OFFSETS[DEFAULT_GUN_ID],
            0.0,
        )

    def test_rifle_is_ten_pixels_lower_than_the_pistol(self):
        pistol_x, pistol_y = self._drawn_gun_position(DEFAULT_GUN_ID)
        rifle_x, rifle_y = self._drawn_gun_position(RIFLE_GUN_ID)

        self.assertAlmostEqual(pistol_x, rifle_x)
        self.assertAlmostEqual(pistol_y - rifle_y, 10.0)

    def test_machine_gun_pivot_is_lower_than_the_pistol(self):
        _, pistol_y = self._drawn_gun_position(DEFAULT_GUN_ID)
        _, machine_gun_y = self._drawn_gun_position(MACHINE_GUN_GUN_ID)

        self.assertAlmostEqual(
            pistol_y - machine_gun_y,
            battle_scene.GUN_PIVOT_Y_OFFSETS[MACHINE_GUN_GUN_ID],
        )

    def test_machine_gun_horizontal_pivot_is_unchanged(self):
        pistol_x, _ = self._drawn_gun_position(DEFAULT_GUN_ID)
        machine_gun_x, _ = self._drawn_gun_position(MACHINE_GUN_GUN_ID)

        self.assertAlmostEqual(pistol_x, machine_gun_x)

    def test_overheated_gun_is_rendered_blue(self):
        self.scene.gun.overheated = True
        self.scene.gun.temperature = self.scene.gun.temperature_limit

        calls = self._draw_with_calls()

        self.assertEqual(
            calls,
            [
                ("gun-texture", *battle_scene.GUN_OVERHEAT_TINT),
                ("gun-texture", 255, 255, 255),
            ],
        )
        self.assertEqual(len(self.gun_image.composite_draws), 1)

    def test_gun_below_the_heat_range_is_rendered_white(self):
        self.scene.gun.overheated = False
        self.scene.gun.temperature = (
            self.scene.gun.temperature_limit
            * battle_scene.GUN_HEAT_TINT_START_RATIO
            - 10
        )

        calls = self._draw_with_calls()

        self.assertEqual(calls[0], ("gun-texture", 255, 255, 255))

    def test_gun_is_white_at_the_start_of_the_heat_range(self):
        self.scene.gun.overheated = False
        self.scene.gun.temperature = (
            self.scene.gun.temperature_limit
            * battle_scene.GUN_HEAT_TINT_START_RATIO
        )

        calls = self._draw_with_calls()

        self.assertEqual(calls[0], ("gun-texture", 255, 255, 255))

    def test_gun_reddens_gradually_as_the_temperature_rises(self):
        colors = []
        for ratio in (0.5, 0.625, 0.75, 0.875, 0.99):
            self.scene.gun.overheated = False
            self.scene.gun.temperature = self.scene.gun.temperature_limit * ratio
            colors.append(self.scene._gun_tint_color())

        self.assertEqual(colors[0], (255, 255, 255))
        for color in colors:
            self.assertEqual(color[0], 255)
        greens = [color[1] for color in colors]
        blues = [color[2] for color in colors]
        self.assertEqual(greens, sorted(greens, reverse=True))
        self.assertEqual(blues, sorted(blues, reverse=True))
        self.assertGreater(greens[0], greens[-1])
        self.assertLess(greens[-1], 100)

    def test_gun_at_the_limit_uses_the_full_red_tint(self):
        self.scene.gun.overheated = False
        self.scene.gun.temperature = self.scene.gun.temperature_limit

        self.assertEqual(
            self.scene._gun_tint_color(),
            battle_scene.GUN_HEAT_TINT_COLOR,
        )

    def test_heat_tint_starts_at_half_of_each_gun_limit(self):
        gun = Gun.from_gun_id(MACHINE_GUN_GUN_ID)
        self.scene.gun = gun
        half_limit = gun.temperature_limit / 2

        gun.overheated = False
        gun.temperature = half_limit - 1
        self.assertEqual(self.scene._gun_tint_color(), battle_scene.GUN_WHITE_TINT)

        gun.temperature = half_limit
        self.assertEqual(self.scene._gun_tint_color(), battle_scene.GUN_WHITE_TINT)

        gun.temperature = half_limit + 1
        self.assertNotEqual(
            self.scene._gun_tint_color(),
            battle_scene.GUN_WHITE_TINT,
        )

    def test_overheat_switches_the_tint_to_blue(self):
        self.scene.gun.overheated = False
        self.scene.gun.temperature = self.scene.gun.temperature_limit - 1
        self.assertNotEqual(
            self.scene._gun_tint_color(),
            battle_scene.GUN_OVERHEAT_TINT,
        )

        self.scene.gun.overheated = True

        self.assertEqual(
            self.scene._gun_tint_color(),
            battle_scene.GUN_OVERHEAT_TINT,
        )

    def test_hot_gun_tint_is_restored_after_drawing(self):
        self.scene.gun.overheated = False
        self.scene.gun.temperature = self.scene.gun.temperature_limit - 1

        calls = self._draw_with_calls()

        self.assertNotEqual(calls[0], ("gun-texture", 255, 255, 255))
        self.assertEqual(calls[-1], ("gun-texture", 255, 255, 255))

    def test_tint_is_restored_even_if_drawing_fails(self):
        self.scene.gun.overheated = False
        self.scene.gun.temperature = self.scene.gun.temperature_limit - 1
        self.gun_image.composite_draw = mock.Mock(side_effect=RuntimeError("boom"))
        calls = []

        with mock.patch.object(
            battle_scene.pico2d,
            "SDL_SetTextureColorMod",
            side_effect=lambda *args: calls.append(args),
        ):
            with self.assertRaises(RuntimeError):
                self._draw_scene()

        self.assertEqual(calls[-1], ("gun-texture", 255, 255, 255))

    def test_gun_without_texture_draws_without_tinting(self):
        self.scene.gun.overheated = True
        textureless = FakeGunImage(texture=None)
        self.scene.gun_image = textureless

        with mock.patch.object(
            battle_scene.pico2d,
            "SDL_SetTextureColorMod",
        ) as set_color_mod:
            self._draw_scene()

        set_color_mod.assert_not_called()
        self.assertEqual(len(textureless.composite_draws), 1)


class BattleSceneGunRecoilTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)
        self.scene.gun_image = FakeGunImage()
        self.scene.player.image = FakeImage()

    def tearDown(self):
        game_world.clear()

    def _aim_right_and_fire(self):
        self.scene.mouse_screen_x = SCREEN_WIDTH / 2 + 100
        self.scene.mouse_screen_y = SCREEN_HEIGHT / 2
        self.scene.mouse_down("left")
        self.scene.update(0.0)

    def test_firing_starts_the_recoil_animation(self):
        self.assertEqual(self.scene.gun_recoil_remaining, 0.0)

        self._aim_right_and_fire()

        self.assertEqual(
            self.scene.gun_recoil_remaining,
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS,
        )

    def test_recoil_offset_shrinks_as_the_timer_runs_out(self):
        self.scene.gun_recoil_remaining = (
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS
        )
        self.assertAlmostEqual(
            self.scene._gun_recoil_offset(),
            battle_scene.GUN_RECOIL_DISTANCE,
        )

        self.scene._update_gun_recoil(
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS / 2
        )

        self.assertAlmostEqual(
            self.scene.gun_recoil_remaining,
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS / 2,
        )
        self.assertAlmostEqual(
            self.scene._gun_recoil_offset(),
            battle_scene.GUN_RECOIL_DISTANCE * 0.25,
        )

    def test_recoil_returns_to_rest_after_the_recovery_time(self):
        self.scene.gun_recoil_remaining = (
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS
        )

        self.scene._update_gun_recoil(
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS
        )

        self.assertEqual(self.scene.gun_recoil_remaining, 0.0)
        self.assertEqual(self.scene._gun_recoil_offset(), 0.0)

    def test_recoil_timer_does_not_go_negative(self):
        self.scene.gun_recoil_remaining = (
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS
        )

        self.scene._update_gun_recoil(
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS * 2
        )

        self.assertEqual(self.scene.gun_recoil_remaining, 0.0)

    def test_gun_has_no_recoil_offset_before_firing(self):
        self.assertEqual(self.scene._gun_recoil_offset(), 0.0)

    def test_recoil_pushes_the_gun_away_from_the_muzzle(self):
        self.scene.gun_image = FakeGunImage(texture=None)
        self.scene.player.set_screen_position(500, 500)
        self.scene.player.aim_angle = 0.0
        self.scene._draw_gun()
        rest_x, rest_y = self.scene.gun_image.composite_draws[-1][2:4]

        self.scene.gun_recoil_remaining = (
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS
        )
        self.scene._draw_gun()
        recoil_x, recoil_y = self.scene.gun_image.composite_draws[-1][2:4]

        self.assertAlmostEqual(
            rest_x - recoil_x,
            battle_scene.GUN_RECOIL_DISTANCE,
        )
        self.assertAlmostEqual(recoil_y, rest_y)

    def test_recoil_pushes_the_gun_backwards_for_any_aim_direction(self):
        self.scene.gun_image = FakeGunImage(texture=None)
        self.scene.player.set_screen_position(500, 500)
        self.scene.player.aim_angle = math.pi / 2
        self.scene._draw_gun()
        rest_x, rest_y = self.scene.gun_image.composite_draws[-1][2:4]

        self.scene.gun_recoil_remaining = (
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS
        )
        self.scene._draw_gun()
        recoil_x, recoil_y = self.scene.gun_image.composite_draws[-1][2:4]

        self.assertAlmostEqual(recoil_x, rest_x)
        self.assertAlmostEqual(
            rest_y - recoil_y,
            battle_scene.GUN_RECOIL_DISTANCE,
        )

    def test_reset_map_clears_the_recoil(self):
        self.scene.gun_recoil_remaining = (
            battle_scene.GUN_RECOIL_RECOVERY_SECONDS
        )

        self.scene.reset_map()

        self.assertEqual(self.scene.gun_recoil_remaining, 0.0)


class BattleSceneRecordTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)

    def tearDown(self):
        game_world.clear()

    def test_elapsed_time_accumulates_while_active(self):
        self.scene.update(0.1)

        self.scene.update(0.2)

        self.assertAlmostEqual(self.scene.elapsed_time, 0.3)

    def test_pausing_stops_the_clock(self):
        self.scene.update(0.1)

        self.scene.key_down("escape")
        self.scene.update(5.0)

        self.assertAlmostEqual(self.scene.elapsed_time, 0.1)

    def test_victory_records_the_clear_time(self):
        self.scene.waves_cleared = True
        self.scene.clear_time = 0.25

        self.scene.update(0.0)
        self.scene.update(VICTORY_SCREEN_DELAY_SECONDS)

        self.assertIs(self.scene.result, BattleResult.VICTORY)
        self.assertAlmostEqual(self.scene.clear_time, 0.25)

    def test_defeat_does_not_record_a_clear_time(self):
        self.scene.update(0.1)
        self.scene.player.hp = 0

        self.scene.update(0.2)
        self.assertIsNone(self.scene.result)

        self.scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS + PLAYER_DIE_ANIMATION_SECONDS)
        self.assertIsNone(self.scene.result)

        self.scene.update(PLAYER_DIE_HOLD_SECONDS)

        self.assertIs(self.scene.result, BattleResult.DEFEAT)
        self.assertIsNone(self.scene.clear_time)
        self.assertAlmostEqual(
            self.scene.elapsed_time,
            0.1 + 0.2 + PLAYER_DEFEAT_DELAY_SECONDS,
        )

    def test_quitting_keeps_the_reached_wave(self):
        self.scene.reached_wave = 4

        self.scene.key_down("escape")
        self.scene.key_down("s")
        self.scene.key_up("s")
        self.scene.key_down("s")
        self.scene.key_up("s")
        self.scene.key_down("space")

        self.assertIs(self.scene.result, BattleResult.QUIT)
        self.assertEqual(self.scene.reached_wave, 4)
        self.assertIsNone(self.scene.clear_time)

    def test_reset_map_clears_record_values(self):
        self.scene.elapsed_time = 30.0
        self.scene.reached_wave = 9
        self.scene.clear_time = 30.0

        self.scene.reset_map()

        self.assertEqual(self.scene.elapsed_time, 0.0)
        self.assertEqual(self.scene.reached_wave, 1)
        self.assertIsNone(self.scene.clear_time)

    def test_development_settings_configure_the_wave_director(self):
        scene = BattleScene(
            Player(WORLD_WIDTH / 2, WORLD_HEIGHT / 2),
            Gun(),
            FakeBackground(),
            hud_font=FakeFont(),
            enemy_images={enemy_type: FakeImage() for enemy_type in EnemyType},
            enemy_draw_rectangle=lambda *args: None,
            enemy_draw_circle=lambda *args: None,
            random_source=random.Random(0),
            total_waves=2,
            wave_spawn_rate=500,
        )

        self.assertEqual(scene.wave_director.total_waves, 2)
        self.assertEqual(scene.wave_director.spawn_rate, 500)

        scene.reset_map()

        self.assertEqual(scene.wave_director.total_waves, 2)
        self.assertEqual(scene.wave_director.spawn_rate, 500)


class RecordingWorldObject:
    def __init__(self, order, name="overlay"):
        self.x = 0.0
        self.y = 0.0
        self.radius = 10.0
        self.order = order
        self.name = name

    def update(self, delta_time):
        pass

    def draw(self):
        self.order.append(self.name)


class BattleSceneDeathInputTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)
        self.scene.player.hp = 0
        self.scene.update(0.0)
        self.assertTrue(self.scene._death_input_blocked)

    def tearDown(self):
        game_world.clear()

    def test_every_keyboard_input_is_blocked_during_the_death_animation(self):
        scene = self.scene
        scene.keys.add("w")
        original_mode = scene.gun.fire_mode
        original_paused = scene.paused
        original_debug_mode = scene.debug_mode

        for key in ("escape", "f1", "e", "r", "space", "w"):
            scene.key_down(key)
        scene.key_up("w")

        self.assertIn("w", scene.keys)
        self.assertEqual(scene.gun.fire_mode, original_mode)
        self.assertEqual(scene.paused, original_paused)
        self.assertEqual(scene.debug_mode, original_debug_mode)
        self.assertFalse(scene.settings_requested)
        self.assertFalse(scene.exit_requested)

    def test_every_mouse_input_is_blocked_during_the_death_animation(self):
        scene = self.scene
        original_position = (scene.mouse_screen_x, scene.mouse_screen_y)

        scene.mouse_move(123, 456)
        scene.mouse_down("left", 200, 300)
        scene.mouse_up("left")

        self.assertEqual(
            (scene.mouse_screen_x, scene.mouse_screen_y),
            original_position,
        )
        self.assertFalse(scene.mouse_held)
        self.assertFalse(scene._mouse_pressed)

    def test_held_input_is_cleared_when_the_death_animation_starts(self):
        scene = make_scene(total_waves=1, spawn_rate=1000)
        scene.keys.update(("w", "d"))
        scene.mouse_held = True
        scene._mouse_pressed = True

        scene.player.hp = 0
        scene.update(0.0)

        self.assertEqual(scene.keys, set())
        self.assertFalse(scene.mouse_held)
        self.assertFalse(scene._mouse_pressed)

    def test_input_stays_blocked_until_the_final_hold_ends(self):
        while not self.scene.player.is_ready_for_defeat:
            self.assertTrue(self.scene._death_input_blocked)
            self.scene.update(1.0 / 60.0)

        self.assertTrue(self.scene.finished)
        self.assertFalse(self.scene._death_input_blocked)

    def test_result_screen_accepts_space_after_the_death_animation(self):
        self.scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS)
        self.scene.update(PLAYER_DIE_ANIMATION_SECONDS)
        self.scene.update(PLAYER_DIE_HOLD_SECONDS)
        self.assertTrue(self.scene.finished)

        self.scene.key_down("space")

        self.assertTrue(self.scene.exit_requested)


class BattleSceneDeathRenderTests(unittest.TestCase):
    def setUp(self):
        self.scene = make_scene(total_waves=1, spawn_rate=1000)
        self.scene.player.image = FakeImage()
        self.order = []

    def tearDown(self):
        game_world.clear()
        # 이 테스트에서 만든 depth 2 레이어를 정리해 world 기본 구조를 유지한다.
        del game_world.world[2:]

    def _draw_scene(self):
        with mock.patch.object(hud, "_measure_text_width", return_value=60):
            self.scene.draw(lambda *args: None)

    def test_death_zooms_the_whole_camera_not_just_the_player_sprite(self):
        self.scene.player.hp = 0
        self.scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS / 2)

        self._draw_scene()

        self.assertAlmostEqual(self.scene.camera.zoom, 1.5)
        focus_x, focus_y = self.scene.camera.zoom_focus
        self.assertAlmostEqual(focus_x, self.scene.player.x - self.scene.camera.x)
        self.assertAlmostEqual(focus_y, self.scene.player.y - self.scene.camera.y)
        _, _, width, height = self.scene.player.image.draws[-1]
        self.assertAlmostEqual(width, self.scene.player.radius * 2)
        self.assertAlmostEqual(height, self.scene.player.radius * 2)

    def test_death_camera_zoom_stays_at_full_scale_after_the_intro(self):
        self.scene.player.hp = 0
        self.scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS + PLAYER_DIE_ANIMATION_SECONDS)

        self._draw_scene()

        self.assertAlmostEqual(self.scene.camera.zoom, PLAYER_DIE_ZOOM_SCALE)

    def test_player_screen_position_tracks_the_zoom_offset_while_dying(self):
        self.scene.player.hp = 0
        self.scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS / 2)

        self._draw_scene()

        expected = self.scene.camera.world_to_screen(
            self.scene.player.x,
            self.scene.player.y,
        )
        screen_x, screen_y = self.scene.player.screen_position
        self.assertAlmostEqual(screen_x, expected[0])
        self.assertAlmostEqual(screen_y, expected[1])
        # pico2d 논리 y를 SDL 물리 y로 바꾸면 (H - y) * zoom 이며,
        # 줌 전과 같은 화면 자리(중앙)에 있어야 한다.
        self.assertAlmostEqual(screen_x * self.scene.camera.zoom, SCREEN_WIDTH / 2)
        self.assertAlmostEqual(
            (SCREEN_HEIGHT - screen_y) * self.scene.camera.zoom,
            SCREEN_HEIGHT / 2,
        )

    def test_player_world_position_does_not_change_while_dying(self):
        self.scene.player.hp = 0
        original_x, original_y = self.scene.player.x, self.scene.player.y

        self.scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS)
        self.scene.update(PLAYER_DIE_ANIMATION_SECONDS)
        self.scene.update(PLAYER_DIE_HOLD_SECONDS)

        self.assertAlmostEqual(self.scene.player.x, original_x)
        self.assertAlmostEqual(self.scene.player.y, original_y)

    def test_reset_map_restores_the_camera_zoom(self):
        self.scene.player.hp = 0
        self.scene.update(PLAYER_DIE_INTRO_HOLD_SECONDS)

        self.scene.reset_map()

        self.assertAlmostEqual(self.scene.camera.zoom, 1.0)

    def test_death_player_is_drawn_once_above_other_world_objects(self):
        overlay = RecordingWorldObject(self.order)
        game_world.add_object(overlay, depth=2)
        self.scene.player.hp = 0
        self.scene.update(0.0)
        self.scene.player.draw = mock.Mock(
            side_effect=lambda **kwargs: self.order.append("player")
        )

        self._draw_scene()

        self.assertEqual(self.order.count("player"), 1)
        self.assertEqual(self.order.count("overlay"), 1)
        self.assertGreater(self.order.index("player"), self.order.index("overlay"))

    def test_player_is_visible_while_the_death_intro_is_blinking_off(self):
        self.scene.player.hp = 0
        self.scene.update(0.1)

        self._draw_scene()

        self.assertEqual(len(self.scene.player.image.draws), 1)


if __name__ == "__main__":
    unittest.main()
