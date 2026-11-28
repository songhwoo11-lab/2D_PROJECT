"""Player state and rendering for the first playable battle stage."""

import math

from game_config import (
    PLAYER_BLINK_INTERVAL_SECONDS,
    PLAYER_HIT_FLASH_SECONDS,
    PLAYER_INVULNERABILITY_SECONDS,
    PLAYER_MAX_HP,
    PLAYER_RADIUS,
    PLAYER_SPEED,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)
from hp_trail import HpTrail


class Player:
    def __init__(
        self,
        x,
        y,
        image=None,
        flash_image=None,
        max_hp=PLAYER_MAX_HP,
        speed=PLAYER_SPEED,
        radius=PLAYER_RADIUS,
    ):
        if max_hp <= 0:
            raise ValueError("max_hp must be positive")
        self.x = float(x)
        self.y = float(y)
        self.image = image
        self.flash_image = flash_image
        self.max_hp = int(max_hp)
        self.hp = self.max_hp
        self.hp_trail = HpTrail(self.hp, self.max_hp)
        self.speed = float(speed)
        self.radius = float(radius)
        self.aim_angle = 0.0
        self._move_x = 0.0
        self._move_y = 0.0
        self._screen_position = None
        self.render_angle = None
        self.render_opacity = None
        self.render_scale = None
        self._invulnerability_remaining = 0.0
        self._hit_flash_remaining = 0.0

    @property
    def is_alive(self):
        return self.hp > 0

    @property
    def is_defeated(self):
        return not self.is_alive

    @property
    def is_invulnerable(self):
        return self._invulnerability_remaining > 0

    @property
    def is_flashing_white(self):
        return self.is_invulnerable and self._hit_flash_remaining > 0

    @property
    def is_visible(self):
        if not self.is_invulnerable or self.is_flashing_white:
            return True
        elapsed = PLAYER_INVULNERABILITY_SECONDS - self._invulnerability_remaining
        # 0.3 - 0.25 같은 부동소수점 오차로 깜박임 단계가 밀리지 않게 보정한다.
        blink_step = int(elapsed / PLAYER_BLINK_INTERVAL_SECONDS + 1e-9)
        return blink_step % 2 == 0

    def take_damage(self, amount):
        if amount < 0:
            raise ValueError("damage must be non-negative")
        if self.is_invulnerable or not self.is_alive:
            return self.is_defeated
        self.hp = max(0, self.hp - amount)
        if amount > 0:
            self._invulnerability_remaining = PLAYER_INVULNERABILITY_SECONDS
            self._hit_flash_remaining = PLAYER_HIT_FLASH_SECONDS
        return self.is_defeated

    def heal(self, amount):
        if amount < 0:
            raise ValueError("heal amount must be non-negative")
        previous_hp = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - previous_hp

    def update_hp_trail(self, delta_time):
        self.hp_trail.update(self.hp, delta_time)

    def reset_hp_trail(self):
        self.hp_trail.reset(self.hp, self.max_hp)

    def set_movement(self, move_x, move_y):
        self._move_x = float(move_x)
        self._move_y = float(move_y)

    def aim_at(self, world_x, world_y):
        direction_x = world_x - self.x
        direction_y = world_y - self.y
        if direction_x == 0 and direction_y == 0:
            return self.aim_angle
        self.aim_angle = math.atan2(direction_y, direction_x)
        return self.aim_angle

    def set_screen_position(self, screen_x, screen_y):
        self._screen_position = (screen_x, screen_y)

    def reset_render_transform(self):
        self.render_angle = None
        self.render_opacity = None
        self.render_scale = None

    @property
    def screen_position(self):
        if self._screen_position is None:
            return self.x, self.y
        return self._screen_position

    def update(self, delta_time):
        if not math.isfinite(delta_time) or delta_time < 0:
            raise ValueError("delta_time must be a finite non-negative number")
        if self.is_invulnerable:
            self._invulnerability_remaining = max(
                0.0, self._invulnerability_remaining - delta_time
            )
            self._hit_flash_remaining = max(
                0.0, self._hit_flash_remaining - delta_time
            )
        direction_length = math.hypot(self._move_x, self._move_y)
        if direction_length > 1:
            move_x = self._move_x / direction_length
            move_y = self._move_y / direction_length
        else:
            move_x = self._move_x
            move_y = self._move_y
        self.x += move_x * self.speed * delta_time
        self.y += move_y * self.speed * delta_time
        self.x = min(max(self.x, self.radius), WORLD_WIDTH - self.radius)
        self.y = min(max(self.y, self.radius), WORLD_HEIGHT - self.radius)

    def draw(self, screen_x=None, screen_y=None, angle=None, opacity=None, scale=None):
        if self.image is None:
            raise RuntimeError("Player.draw requires a loaded player image")
        if angle is None:
            angle = self.render_angle
        if opacity is None:
            opacity = self.render_opacity
        if scale is None:
            scale = self.render_scale
        if screen_x is None and self._screen_position is not None:
            x, y = self.screen_position
        else:
            x = self.x if screen_x is None else screen_x
            y = self.y if screen_y is None else screen_y
        size = self.radius * 2
        if scale is not None:
            size *= scale
        if not self.is_visible:
            return
        image = self.image
        if self.is_flashing_white and self.flash_image is not None:
            image = self.flash_image
        if opacity is not None and opacity < 1.0:
            image.opacify(opacity)
            try:
                self._draw_image(image, x, y, angle, size)
            finally:
                image.opacify(1.0)
        else:
            self._draw_image(image, x, y, angle, size)

    def _draw_image(self, image, x, y, angle, size):
        if angle is None:
            image.draw(x, y, size, size)
            return
        rotate_draw = getattr(image, "rotate_draw", None)
        if rotate_draw is None:
            image.draw(x, y, size, size)
            return
        rotate_draw(angle, x, y, size, size)
