import unittest
from types import SimpleNamespace

from battle_scene import BattleScene
from enemy import EnemyType
from explosion import ExplosionTarget
from game_config import SCREEN_HEIGHT, SCREEN_WIDTH, WORLD_HEIGHT, WORLD_WIDTH
from pickup import MagazinePickup
from player import Player
from shot_result import HitResult
from weapon import Gun


class FakeBackground:
    def draw(self, *args):
        pass


class FakeImage:
    def draw(self, *args):
        pass


class BattleVisualEffectTests(unittest.TestCase):
    def setUp(self):
        self.scene = BattleScene(
            Player(WORLD_WIDTH / 2, WORLD_HEIGHT / 2),
            Gun(),
            FakeBackground(),
            bullet_image=FakeImage(),
            hud_font=FakeImage(),
            enemy_images={enemy_type: FakeImage() for enemy_type in EnemyType},
            enemy_draw_rectangle=lambda *args: None,
            enemy_draw_circle=lambda *args: None,
            total_waves=1,
            wave_spawn_rate=1000,
        )

    def tearDown(self):
        self.scene.close()

    def test_firing_creates_muzzle_flash_effects_with_gun_recoil(self):
        self.scene.start_countdown_remaining = 0.0
        self.scene.mouse_move(
            SCREEN_WIDTH / 2 + 100,
            SCREEN_HEIGHT / 2,
        )
        self.scene.mouse_down("left")

        self.scene.update(0.0)

        self.assertEqual(len(self.scene.visual_effects), 2)
        self.assertGreater(self.scene.gun_recoil_remaining, 0.0)

    def test_hit_and_explosion_each_create_visual_effects(self):
        target = SimpleNamespace(
            x=100,
            y=200,
            radius=48,
            hit_target=None,
        )
        self.scene._record_shot_feedback(
            [SimpleNamespace(hit_target=target, hit_result=HitResult.HIT)]
        )
        self.assertEqual(len(self.scene.visual_effects), 1)

        enemy = self.scene.spawn_enemy(
            EnemyType.EXPLOSIVE,
            self.scene.player.x + 1000,
            self.scene.player.y,
        )
        enemy._resolve_explosion(
            ExplosionTarget.PLAYER_ONLY,
            enemy.x,
            enemy.y,
        )
        self.assertEqual(len(self.scene.visual_effects), 3)

    def test_collecting_a_pickup_creates_a_short_effect(self):
        self.scene.gun.reserve_ammo = 0
        self.scene.pickups.append(
            MagazinePickup(
                self.scene.player.x,
                self.scene.player.y,
                1,
            )
        )

        self.scene._update_pickups(0.0)

        self.assertEqual(self.scene.pickups, [])
        self.assertEqual(len(self.scene.visual_effects), 1)


if __name__ == "__main__":
    unittest.main()
