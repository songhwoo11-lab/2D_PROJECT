import unittest

from audio import FIRE_MODE_SWITCH_SOUND_FILE, PISTOL_SHOT_SOUND_FILE
import game_world
from enemy import EnemyType
from game_config import SCREEN_HEIGHT, SCREEN_WIDTH, WORLD_HEIGHT, WORLD_WIDTH
from player import Player
from tutorial_scene import TutorialScene
from weapon import Gun


class FakeBackground:
    def draw(self, *args):
        pass


class FakeImage:
    def __init__(self):
        self.composite_draws = []

    def draw(self, *args):
        pass

    def composite_draw(self, *args):
        self.composite_draws.append(args)


class FakeFont:
    def draw(self, *args):
        pass


class RecordingAudio:
    def __init__(self):
        self.events = []

    def play_sound(self, name, target_duration=None):
        self.events.append(("play_sound", name, target_duration))


class TutorialSceneTests(unittest.TestCase):
    def setUp(self):
        self.target_image = FakeImage()
        self.scene = TutorialScene(
            Player(WORLD_WIDTH / 2, WORLD_HEIGHT / 2),
            Gun(),
            FakeBackground(),
            hud_font=FakeFont(),
            bullet_image=FakeImage(),
            enemy_images={EnemyType.BASIC: self.target_image},
            enemy_draw_rectangle=lambda *args: None,
        )

    def tearDown(self):
        self.scene.close()

    def test_tutorial_requires_move_hit_reload_and_fire_mode_change(self):
        self.scene.key_down("d")
        self.scene.update(0.5)
        self.scene.key_up("d")
        self.assertEqual(self.scene.tutorial_step, 1)

        target_screen_x, target_screen_y = self.scene.camera.world_to_screen(
            self.scene.target.x,
            self.scene.target.y,
        )
        self.scene.mouse_move(
            target_screen_x,
            SCREEN_HEIGHT - target_screen_y,
        )
        self.scene.mouse_down("left")
        self.scene.update(0.0)
        self.scene.mouse_up("left")
        target_hp = self.scene.target.hp
        for _ in range(30):
            self.scene.update(0.03)
            if self.scene.target.hp < target_hp:
                break

        self.assertLess(self.scene.target.hp, target_hp)
        self.assertEqual(self.scene.tutorial_step, 2)

        self.scene.gun.magazine_ammo = 0
        self.scene.key_down("r")
        self.assertTrue(self.scene.gun.reloading)
        self.scene.update(self.scene.gun.reload_seconds)
        self.assertFalse(self.scene.gun.reloading)
        self.assertEqual(self.scene.tutorial_step, 3)

        self.scene.key_down("e")
        self.assertEqual(self.scene.tutorial_step, 4)

    def test_escape_requests_return_to_title(self):
        self.scene.key_down("escape")

        self.assertTrue(self.scene.exit_requested)

    def test_empty_magazine_does_not_reload_without_r_key(self):
        self.scene.gun.magazine_ammo = 0

        self.scene.mouse_down("left")
        self.scene.update(0.0)

        self.assertFalse(self.scene.gun.reloading)
        self.assertEqual(self.scene.gun.magazine_ammo, 0)

    def test_tutorial_plays_shot_effect_without_battle_music(self):
        audio = RecordingAudio()
        scene = TutorialScene(
            Player(WORLD_WIDTH / 2, WORLD_HEIGHT / 2),
            Gun(),
            FakeBackground(),
            audio=audio,
        )
        self.addCleanup(scene.close)

        scene.mouse_down("left")
        scene.update(0.0)
        scene.key_down("e")

        self.assertEqual(
            audio.events,
            [
                ("play_sound", PISTOL_SHOT_SOUND_FILE, None),
                ("play_sound", FIRE_MODE_SWITCH_SOUND_FILE, None),
            ],
        )

    def test_target_flips_to_face_player(self):
        self.scene.target.draw()
        self.assertEqual(self.target_image.composite_draws[-1][1], "h")

        self.scene.player.x = self.scene.target.x + 1
        self.scene.target.draw()
        self.assertEqual(self.target_image.composite_draws[-1][1], "")


if __name__ == "__main__":
    unittest.main()
