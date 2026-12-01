import os
import tempfile
import unittest
from unittest.mock import Mock, call, patch

import game_app
from audio import (
    BATTLE_MUSIC_FILE,
    DEFAULT_VOLUME,
    LOBBY_MUSIC_FILE,
    LOBBY_TO_BATTLE_SOUND_FILE,
    MAX_VOLUME,
    MIN_VOLUME,
    SHOP_MUSIC_FILE,
    TITLE_MUSIC_FILE,
    VOLUME_STEP,
)
from audio_settings import read_audio_settings
from battle_record import BattleRecord
from battle_scene import BattleResult
from game_config import (
    DIFFICULTY_EASY,
    DIFFICULTY_HARD,
    HUD_FONT_SIZE,
    LOBBY_PLAYER_START_X,
    LOBBY_PLAYER_START_Y,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from game_state import GameState
from lobby_map import LOBBY_NODE_BY_KEY, LOBBY_START_KEY
from lobby_scene import PORTAL_ENTRY_SECONDS, gun_select_difficulty_button_rect
from game_app import (
    APP_TITLE,
    ASSET_DIRECTORY,
    BATTLE_ENTRY_LOADING_SECONDS,
    _disable_pico2d_fps_title,
    EXIT_DIALOG_BUTTON_BOTTOM,
    EXIT_DIALOG_BUTTON_HEIGHT,
    EXIT_DIALOG_BUTTON_TEXT_Y,
    EXIT_DIALOG_NO_RECT,
    EXIT_DIALOG_TEXT_COLOR,
    EXIT_DIALOG_TITLE,
    EXIT_DIALOG_TITLE_Y,
    EXIT_DIALOG_YES_RECT,
    GAME_START_LOADING_SECONDS,
    GameApp,
    LOADING_BACKGROUND_COLOR,
    TITLE_RETURN_LOADING_SECONDS,
    TUTORIAL_LOADING_SECONDS,
    LOADING_PORTAL_HEIGHT,
    LOADING_PORTAL_WIDTH,
    LOADING_TEXT,
    LOADING_TEXT_COLOR,
    VOLUME_SETTINGS_BACK_RECT,
    VOLUME_SETTINGS_BACK_TEXT,
    VOLUME_SETTINGS_LABEL_COLOR,
    VOLUME_SETTINGS_LABEL_Y,
    VOLUME_SETTINGS_MINUS_RECT,
    VOLUME_SETTINGS_MINUS_TEXT,
    VOLUME_SETTINGS_PLUS_RECT,
    VOLUME_SETTINGS_PLUS_TEXT,
    VOLUME_SETTINGS_SFX_LABEL_Y,
    VOLUME_SETTINGS_SFX_MINUS_RECT,
    VOLUME_SETTINGS_SFX_PLUS_RECT,
    VOLUME_SETTINGS_TITLE,
    VOLUME_SETTINGS_TITLE_Y,
)
from save_paths import audio_settings_path
from save_data import BestLog, SaveData, default_save_data
from save_io import SaveDataError, load_save_data, write_save_data
from shop import GUN_SHOP_ORDER
from shop_scene import (
    BUY_ACTION,
    UPGRADE_ACTION,
    button_rect as shop_button_rect,
    upgrade_confirm_rect,
)
from title_scene import (
    RESET_BUTTON_INDEX,
    RESET_COMPLETE_SECONDS,
    RESET_DIALOG_NO_RECT,
    RESET_DIALOG_YES_RECT,
    button_rect as title_button_rect,
)
from weapon import PISTOL, RIFLE


def make_app(save_root=None):
    app = GameApp(save_root=save_root)
    app.assets = {
        "lobby_background": None,
        "title_background": None,
        "title_logo": None,
        "battle_background": None,
        "player_image": None,
        "gun_image": None,
        "bullet_image": None,
        "arrow_image": None,
        "ammo_image": None,
        "health_image": None,
        "hud_font": None,
        "hit_feedback_font": None,
        "debug_font": None,
        "enemy_images": {},
        "draw_rectangle": None,
        "draw_circle": None,
    }
    return app


class GameAppStartupTests(unittest.TestCase):
    def test_initialize_shows_loading_before_loading_assets_and_creating_the_title(self):
        app = GameApp()
        manager = Mock()
        with patch.object(app, "draw_loading_screen") as draw_loading_screen, patch.object(
            app, "load_progress"
        ) as load_progress, patch.object(app, "load_assets") as load_assets, patch.object(
            app, "switch_scene"
        ) as switch_scene:
            manager.attach_mock(draw_loading_screen, "draw_loading_screen")
            manager.attach_mock(load_progress, "load_progress")
            manager.attach_mock(load_assets, "load_assets")
            manager.attach_mock(switch_scene, "switch_scene")
            app.initialize()

        self.assertEqual(
            manager.mock_calls,
            [
                call.draw_loading_screen(None),
                call.load_progress(),
                call.load_assets(),
                call.switch_scene("title"),
            ],
        )

    def test_draw_loading_screen_draws_loading_text_and_presents_the_canvas(self):
        app = GameApp()
        pico2d_module = Mock()
        with patch("game_app.draw_centered_text") as draw_text:
            app.draw_loading_screen(pico2d_module)

        pico2d_module.load_font.assert_called_once_with(
            str(ASSET_DIRECTORY / "font" / "MulmaruMono.ttf"),
            HUD_FONT_SIZE,
        )
        pico2d_module.clear_canvas.assert_called_once_with()
        pico2d_module.draw_rectangle.assert_called_once_with(
            0,
            0,
            SCREEN_WIDTH,
            SCREEN_HEIGHT,
            *LOADING_BACKGROUND_COLOR,
            True,
        )
        draw_text.assert_called_once_with(
            pico2d_module.load_font.return_value,
            SCREEN_HEIGHT / 2,
            LOADING_TEXT,
            LOADING_TEXT_COLOR,
        )
        pico2d_module.update_canvas.assert_called_once_with()

    def test_draw_loading_screen_draws_the_portal_image_in_the_center(self):
        app = GameApp()
        portal_image = Mock()
        app.assets["portal_image"] = portal_image
        pico2d_module = Mock()

        with patch("game_app.draw_centered_text"):
            app.draw_loading_screen(pico2d_module, present=False)

        portal_image.draw.assert_called_once_with(
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT / 2,
            LOADING_PORTAL_WIDTH,
            LOADING_PORTAL_HEIGHT,
        )
        pico2d_module.update_canvas.assert_not_called()

    def test_draw_loading_screen_can_hide_the_portal(self):
        app = GameApp()
        portal_image = Mock()
        app.assets["portal_image"] = portal_image
        pico2d_module = Mock()

        with patch("game_app.draw_centered_text"):
            app.draw_loading_screen(
                pico2d_module, present=False, show_portal=False
            )

        portal_image.draw.assert_not_called()
        pico2d_module.draw_rectangle.assert_called_once()

    def test_run_initializes_the_game_before_entering_the_main_loop(self):
        app = GameApp()
        app.running = False
        with patch("game_app.pico2d.open_canvas"), patch("game_app.pico2d.close_canvas"), patch(
            "game_app.pico2d.show_cursor"
        ), patch.object(app, "_configure_window") as configure_window, patch.object(
            app, "initialize"
        ) as initialize, patch.object(app, "save_progress"):
            app.run()

        configure_window.assert_called_once_with(game_app.pico2d)
        initialize.assert_called_once()

    def test_configure_window_sets_title_and_gun_icon(self):
        app = GameApp()
        pico2d_module = Mock()
        window = object()
        icon_surface = object()
        pico2d_module.pico2d.window = window
        pico2d_module.IMG_Load.return_value = icon_surface

        app._configure_window(pico2d_module)

        pico2d_module.SDL_SetWindowTitle.assert_called_once_with(
            window,
            APP_TITLE.encode("utf-8"),
        )
        pico2d_module.IMG_Load.assert_called_once_with(
            str(ASSET_DIRECTORY / "gun.png").encode("utf-8")
        )
        pico2d_module.SDL_SetWindowIcon.assert_called_once_with(
            window,
            icon_surface,
        )
        pico2d_module.SDL_FreeSurface.assert_called_once_with(icon_surface)

    def test_disables_pico2d_fps_title_update(self):
        pico2d_module = Mock()
        original_print_fps = Mock()
        pico2d_module.pico2d.print_fps = original_print_fps

        _disable_pico2d_fps_title(pico2d_module)
        pico2d_module.pico2d.print_fps()

        original_print_fps.assert_not_called()


class TutorialFlowTests(unittest.TestCase):
    def test_title_tutorial_action_loads_for_one_second_then_opens_tutorial(self):
        app = make_app()
        app.switch_scene("title")
        app.scene.pending_action = "tutorial"

        self.assertTrue(app.handle_scene_action())
        self.assertEqual(
            app.tutorial_loading_remaining,
            TUTORIAL_LOADING_SECONDS,
        )
        self.assertEqual(app.scene_kind, "title")

        self.assertTrue(app.tick_tutorial_loading(0.5))
        self.assertEqual(app.scene_kind, "title")
        self.assertTrue(app.tick_tutorial_loading(0.5))
        self.assertEqual(app.scene_kind, "tutorial")
        self.assertEqual(app.scene.tutorial_step, 0)

        app.scene.exit_requested = True
        app.handle_scene_exit()
        self.assertEqual(app.scene_kind, "title")
        app.scene.close()


def click_shop_button(scene, gun_id, action):
    rect = shop_button_rect(GUN_SHOP_ORDER.index(gun_id), action)
    center_x = (rect[0] + rect[2]) / 2
    canvas_y = (rect[1] + rect[3]) / 2
    scene.mouse_down("left", center_x, SCREEN_HEIGHT - canvas_y)


def click_upgrade_confirm(scene):
    rect = upgrade_confirm_rect()
    center_x = (rect[0] + rect[2]) / 2
    canvas_y = (rect[1] + rect[3]) / 2
    scene.mouse_down("left", center_x, SCREEN_HEIGHT - canvas_y)


def click_exit_dialog_button(app, rect):
    center_x = (rect[0] + rect[2]) / 2
    canvas_y = (rect[1] + rect[3]) / 2
    app.handle_exit_confirmation_mouse_down(center_x, SCREEN_HEIGHT - canvas_y)


class SceneSwitchTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app()
        self.app.switch_scene("lobby")

    def tearDown(self):
        if self.app.scene is not None:
            self.app.scene.close()

    def test_app_starts_in_the_lobby(self):
        self.assertEqual(self.app.scene_kind, "lobby")

    def test_switching_to_the_lobby_plays_the_lobby_track(self):
        self.app.audio = Mock()

        self.app.switch_scene("lobby")

        self.app.audio.stop.assert_called_once_with()
        self.app.audio.play.assert_called_once_with(LOBBY_MUSIC_FILE)

    def test_switching_to_the_shop_plays_the_shop_track(self):
        self.app.audio = Mock()

        self.app.switch_scene("shop")

        self.app.audio.stop.assert_called_once_with()
        self.app.audio.play.assert_called_once_with(SHOP_MUSIC_FILE)

    def test_switching_to_battle_without_an_entry_animation_starts_music(self):
        self.app.audio = Mock()

        self.app.switch_scene("battle")

        self.app.audio.stop.assert_called_once_with()
        self.app.audio.play.assert_called_once_with(BATTLE_MUSIC_FILE)

    def test_switching_to_battle_with_an_entry_animation_waits_for_music(self):
        self.app.audio = Mock()

        self.app.switch_scene("battle", portal_transition=True)

        self.app.audio.stop.assert_called_once_with()
        self.app.audio.play.assert_not_called()

    def test_battle_scene_receives_the_audio_manager(self):
        self.app.switch_scene("battle")

        self.assertIs(self.app.scene.audio, self.app.audio)

    def test_battle_scene_receives_the_selected_difficulty(self):
        self.app.state.set_difficulty(DIFFICULTY_HARD)

        self.app.switch_scene("battle")

        self.assertEqual(self.app.scene.difficulty, DIFFICULTY_HARD)

    def test_lobby_scene_receives_the_audio_manager(self):
        self.app.switch_scene("lobby")

        self.assertIs(self.app.scene.audio, self.app.audio)

    def test_shop_scene_receives_the_audio_manager(self):
        self.app.switch_scene("shop")

        self.assertIs(self.app.scene.audio, self.app.audio)

    def test_switching_to_a_scene_without_music_only_stops_the_previous_track(self):
        self.app.audio = Mock()

        self.app.switch_scene("training")

        self.app.audio.stop.assert_called_once_with()
        self.app.audio.play.assert_not_called()

    def test_training_scene_receives_the_audio_manager(self):
        self.app.switch_scene("training")

        self.assertIs(self.app.scene.audio, self.app.audio)
        self.assertFalse(self.app.scene._training_music_started)

    def test_shop_return_keeps_the_player_at_the_shop(self):
        self.app.scene.key_down("a")
        self.app.scene.key_up("a")
        self.app.scene.key_down("a")
        self.app.scene.key_up("a")
        self.app.scene.pending_action = "enter_shop"
        self.app.handle_scene_action()
        self.app.scene.pending_action = "return_to_lobby"

        self.app.handle_scene_action()

        node = LOBBY_NODE_BY_KEY["shop"]
        self.assertEqual(self.app.scene.current_node, "shop")
        self.assertAlmostEqual(self.app.scene.player.x, node.zone_x)
        self.assertAlmostEqual(self.app.scene.player.y, node.zone_y)

    def test_training_return_keeps_the_player_at_the_training_ground(self):
        self.app.scene.key_down("d")
        self.app.scene.key_up("d")
        self.app.scene.pending_action = "enter_training"
        self.app.handle_scene_action()
        self.app.scene.pending_action = "return_to_lobby"

        self.app.handle_scene_action()

        node = LOBBY_NODE_BY_KEY["training"]
        self.assertEqual(self.app.scene.current_node, "training")
        self.assertAlmostEqual(self.app.scene.player.x, node.zone_x)
        self.assertAlmostEqual(self.app.scene.player.y, node.zone_y)

    def test_battle_return_keeps_the_player_at_the_portal(self):
        self.app.scene.key_down("w")
        self.app.scene.key_up("w")
        self.app.scene.pending_action = "start_battle"
        self.app.handle_scene_action()
        self.app.scene.result = BattleResult.QUIT

        self.app.handle_scene_exit()

        node = LOBBY_NODE_BY_KEY["portal"]
        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertEqual(self.app.scene.current_node, "portal")
        self.assertAlmostEqual(self.app.scene.player.x, node.zone_x)
        self.assertAlmostEqual(self.app.scene.player.y, node.zone_y)

    def test_lobby_requests_the_shop(self):
        self.app.scene.pending_action = "enter_shop"

        self.assertTrue(self.app.handle_scene_action())
        self.assertEqual(self.app.scene_kind, "shop")

    def test_shop_returns_to_the_lobby(self):
        self.app.switch_scene("shop")

        self.app.scene.pending_action = "return_to_lobby"

        self.assertTrue(self.app.handle_scene_action())
        self.assertEqual(self.app.scene_kind, "lobby")

    def test_escape_key_returns_from_shop_to_lobby(self):
        self.app.switch_scene("shop")

        self.app.handle_escape_key()

        self.assertTrue(self.app.handle_scene_action())
        self.assertEqual(self.app.scene_kind, "lobby")

    def test_lobby_requests_the_training_ground(self):
        self.app.scene.pending_action = "enter_training"

        self.assertTrue(self.app.handle_scene_action())
        self.assertEqual(self.app.scene_kind, "training")

    def test_training_ground_returns_to_the_lobby(self):
        self.app.switch_scene("training")

        self.app.scene.pending_action = "return_to_lobby"

        self.assertTrue(self.app.handle_scene_action())
        self.assertEqual(self.app.scene_kind, "lobby")

    def test_escape_before_training_starts_does_not_leave_the_scene(self):
        self.app.switch_scene("training")

        self.app.handle_escape_key()

        self.assertEqual(self.app.scene_kind, "training")
        self.assertFalse(self.app.scene.paused)
        self.assertIsNone(self.app.scene.pending_action)

    def test_escape_during_training_pauses_through_the_app(self):
        self.app.switch_scene("training")
        self.app.scene.phase = "playing"

        self.app.handle_escape_key()

        self.assertEqual(self.app.scene_kind, "training")
        self.assertTrue(self.app.scene.paused)

    def test_pause_menu_lobby_choice_returns_without_a_training_record(self):
        self.app.switch_scene("training")
        self.app.scene.phase = "playing"
        self.app.scene._hits = 3
        self.app.handle_escape_key()
        self.app.scene.key_down("s")
        self.app.scene.key_up("s")
        self.app.scene.key_down("s")
        self.app.scene.key_down("space")

        self.assertTrue(self.app.handle_scene_action())

        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertEqual(self.app.state.training_records, [])

    def test_finished_training_reward_is_kept_in_the_shared_state(self):
        app = make_app()
        initial_coins = app.state.coins
        app.switch_scene("training")
        app.scene.phase = "playing"
        app.scene.time_remaining = 0.0
        app.scene._hits = 70

        app.scene.update(0.0)
        app.scene.pending_action = "return_to_lobby"

        self.assertTrue(app.handle_scene_action())
        self.assertEqual(app.scene_kind, "lobby")
        self.assertEqual(app.state.coins, initial_coins + 5000)

    def test_portal_starts_the_battle_scene(self):
        self.app.scene.pending_action = "start_battle"

        self.assertTrue(self.app.handle_scene_action())
        self.assertEqual(self.app.scene_kind, "battle")

    def test_escape_is_ignored_during_the_portal_entry_animation(self):
        self.app.scene.portal_entry_active = True

        self.app.handle_escape_key()

        self.assertTrue(self.app.running)

    def test_escape_is_ignored_while_the_battle_loading_screen_is_shown(self):
        self.app.battle_entry_loading_remaining = 1.0

        self.app.handle_escape_key()

        self.assertTrue(self.app.running)

    def test_battle_entry_loading_starts_the_one_second_countdown(self):
        self.app.audio = Mock()
        self.app.scene.pending_action = "battle_entry_loading"

        self.assertTrue(self.app.handle_scene_action())
        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertAlmostEqual(
            self.app.battle_entry_loading_remaining,
            BATTLE_ENTRY_LOADING_SECONDS,
        )
        self.app.audio.play_sound.assert_called_once_with(
            LOBBY_TO_BATTLE_SOUND_FILE
        )

    def test_battle_entry_loading_sound_is_not_replayed_without_a_new_action(self):
        self.app.audio = Mock()
        self.app.scene.pending_action = "battle_entry_loading"
        self.app.handle_scene_action()
        self.app.audio.play_sound.reset_mock()

        self.assertFalse(self.app.handle_scene_action())

        self.app.audio.play_sound.assert_not_called()

    def test_battle_entry_loading_switches_to_battle_after_one_second(self):
        self.app.battle_entry_loading_remaining = BATTLE_ENTRY_LOADING_SECONDS

        self.assertTrue(self.app.tick_battle_entry_loading(0.4))
        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertAlmostEqual(
            self.app.battle_entry_loading_remaining,
            BATTLE_ENTRY_LOADING_SECONDS - 0.4,
        )

        self.assertTrue(self.app.tick_battle_entry_loading(0.6))
        self.assertEqual(self.app.scene_kind, "battle")
        self.assertEqual(self.app.battle_entry_loading_remaining, 0.0)
        self.assertTrue(self.app.scene.portal_transition_active)

    def test_battle_scene_uses_the_common_pistol_spec(self):
        self.app.switch_scene("battle")

        self.assertIs(self.app.scene.gun.spec, PISTOL)
        self.assertEqual(self.app.scene.gun.gun_id, "pistol")

    def test_battle_scene_uses_the_selected_gun(self):
        self.app.state.owned_guns = ["pistol", "rifle"]
        self.app.state.select_gun("rifle")

        self.app.switch_scene("battle")

        self.assertIs(self.app.scene.gun.spec, RIFLE)

    def test_battle_scene_uses_the_selected_gun_image(self):
        pistol_image = object()
        rifle_image = object()
        self.app.assets["shop_gun_images"] = {
            "pistol": pistol_image,
            "rifle": rifle_image,
            "machine_gun": object(),
        }
        self.app.state.owned_guns = ["pistol", "rifle"]
        self.app.state.select_gun("rifle")

        self.app.switch_scene("battle")

        self.assertIs(self.app.scene.gun_image, rifle_image)

    def test_battle_scene_uses_the_upgraded_gun_stats(self):
        self.app.state.set_upgrade_level("pistol", 1)

        self.app.switch_scene("battle")

        self.assertEqual(self.app.scene.gun.effective_damage, 6)
        self.assertEqual(self.app.scene.gun.magazine_size, 10)

    def test_no_action_keeps_the_current_scene(self):
        self.assertFalse(self.app.handle_scene_action())
        self.assertEqual(self.app.scene_kind, "lobby")

    def test_return_to_title_action_shows_loading_before_switching(self):
        self.app.scene.pending_action = "return_to_title"

        self.assertTrue(self.app.handle_scene_action())

        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertEqual(
            self.app.title_return_loading_remaining, TITLE_RETURN_LOADING_SECONDS
        )

        self.assertTrue(self.app.tick_title_return_loading(0.5))
        self.assertEqual(self.app.scene_kind, "lobby")

        self.assertTrue(self.app.tick_title_return_loading(0.5))
        self.assertEqual(self.app.title_return_loading_remaining, 0.0)
        self.assertEqual(self.app.scene_kind, "title")
        self.assertEqual(self.app.scene.mode, "menu")
        self.assertTrue(self.app.running)
        self.assertFalse(self.app.exit_confirmation_open)

    def test_title_return_loading_does_not_repeat_without_a_new_action(self):
        self.app.scene.pending_action = "return_to_title"
        self.app.handle_scene_action()
        self.app.tick_title_return_loading(TITLE_RETURN_LOADING_SECONDS)

        self.assertFalse(self.app.tick_title_return_loading(1.0))
        self.assertEqual(self.app.scene_kind, "title")

    def test_lobby_exit_request_opens_the_confirmation_dialog(self):
        self.app.scene.exit_requested = True

        self.app.handle_scene_exit()

        self.assertTrue(self.app.running)
        self.assertTrue(self.app.exit_confirmation_open)
        self.assertFalse(self.app.scene.exit_requested)
        self.assertEqual(self.app.scene_kind, "lobby")

    def test_escape_returns_from_the_lobby_through_loading(self):
        self.app.handle_escape_key()

        self.assertEqual(self.app.scene.pending_action, "return_to_title")
        self.assertTrue(self.app.running)
        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertFalse(self.app.exit_confirmation_open)

        self.app.handle_scene_action()
        self.app.tick_title_return_loading(TITLE_RETURN_LOADING_SECONDS)

        self.assertEqual(self.app.scene_kind, "title")
        self.assertEqual(self.app.scene.mode, "menu")

    def test_escape_is_ignored_while_the_title_return_loading_screen_is_shown(self):
        self.app.title_return_loading_remaining = TITLE_RETURN_LOADING_SECONDS

        self.app.handle_escape_key()

        self.assertEqual(
            self.app.title_return_loading_remaining, TITLE_RETURN_LOADING_SECONDS
        )
        self.assertIsNone(self.app.scene.pending_action)
        self.assertEqual(self.app.scene_kind, "lobby")

    def test_escape_closes_gun_selection_instead_of_exiting_the_game(self):
        self.app.scene.open_gun_selection()

        self.app.handle_escape_key()

        self.assertTrue(self.app.running)
        self.assertIsNone(self.app.scene.panel)
        self.assertIsNone(self.app.scene.pending_action)

    def test_escape_closes_records_panel_instead_of_exiting_the_game(self):
        self.app.scene.open_records()

        self.app.handle_escape_key()

        self.assertTrue(self.app.running)
        self.assertIsNone(self.app.scene.panel)

    def test_escape_pauses_the_battle_without_stopping_the_game(self):
        self.app.switch_scene("battle")
        self.app.scene.start_countdown_remaining = 0.0

        self.app.handle_escape_key()

        self.assertTrue(self.app.running)
        self.assertTrue(self.app.scene.paused)

    def test_cursor_visibility_follows_the_active_scene(self):
        with patch("game_app.pico2d.hide_cursor") as hide, patch(
            "game_app.pico2d.show_cursor"
        ) as show:
            self.app.scene.shows_system_cursor = False

            self.app.update_cursor_visibility()
            self.app.update_cursor_visibility()

            hide.assert_called_once_with()
            show.assert_not_called()

            self.app.scene.shows_system_cursor = True
            self.app.update_cursor_visibility()
            self.app.update_cursor_visibility()

            show.assert_called_once_with()

    def test_pending_action_is_cleared_after_handling(self):
        self.app.scene.pending_action = "enter_shop"
        self.app.handle_scene_action()

        self.assertIsNone(self.app.scene.pending_action)

    def test_lobby_and_shop_share_the_game_state(self):
        self.app.switch_scene("shop")

        self.assertIs(self.app.scene.state, self.app.state)

    def test_shop_scene_uses_the_shop_ui_images(self):
        background = object()
        selected = object()
        unselected = object()
        self.app.assets["shop_background"] = background
        self.app.assets["shop_selected_slot_image"] = selected
        self.app.assets["shop_unselected_slot_image"] = unselected

        self.app.switch_scene("shop")

        self.assertIs(self.app.scene.background, background)
        self.assertIs(self.app.scene.selected_slot_image, selected)
        self.assertIs(self.app.scene.unselected_slot_image, unselected)

    def test_lobby_scene_uses_the_gun_select_ui_images(self):
        background = object()
        selected = object()
        unselected = object()
        self.app.assets["gun_select_background"] = background
        self.app.assets["shop_selected_slot_image"] = selected
        self.app.assets["shop_unselected_slot_image"] = unselected

        self.app.switch_scene("lobby")

        self.assertIs(self.app.scene.gun_select_background, background)
        self.assertIs(self.app.scene.selected_slot_image, selected)
        self.assertIs(self.app.scene.unselected_slot_image, unselected)

    def test_lobby_state_keeps_the_session_progress(self):
        self.app.state.add_record("record")

        self.app.switch_scene("shop")
        self.app.switch_scene("lobby")

        self.assertEqual(len(self.app.state.records), 1)


class BattleReturnTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app()
        self.app.switch_scene("lobby")

    def tearDown(self):
        if self.app.scene is not None:
            self.app.scene.close()

    def _finish_battle(self, result=BattleResult.DEFEAT, coins=12):
        self.app.switch_scene("battle")
        battle = self.app.scene
        battle.result = result
        battle.reached_wave = 5
        battle.elapsed_time = 120.5
        battle.coins = coins
        battle.exit_requested = True
        self.app.handle_battle_exit()

    def test_battle_exit_returns_to_the_lobby(self):
        self._finish_battle()

        self.assertEqual(self.app.scene_kind, "lobby")

    def test_battle_exit_stores_the_earned_coins(self):
        self._finish_battle(coins=12)

        self.assertEqual(self.app.state.coins, 12)

    def test_battle_exit_stores_the_battle_record(self):
        self._finish_battle()

        self.assertEqual(len(self.app.state.records), 1)
        record = self.app.state.records[0]
        self.assertEqual(record.result, BattleResult.DEFEAT.value)
        self.assertEqual(record.reached_wave, 5)
        self.assertAlmostEqual(record.elapsed_time, 120.5)

    def test_reaching_the_final_wave_then_dying_records_wave_nine(self):
        self.app.switch_scene("battle")
        battle = self.app.scene
        battle.result = BattleResult.DEFEAT
        battle.reached_wave = 10
        battle.cleared_wave = 9
        battle.elapsed_time = 300.0
        battle.clear_time = 240.5

        self.app.handle_battle_exit()

        record = self.app.state.records[0]
        self.assertEqual(record.cleared_wave, 9)
        self.assertAlmostEqual(record.clear_time, 240.5)
        self.assertEqual(len(self.app.state.records_for_difficulty("NORMAL")), 1)

    def test_first_wave_death_does_not_create_a_record(self):
        self.app.switch_scene("battle")
        battle = self.app.scene
        battle.result = BattleResult.DEFEAT
        battle.reached_wave = 1
        battle.cleared_wave = 0
        battle.elapsed_time = 5.0

        self.app.handle_battle_exit()

        self.assertEqual(self.app.state.records, [])
        for difficulty in ("EASY", "NORMAL", "HARD"):
            self.assertEqual(self.app.state.records_for_difficulty(difficulty), [])

    def test_record_keeps_the_battle_gun_and_difficulty(self):
        self.app.state.difficulty = DIFFICULTY_EASY
        self.app.state.select_gun("pistol")
        self.app.switch_scene("battle")
        battle = self.app.scene
        battle.result = BattleResult.DEFEAT
        battle.reached_wave = 3
        battle.cleared_wave = 2
        battle.elapsed_time = 30.0
        battle.clear_time = 20.0

        self.app.handle_battle_exit()

        record = self.app.state.records[0]
        self.assertEqual(record.gun_id, "pistol")
        self.assertEqual(record.difficulty, DIFFICULTY_EASY)
        self.assertEqual(len(self.app.state.records_for_difficulty(DIFFICULTY_EASY)), 1)
        self.assertEqual(len(self.app.state.records_for_difficulty("NORMAL")), 0)

    def test_victory_record_keeps_the_clear_time(self):
        self.app.switch_scene("battle")
        battle = self.app.scene
        battle.result = BattleResult.VICTORY
        battle.reached_wave = 10
        battle.elapsed_time = 900.0
        battle.clear_time = 880.0
        battle.coins = 40

        self.app.handle_battle_exit()

        record = self.app.state.records[0]
        self.assertAlmostEqual(record.clear_time, 880.0)

    def test_lobby_player_position_is_reset_after_the_battle(self):
        self._finish_battle()
        self.app.scene.player.x = 150.0
        self.app.scene.player.y = 700.0

        self.app.switch_scene("shop")
        self.app.switch_scene("lobby")

        self.assertAlmostEqual(self.app.scene.player.x, LOBBY_PLAYER_START_X)
        self.assertAlmostEqual(self.app.scene.player.y, LOBBY_PLAYER_START_Y)

    def test_reentering_the_battle_starts_from_the_first_wave(self):
        self._finish_battle()
        self.app.switch_scene("battle")

        battle = self.app.scene
        self.assertEqual(battle.wave_director.current_wave, 1)
        self.assertEqual(battle.coins, 0)
        self.assertEqual(battle.pickups, [])
        self.assertEqual(battle.health_pickups, [])

    def test_battle_scene_does_not_leave_objects_in_the_world(self):
        import game_world

        self.app.switch_scene("battle")
        self.app.scene.close()

        self.assertEqual(game_world.world, [[], []])


class ShopEconomyIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app()
        self.app.state.coins = 1000000

    def tearDown(self):
        if self.app.scene is not None:
            self.app.scene.close()

    def _buy_and_upgrade_rifle(self):
        self.app.switch_scene("shop")
        shop = self.app.scene
        click_shop_button(shop, "rifle", BUY_ACTION)
        click_shop_button(shop, "rifle", UPGRADE_ACTION)
        click_upgrade_confirm(shop)
        shop.pending_action = "return_to_lobby"
        self.app.handle_scene_action()

    def test_shop_spending_and_upgrades_follow_the_battle_gun(self):
        self._buy_and_upgrade_rifle()

        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertEqual(self.app.state.coins, 999800)
        self.assertTrue(self.app.state.owns_gun("rifle"))
        self.assertEqual(self.app.state.upgrade_level("rifle"), 1)

        self.app.state.select_gun("rifle")
        self.app.switch_scene("battle")

        gun = self.app.scene.gun
        self.assertEqual(gun.gun_id, "rifle")
        self.assertEqual(gun.effective_damage, 18)
        self.assertEqual(gun.magazine_size, 30)

    def test_battle_rewards_are_added_to_the_post_shop_balance(self):
        self._buy_and_upgrade_rifle()
        balance = self.app.state.coins

        self.app.switch_scene("battle")
        battle = self.app.scene
        battle.coins = 123
        battle.result = BattleResult.VICTORY
        battle.reached_wave = 1
        battle.elapsed_time = 1.0
        battle.clear_time = 1.0
        self.app.handle_battle_exit()

        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertEqual(self.app.state.coins, balance + 123)
        self.assertEqual(self.app.state.records[0].result, "victory")


class SaveStartupIntegrationTests(unittest.TestCase):
    def test_audio_settings_are_created_saved_and_restored(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = make_app(save_root=temp_dir)
            with patch.dict(os.environ, {}, clear=True):
                app.load_progress()

            self.assertEqual(app.audio.music_volume, DEFAULT_VOLUME)
            self.assertEqual(app.audio.sound_volume, DEFAULT_VOLUME)
            self.assertEqual(
                read_audio_settings(temp_dir),
                (DEFAULT_VOLUME, DEFAULT_VOLUME),
            )

            app.set_music_volume(20)
            app.change_sound_volume(-10)

            restarted = make_app(save_root=temp_dir)
            with patch.dict(os.environ, {}, clear=True):
                restarted.load_progress()

            self.assertEqual(restarted.audio.music_volume, 20)
            self.assertEqual(restarted.audio.sound_volume, DEFAULT_VOLUME - 10)

    def test_invalid_audio_settings_use_defaults_and_show_notice(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = audio_settings_path(temp_dir)
            path.parent.mkdir(parents=True)
            path.write_text("invalid\n", encoding="utf-8")
            app = make_app(save_root=temp_dir)

            with patch.dict(os.environ, {}, clear=True):
                app.load_progress()

            self.assertEqual(app.audio.music_volume, DEFAULT_VOLUME)
            self.assertEqual(app.audio.sound_volume, DEFAULT_VOLUME)
            self.assertIn("사운드 설정을 불러올 수 없습니다", app.audio_settings_notice)

    def test_load_progress_applies_saved_state_to_scenes(self):
        data = SaveData(
            acquired_guns=[False, True, False],
            upgrade_levels=[0, 4, 0],
            coins=321,
            best_log=BestLog(reached_wave=10, elapsed_time=250.0),
            recent_logs=[(10, 250.0)],
            training_records=[6],
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            write_save_data(data, temp_dir)
            app = make_app(save_root=temp_dir)
            with patch.dict(os.environ, {}, clear=True):
                app.load_progress()
            app.switch_scene("lobby")

            self.assertEqual(app.state.owned_guns, ["rifle"])
            self.assertEqual(app.state.coins, 321)
            self.assertEqual(app.state.upgrade_level("rifle"), 4)
            self.assertEqual(app.state.selected_gun, "rifle")
            self.assertIs(app.scene.state, app.state)
            self.assertEqual(app.save_notice, "")
            app.scene.close()

    def test_last_played_difficulty_is_restored_on_the_next_gun_screen(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = make_app(save_root=temp_dir)
            with patch.dict(os.environ, {}, clear=True):
                app.load_progress()
            app.switch_scene("lobby")
            app.scene.open_gun_selection()

            rect = gun_select_difficulty_button_rect(2)
            center_x = (rect[0] + rect[2]) / 2
            screen_y = SCREEN_HEIGHT - (rect[1] + rect[3]) / 2
            app.scene.mouse_move(center_x, screen_y)
            app.scene.mouse_down("left", center_x, screen_y)
            self.assertEqual(app.scene.gun_select_difficulty, DIFFICULTY_HARD)

            app.scene.key_down("space")
            app.scene.key_up("space")
            self.assertEqual(app.state.difficulty, DIFFICULTY_HARD)

            app.scene.update(PORTAL_ENTRY_SECONDS)
            self.assertTrue(app.handle_scene_action())
            self.assertEqual(load_save_data(temp_dir).difficulty, DIFFICULTY_HARD)
            app.scene.close()

            restarted = make_app(save_root=temp_dir)
            with patch.dict(os.environ, {}, clear=True):
                restarted.load_progress()
            restarted.switch_scene("lobby")
            restarted.scene.open_gun_selection()

            self.assertEqual(
                restarted.scene.gun_select_difficulty, DIFFICULTY_HARD
            )
            restarted.scene.close()

    def test_recovery_notice_is_not_attached_to_the_lobby_scene(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            write_save_data(default_save_data(), temp_dir)
            from save_paths import gamefile_paths

            gamefile_paths(temp_dir)["coins"].write_text(
                "coins = broken\n", encoding="utf-8"
            )
            app = make_app(save_root=temp_dir)
            with patch.dict(os.environ, {}, clear=True):
                app.load_progress()
            app.switch_scene("lobby")

            self.assertIn("coins.txt", app.save_notice)
            self.assertFalse(hasattr(app.scene, "notice"))
            app.scene.close()


class SaveExitIntegrationTests(unittest.TestCase):
    def make_loaded_app(self, temp_dir):
        write_save_data(default_save_data(), temp_dir)
        app = make_app(save_root=temp_dir)
        with patch.dict(os.environ, {}, clear=True):
            app.load_progress()
        return app

    def test_battle_exit_updates_coins_and_the_recent_record_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = self.make_loaded_app(temp_dir)
            app.switch_scene("battle")
            battle = app.scene
            battle.coins = 40
            battle.result = BattleResult.DEFEAT
            battle.reached_wave = 4
            battle.elapsed_time = 33.0

            app.handle_battle_exit()

            saved = load_save_data(temp_dir)
            self.assertEqual(saved.coins, 40)
            self.assertEqual(saved.recent_logs, [(4, 33.0)])
            self.assertEqual(app.state.records[0].result, "defeat")
            app.scene.close()

    def test_quit_to_lobby_does_not_store_a_battle_record(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = self.make_loaded_app(temp_dir)
            app.state.add_record(
                BattleRecord("defeat", reached_wave=3, elapsed_time=20.0)
            )
            app.switch_scene("battle")
            battle = app.scene
            battle.coins = 5
            battle.result = BattleResult.QUIT
            battle.reached_wave = 9
            battle.elapsed_time = 60.0

            app.handle_battle_exit()

            self.assertEqual(app.state.coins, 5)
            self.assertEqual(
                [(record.reached_wave, record.result) for record in app.state.records],
                [(3, "defeat")],
            )
            saved = load_save_data(temp_dir)
            self.assertEqual(saved.recent_logs, [(3, 20.0)])
            app.scene.close()

    def test_aborted_battle_without_result_does_not_store_a_record(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = self.make_loaded_app(temp_dir)
            app.switch_scene("battle")
            battle = app.scene
            battle.coins = 7
            battle.result = None
            battle.reached_wave = 6
            battle.elapsed_time = 45.0

            app.handle_battle_exit()

            self.assertEqual(app.state.records, [])
            self.assertEqual(load_save_data(temp_dir).recent_logs, [])
            self.assertEqual(app.state.coins, 7)
            app.scene.close()

    def test_save_failure_shows_guidance(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            app = self.make_loaded_app(temp_dir)

            with patch(
                "game_app.write_save_data", side_effect=SaveDataError("disk full")
            ):
                self.assertFalse(app.save_progress())

            self.assertIn("disk full", app.save_notice)


class ExitConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = make_app(save_root=self.temp_dir.name)
        self.app.switch_scene("lobby")

    def tearDown(self):
        if self.app.scene is not None:
            self.app.scene.close()
        self.temp_dir.cleanup()

    def test_no_button_closes_the_dialog_and_keeps_the_game_running(self):
        self.app.open_exit_confirmation()

        click_exit_dialog_button(self.app, EXIT_DIALOG_NO_RECT)

        self.assertTrue(self.app.running)
        self.assertFalse(self.app.exit_confirmation_open)
        self.assertEqual(self.app.scene_kind, "lobby")

    def test_yes_button_closes_the_game(self):
        self.app.open_exit_confirmation()

        click_exit_dialog_button(self.app, EXIT_DIALOG_YES_RECT)

        self.assertFalse(self.app.running)

    def test_escape_closes_the_dialog_without_exiting(self):
        self.app.open_exit_confirmation()

        self.app.handle_escape_key()

        self.assertTrue(self.app.running)
        self.assertFalse(self.app.exit_confirmation_open)

    def test_clicking_outside_the_buttons_keeps_the_dialog_open(self):
        self.app.open_exit_confirmation()

        self.app.handle_exit_confirmation_mouse_down(1, SCREEN_HEIGHT - 1)

        self.assertTrue(self.app.running)
        self.assertTrue(self.app.exit_confirmation_open)

    def test_draw_confirmation_shows_the_title_and_only_yes_no_buttons(self):
        self.app.assets["hud_font"] = object()
        pico2d_module = Mock()
        yes_center_x = (EXIT_DIALOG_YES_RECT[0] + EXIT_DIALOG_YES_RECT[2]) / 2
        no_center_x = (EXIT_DIALOG_NO_RECT[0] + EXIT_DIALOG_NO_RECT[2]) / 2

        with patch("game_app.draw_centered_text") as centered_text, patch(
            "game_app.draw_text_at_center"
        ) as text_at_center:
            self.app.draw_exit_confirmation(pico2d_module)

        centered_text.assert_called_once_with(
            self.app.assets["hud_font"],
            EXIT_DIALOG_TITLE_Y,
            EXIT_DIALOG_TITLE,
            EXIT_DIALOG_TEXT_COLOR,
        )
        self.assertEqual(
            text_at_center.call_args_list,
            [
                call(
                    self.app.assets["hud_font"],
                    yes_center_x,
                    EXIT_DIALOG_BUTTON_TEXT_Y,
                    "YES",
                    EXIT_DIALOG_TEXT_COLOR,
                ),
                call(
                    self.app.assets["hud_font"],
                    no_center_x,
                    EXIT_DIALOG_BUTTON_TEXT_Y,
                    "NO",
                    EXIT_DIALOG_TEXT_COLOR,
                ),
            ],
        )
        self.assertEqual(pico2d_module.draw_rectangle.call_count, 4)
        pico2d_module.update_canvas.assert_called_once_with()

    def test_exit_dialog_has_no_settings_button(self):
        self.app.open_exit_confirmation()
        old_settings_center_y = (
            EXIT_DIALOG_BUTTON_BOTTOM + EXIT_DIALOG_BUTTON_HEIGHT + 24 + 32
        )

        self.app.handle_exit_confirmation_mouse_down(
            SCREEN_WIDTH / 2, SCREEN_HEIGHT - old_settings_center_y
        )

        self.assertTrue(self.app.exit_confirmation_open)
        self.assertFalse(self.app.exit_settings_open)

    def test_music_volume_buttons_adjust_only_music(self):
        self.app.open_exit_settings()

        click_exit_dialog_button(self.app, VOLUME_SETTINGS_PLUS_RECT)
        self.assertEqual(self.app.audio.music_volume, DEFAULT_VOLUME + VOLUME_STEP)
        self.assertEqual(self.app.audio.sound_volume, DEFAULT_VOLUME)

        click_exit_dialog_button(self.app, VOLUME_SETTINGS_MINUS_RECT)
        self.assertEqual(self.app.audio.music_volume, DEFAULT_VOLUME)

        self.app.set_music_volume(MIN_VOLUME)
        click_exit_dialog_button(self.app, VOLUME_SETTINGS_MINUS_RECT)
        self.assertEqual(self.app.audio.music_volume, MIN_VOLUME)

        self.app.set_music_volume(MAX_VOLUME)
        click_exit_dialog_button(self.app, VOLUME_SETTINGS_PLUS_RECT)
        self.assertEqual(self.app.audio.music_volume, MAX_VOLUME)
        self.assertEqual(self.app.audio.sound_volume, DEFAULT_VOLUME)

    def test_sfx_volume_buttons_adjust_only_effects(self):
        self.app.open_exit_settings()

        click_exit_dialog_button(self.app, VOLUME_SETTINGS_SFX_PLUS_RECT)
        self.assertEqual(self.app.audio.sound_volume, DEFAULT_VOLUME + VOLUME_STEP)
        self.assertEqual(self.app.audio.music_volume, DEFAULT_VOLUME)

        click_exit_dialog_button(self.app, VOLUME_SETTINGS_SFX_MINUS_RECT)
        self.assertEqual(self.app.audio.sound_volume, DEFAULT_VOLUME)

        self.app.set_sound_volume(MIN_VOLUME)
        click_exit_dialog_button(self.app, VOLUME_SETTINGS_SFX_MINUS_RECT)
        self.assertEqual(self.app.audio.sound_volume, MIN_VOLUME)

        self.app.set_sound_volume(MAX_VOLUME)
        click_exit_dialog_button(self.app, VOLUME_SETTINGS_SFX_PLUS_RECT)
        self.assertEqual(self.app.audio.sound_volume, MAX_VOLUME)
        self.assertEqual(self.app.audio.music_volume, DEFAULT_VOLUME)

    def test_back_button_closes_the_volume_settings(self):
        self.app.open_exit_settings()

        click_exit_dialog_button(self.app, VOLUME_SETTINGS_BACK_RECT)

        self.assertFalse(self.app.exit_confirmation_open)
        self.assertFalse(self.app.exit_settings_open)
        self.assertFalse(self.app.settings_from_pause)

    def test_scene_settings_request_opens_the_panel(self):
        scene = Mock()
        scene.settings_requested = True
        self.app.scene = scene

        self.assertTrue(self.app.consume_settings_request())

        self.assertFalse(scene.settings_requested)
        self.assertTrue(self.app.exit_confirmation_open)
        self.assertTrue(self.app.exit_settings_open)
        self.assertTrue(self.app.settings_from_pause)

    def test_settings_can_be_opened_from_a_paused_scene(self):
        self.app.open_exit_settings(from_pause=True)

        self.assertTrue(self.app.exit_confirmation_open)
        self.assertTrue(self.app.exit_settings_open)
        self.assertTrue(self.app.settings_from_pause)

        self.app.close_exit_settings()

        self.assertFalse(self.app.exit_confirmation_open)
        self.assertFalse(self.app.exit_settings_open)
        self.assertFalse(self.app.settings_from_pause)

    def test_escape_closes_pause_settings_without_opening_the_exit_dialog(self):
        self.app.open_exit_settings(from_pause=True)

        self.app.handle_escape_key()

        self.assertFalse(self.app.exit_confirmation_open)
        self.assertFalse(self.app.exit_settings_open)

    def test_escape_closes_settings_before_closing_the_dialog(self):
        self.app.open_exit_confirmation()
        self.app.open_exit_settings()

        self.app.handle_escape_key()
        self.assertTrue(self.app.exit_confirmation_open)
        self.assertFalse(self.app.exit_settings_open)

        self.app.handle_escape_key()
        self.assertFalse(self.app.exit_confirmation_open)

    def test_draw_settings_shows_both_volume_rows_and_controls(self):
        self.app.assets["hud_font"] = object()
        self.app.open_exit_settings()
        pico2d_module = Mock()

        def center(rect):
            return (
                (rect[0] + rect[2]) / 2,
                (rect[1] + rect[3]) / 2,
            )

        music_minus_x, music_minus_y = center(VOLUME_SETTINGS_MINUS_RECT)
        music_plus_x, music_plus_y = center(VOLUME_SETTINGS_PLUS_RECT)
        sfx_minus_x, sfx_minus_y = center(VOLUME_SETTINGS_SFX_MINUS_RECT)
        sfx_plus_x, sfx_plus_y = center(VOLUME_SETTINGS_SFX_PLUS_RECT)
        back_x, back_y = center(VOLUME_SETTINGS_BACK_RECT)

        with patch("game_app.draw_centered_text") as centered_text, patch(
            "game_app.draw_text_at_center"
        ) as text_at_center:
            self.app.draw_exit_confirmation(pico2d_module)

        self.assertEqual(
            centered_text.call_args_list,
            [
                call(
                    self.app.assets["hud_font"],
                    VOLUME_SETTINGS_TITLE_Y,
                    VOLUME_SETTINGS_TITLE,
                    EXIT_DIALOG_TEXT_COLOR,
                ),
                call(
                    self.app.assets["hud_font"],
                    VOLUME_SETTINGS_LABEL_Y,
                    "MUSIC VOLUME: 50 (0-100)",
                    VOLUME_SETTINGS_LABEL_COLOR,
                ),
                call(
                    self.app.assets["hud_font"],
                    VOLUME_SETTINGS_SFX_LABEL_Y,
                    "SFX VOLUME: 50 (0-100)",
                    VOLUME_SETTINGS_LABEL_COLOR,
                ),
            ],
        )
        self.assertEqual(
            text_at_center.call_args_list,
            [
                call(
                    self.app.assets["hud_font"],
                    music_minus_x,
                    music_minus_y,
                    VOLUME_SETTINGS_MINUS_TEXT,
                    EXIT_DIALOG_TEXT_COLOR,
                ),
                call(
                    self.app.assets["hud_font"],
                    music_plus_x,
                    music_plus_y,
                    VOLUME_SETTINGS_PLUS_TEXT,
                    EXIT_DIALOG_TEXT_COLOR,
                ),
                call(
                    self.app.assets["hud_font"],
                    sfx_minus_x,
                    sfx_minus_y,
                    VOLUME_SETTINGS_MINUS_TEXT,
                    EXIT_DIALOG_TEXT_COLOR,
                ),
                call(
                    self.app.assets["hud_font"],
                    sfx_plus_x,
                    sfx_plus_y,
                    VOLUME_SETTINGS_PLUS_TEXT,
                    EXIT_DIALOG_TEXT_COLOR,
                ),
                call(
                    self.app.assets["hud_font"],
                    back_x,
                    back_y,
                    VOLUME_SETTINGS_BACK_TEXT,
                    EXIT_DIALOG_TEXT_COLOR,
                ),
            ],
        )
        self.assertEqual(pico2d_module.draw_rectangle.call_count, 7)
        pico2d_module.update_canvas.assert_called_once_with()


def click_title_button(app, index):
    rect = title_button_rect(index)
    center_x = (rect[0] + rect[2]) / 2
    canvas_y = (rect[1] + rect[3]) / 2
    app.scene.mouse_down("left", center_x, SCREEN_HEIGHT - canvas_y)


def click_title_dialog_button(app, rect):
    center_x = (rect[0] + rect[2]) / 2
    canvas_y = (rect[1] + rect[3]) / 2
    app.scene.mouse_down("left", center_x, SCREEN_HEIGHT - canvas_y)


class TitleFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app()
        self.app.switch_scene("title")

    def tearDown(self):
        if self.app.scene is not None:
            self.app.scene.close()

    def test_title_scene_uses_the_loaded_background_logo_and_font(self):
        self.assertEqual(self.app.scene_kind, "title")
        self.assertIs(self.app.scene.background, self.app.assets["title_background"])
        self.assertIs(self.app.scene.logo, self.app.assets["title_logo"])
        self.assertIs(self.app.scene.hud_font, self.app.assets["hud_font"])

    def test_title_scene_plays_the_title_bgm_without_sound_effects(self):
        self.app.audio = Mock()

        self.app.switch_scene("title")

        self.app.audio.stop.assert_called_once_with()
        self.app.audio.play.assert_called_once_with(TITLE_MUSIC_FILE)
        self.app.audio.play_sound.assert_not_called()

    def test_game_start_shows_loading_before_entering_the_lobby(self):
        click_title_button(self.app, 0)

        self.assertTrue(self.app.handle_scene_action())
        self.assertIsNone(self.app.scene.pending_action)
        self.assertEqual(self.app.scene_kind, "title")
        self.assertAlmostEqual(
            self.app.game_start_loading_remaining,
            GAME_START_LOADING_SECONDS,
        )

        self.assertTrue(self.app.tick_game_start_loading(0.5))
        self.assertEqual(self.app.scene_kind, "title")

        self.assertTrue(self.app.tick_game_start_loading(0.5))
        self.assertEqual(self.app.scene_kind, "lobby")
        self.assertEqual(self.app.game_start_loading_remaining, 0.0)

    def test_game_start_always_enters_the_lobby_at_center(self):
        self.app.lobby_node_key = "shop"

        click_title_button(self.app, 0)
        self.assertTrue(self.app.handle_scene_action())

        self.assertEqual(self.app.lobby_node_key, LOBBY_START_KEY)
        self.assertTrue(self.app.tick_game_start_loading(GAME_START_LOADING_SECONDS))
        self.assertEqual(self.app.scene.current_node, LOBBY_START_KEY)

    def test_escape_is_ignored_while_the_game_start_loading_screen_is_shown(self):
        self.app.game_start_loading_remaining = GAME_START_LOADING_SECONDS

        self.app.handle_escape_key()

        self.assertTrue(self.app.running)
        self.assertEqual(self.app.scene_kind, "title")

    def test_setting_button_opens_sound_settings_and_back_returns_to_the_title(self):
        click_title_button(self.app, 1)

        self.assertTrue(self.app.handle_scene_action())
        self.assertTrue(self.app.exit_settings_open)
        self.assertTrue(self.app.exit_confirmation_open)
        self.assertTrue(self.app.settings_from_pause)

        click_exit_dialog_button(self.app, VOLUME_SETTINGS_PLUS_RECT)
        self.assertEqual(self.app.audio.music_volume, DEFAULT_VOLUME + VOLUME_STEP)

        click_exit_dialog_button(self.app, VOLUME_SETTINGS_BACK_RECT)
        self.assertFalse(self.app.exit_settings_open)
        self.assertFalse(self.app.exit_confirmation_open)
        self.assertEqual(self.app.scene_kind, "title")

    def test_exit_game_button_opens_the_exit_confirmation_dialog(self):
        click_title_button(self.app, 4)

        self.assertTrue(self.app.handle_scene_action())

        self.assertTrue(self.app.running)
        self.assertTrue(self.app.exit_confirmation_open)
        self.assertFalse(self.app.exit_settings_open)
        self.assertEqual(self.app.scene_kind, "title")

    def test_title_exit_confirmation_yes_closes_the_game(self):
        click_title_button(self.app, 4)
        self.assertTrue(self.app.handle_scene_action())

        click_exit_dialog_button(self.app, EXIT_DIALOG_YES_RECT)

        self.assertFalse(self.app.running)

    def test_title_exit_confirmation_no_returns_to_the_title(self):
        click_title_button(self.app, 4)
        self.assertTrue(self.app.handle_scene_action())

        click_exit_dialog_button(self.app, EXIT_DIALOG_NO_RECT)

        self.assertTrue(self.app.running)
        self.assertFalse(self.app.exit_confirmation_open)
        self.assertEqual(self.app.scene_kind, "title")

    def test_escape_opens_the_exit_confirmation_from_the_title(self):
        self.app.handle_escape_key()

        self.assertTrue(self.app.running)
        self.assertTrue(self.app.exit_confirmation_open)
        self.assertEqual(self.app.scene_kind, "title")

    def test_escape_closes_the_reset_dialog_instead_of_opening_exit_confirmation(self):
        click_title_button(self.app, RESET_BUTTON_INDEX)

        self.app.handle_escape_key()

        self.assertEqual(self.app.scene.mode, "menu")
        self.assertFalse(self.app.exit_confirmation_open)
        self.assertTrue(self.app.running)

    def test_reset_game_clears_every_persisted_record(self):
        data = SaveData(
            acquired_guns=[True, True, True],
            upgrade_levels=[2, 4, 6],
            coins=9999,
            best_log=BestLog(reached_wave=10, elapsed_time=1000.0),
            recent_logs=[(10, 1000.0)],
            training_records=[3, 5],
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            write_save_data(data, temp_dir)
            app = make_app(save_root=temp_dir)
            with patch.dict(os.environ, {}, clear=True):
                app.load_progress()
            app.switch_scene("title")

            click_title_button(app, RESET_BUTTON_INDEX)
            self.assertEqual(app.scene.mode, "confirm")

            click_title_dialog_button(app, RESET_DIALOG_YES_RECT)

            self.assertTrue(app.handle_scene_action())
            self.assertEqual(app.scene.mode, "complete")
            self.assertEqual(
                app.scene.reset_complete_remaining,
                RESET_COMPLETE_SECONDS,
            )
            self.assertEqual(load_save_data(temp_dir), default_save_data())
            self.assertEqual(app.state.to_save_data(), default_save_data())
            self.assertEqual(app.state.coins, 0)
            self.assertEqual(app.state.owned_guns, ["pistol"])
            self.assertIsNone(app.state.dev_gun)
            self.assertEqual(app.state.selected_gun, "pistol")
            self.assertIsNone(app.state.best_log)
            self.assertEqual(app.state.records, [])
            self.assertEqual(app.state.training_records, [])
            self.assertEqual(app.save_notice, "")

            app.scene.update(RESET_COMPLETE_SECONDS)
            self.assertEqual(app.scene.mode, "menu")
            self.assertEqual(app.scene_kind, "title")
            app.scene.close()

    def test_reset_no_button_keeps_the_saved_progress(self):
        data = SaveData(
            acquired_guns=[True, True, False],
            upgrade_levels=[0, 4, 0],
            coins=321,
            best_log=BestLog(reached_wave=10, elapsed_time=250.0),
            recent_logs=[(10, 250.0)],
            training_records=[6],
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            write_save_data(data, temp_dir)
            app = make_app(save_root=temp_dir)
            with patch.dict(os.environ, {}, clear=True):
                app.load_progress()
            app.switch_scene("title")

            click_title_button(app, RESET_BUTTON_INDEX)
            click_title_dialog_button(app, RESET_DIALOG_NO_RECT)

            self.assertFalse(app.handle_scene_action())
            self.assertEqual(app.scene.mode, "menu")
            self.assertEqual(load_save_data(temp_dir), data)
            self.assertEqual(app.state.coins, 321)
            app.scene.close()
