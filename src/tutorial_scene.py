"""Interactive tutorial built on the battle movement and weapon controls."""

import math

import game_world
from battle_scene import BattleScene
from enemy import ENEMY_DEFAULT_RADIUS, Enemy, EnemyStats, EnemyType
from game_config import SCREEN_HEIGHT, SCREEN_WIDTH, WORLD_HEIGHT, WORLD_WIDTH
from hud import draw_centered_text


TUTORIAL_MOVE_REQUIRED_DISTANCE = 100.0
TUTORIAL_TARGET_OFFSET = 400.0
TUTORIAL_TARGET_HP = 1000.0
TUTORIAL_PANEL_RECT = (
    20,
    SCREEN_HEIGHT - 176,
    SCREEN_WIDTH - 20,
    SCREEN_HEIGHT - 16,
)
TUTORIAL_PANEL_COLOR = (20, 32, 44, 230)
TUTORIAL_TITLE_COLOR = (255, 220, 100)
TUTORIAL_TEXT_COLOR = (255, 255, 255)
TUTORIAL_GUIDANCE = (
    (
        "TUTORIAL 1/4 - MOVE",
        "WASD: Move",
        "Move 100 px to continue.",
    ),
    (
        "TUTORIAL 2/4 - AIM AND SHOOT",
        "Move the mouse to aim; LEFT CLICK to fire.",
        "Hit the target once.",
    ),
    (
        "TUTORIAL 3/4 - RELOAD",
        "R: Reload your weapon.",
        "Reload to continue.",
    ),
    (
        "TUTORIAL 4/4 - FIRE MODE",
        "E: Switch between SINGLE and AUTO.",
        "Change the firing mode to finish.",
    ),
    (
        "TUTORIAL COMPLETE",
        "WASD: Move   Mouse: Aim   LEFT CLICK: Fire",
        "R: Reload   E: Fire mode",
    ),
)


class TutorialTarget(Enemy):
    """Stationary practice target that faces the player."""

    @property
    def facing_left(self):
        return self.player.x < self.x

    def update(self, delta_time):
        return None

    def draw(self):
        if self.image is None:
            raise RuntimeError("TutorialTarget.draw requires a loaded enemy image")
        if self.draw_rectangle is None:
            raise RuntimeError(
                "TutorialTarget.draw requires a rectangle drawing function"
            )
        x, y = self._screen_position or (self.x, self.y)
        composite_draw = getattr(self.image, "composite_draw", None)
        if composite_draw is None:
            self._draw_image(x, y)
        else:
            texture = self._apply_stat_tint()
            try:
                composite_draw(
                    0.0,
                    "h" if self.facing_left else "",
                    x,
                    y,
                    self.radius * 2,
                    self.radius * 2,
                )
            finally:
                self._restore_stat_tint(texture)
        self.draw_health_bar(x, y)


class TutorialScene(BattleScene):
    """A safe practice area that teaches movement and weapon controls."""

    def __init__(self, player, gun, background, **kwargs):
        audio = kwargs.pop("audio", None)
        enemy_images = kwargs.get("enemy_images") or {}
        enemy_draw_rectangle = kwargs.get("enemy_draw_rectangle")
        kwargs["total_waves"] = 1
        kwargs["wave_spawn_rate"] = 1.0
        kwargs["audio"] = None
        super().__init__(player, gun, background, **kwargs)
        self.audio = audio
        self.allow_auto_reload = False

        self.start_countdown_remaining = 0.0
        self.wave_banner_text = ""
        self.wave_banner_remaining = 0.0
        self.tutorial_step = 0
        self._reload_requested = False
        self._reload_magazine_before = 0
        self.gun.magazine_ammo = min(1, self.gun.magazine_size)
        self.gun.reserve_ammo = max(
            self.gun.reserve_ammo,
            self.gun.magazine_size,
        )

        target_stats = EnemyStats(
            "tutorial_target",
            TUTORIAL_TARGET_HP,
            0,
            1.0,
            0.0,
            radius=ENEMY_DEFAULT_RADIUS,
            hitbox_radius=ENEMY_DEFAULT_RADIUS,
        )
        self.target = TutorialTarget(
            WORLD_WIDTH / 2 + TUTORIAL_TARGET_OFFSET,
            WORLD_HEIGHT / 2,
            target_stats,
            image=enemy_images.get(EnemyType.BASIC),
            player=self.player,
            draw_rectangle=enemy_draw_rectangle,
        )
        game_world.add_object(self.target, depth=1)

    def _announce_wave(self):
        return None

    def _update_waves(self, delta_time):
        return None

    def update(self, delta_time):
        super().update(delta_time)
        if self.tutorial_step == 0:
            start_x, start_y = self.initial_player_position
            distance = math.hypot(self.player.x - start_x, self.player.y - start_y)
            if distance >= TUTORIAL_MOVE_REQUIRED_DISTANCE:
                self.tutorial_step = 1
        elif self.tutorial_step == 1 and self.target.hp < self.target.max_hp:
            self.tutorial_step = 2
        elif (
            self.tutorial_step == 2
            and self._reload_requested
            and not self.gun.reloading
            and self.gun.magazine_ammo > self._reload_magazine_before
        ):
            self._reload_requested = False
            self.tutorial_step = 3

    def key_down(self, key):
        key = key.lower()
        if key == "escape":
            self.exit_requested = True
            return

        previous_mode = self.gun.fire_mode
        magazine_before = self.gun.magazine_ammo
        was_reloading = self.gun.reloading
        super().key_down(key)

        if (
            self.tutorial_step == 2
            and key == "r"
            and not was_reloading
            and self.gun.reloading
        ):
            self._reload_requested = True
            self._reload_magazine_before = magazine_before
        elif (
            self.tutorial_step == 3
            and key == "e"
            and self.gun.fire_mode is not previous_mode
        ):
            self.tutorial_step = 4

    def draw(self, draw_rectangle):
        super().draw(draw_rectangle)
        draw_rectangle(
            *TUTORIAL_PANEL_RECT,
            *TUTORIAL_PANEL_COLOR,
            True,
        )
        if self.hud_font is None:
            return
        title, instruction, progress = TUTORIAL_GUIDANCE[self.tutorial_step]
        draw_centered_text(
            self.hud_font,
            SCREEN_HEIGHT - 44,
            title,
            TUTORIAL_TITLE_COLOR,
        )
        draw_centered_text(
            self.hud_font,
            SCREEN_HEIGHT - 80,
            instruction,
            TUTORIAL_TEXT_COLOR,
        )
        draw_centered_text(
            self.hud_font,
            SCREEN_HEIGHT - 116,
            progress,
            TUTORIAL_TEXT_COLOR,
        )
        draw_centered_text(
            self.hud_font,
            SCREEN_HEIGHT - 150,
            "ESC: Return to title",
            TUTORIAL_TITLE_COLOR,
        )
