"""Player state, animation sheet rendering and lifecycle for the battle stage."""

import math
from enum import Enum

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
from animation_timing import advance_looping_frame, frame_from_elapsed
from hp_trail import HpTrail


# image/boy_animation_sheet.png: 150x150 프레임 8개가 각 액션 행에 배치된다.
PLAYER_ANIMATION_FRAME_WIDTH = 150
PLAYER_ANIMATION_FRAME_HEIGHT = 150
PLAYER_ANIMATION_COLUMNS = 8
PLAYER_ANIMATION_FRAMES_PER_ACTION = 8
PLAYER_ANIMATION_SHEET_HEIGHT = 600
PLAYER_ANIMATION_FRAME_SECONDS = 0.1
PLAYER_HIT_ANIMATION_SECONDS = 1.0
# HP 0 직후 줌인하며 멈춰 있는 시간, die 프레임 재생 시간, 마지막 프레임 유지 시간.
PLAYER_DIE_INTRO_HOLD_SECONDS = 0.5
PLAYER_DIE_ANIMATION_SECONDS = 1.0
PLAYER_DIE_HOLD_SECONDS = 0.5
PLAYER_DIE_ZOOM_SCALE = 2.0


class PlayerAnimation(Enum):
    STAND = 0
    RUN = 1
    HIT = 2
    DIE = 3

    @property
    def row(self):
        return self.value


class Player:
    def __init__(
        self,
        x,
        y,
        image=None,
        flash_image=None,
        animation_sheet=None,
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
        self.animation_sheet = animation_sheet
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
        self._damage_callback = None
        self.reset_animation()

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
        # 죽음 연출 중에는 무적 깜박임으로 플레이어가 사라지면 안 된다.
        if self.is_die_animating or not self.is_invulnerable or self.is_flashing_white:
            return True
        elapsed = PLAYER_INVULNERABILITY_SECONDS - self._invulnerability_remaining
        # 0.3 - 0.25 같은 부동소수점 오차로 깜박임 단계가 밀리지 않게 보정한다.
        blink_step = int(elapsed / PLAYER_BLINK_INTERVAL_SECONDS + 1e-9)
        return blink_step % 2 == 0

    @property
    def is_hit_animating(self):
        return self._hit_animation_remaining > 0

    @property
    def is_die_animating(self):
        return (
            self._die_intro_remaining > 0
            or self._die_animation_remaining > 0
            or self._die_hold_remaining > 0
            or self._die_sequence_finished
        )

    @property
    def is_die_intro(self):
        """죽기 전 첫 0.5초 정지(줌인) 구간인지 여부."""
        return self._die_intro_remaining > 0

    @property
    def die_zoom_scale(self):
        """첫 정지 구간에서 1배까지 커졌다가 죽음 연출 내내 유지되는 배율."""
        if not self.is_die_animating:
            return 1.0
        if self._die_intro_remaining <= 0:
            return PLAYER_DIE_ZOOM_SCALE
        progress = 1.0 - self._die_intro_remaining / PLAYER_DIE_INTRO_HOLD_SECONDS
        return 1.0 + (PLAYER_DIE_ZOOM_SCALE - 1.0) * progress

    @property
    def is_die_animation_finished(self):
        """die 프레임 8개 재생이 끝났는지 여부(앞뒤 정지 시간 제외)."""
        return self._die_animation_finished

    @property
    def is_ready_for_defeat(self):
        """줌인 정지 + die 애니메이션 + 마지막 정지까지 끝났는지 여부."""
        return self._die_sequence_finished

    @property
    def animation_frame_rect(self):
        """Return the sheet-space rectangle for the current animation frame."""
        left = self.animation_frame * PLAYER_ANIMATION_FRAME_WIDTH
        sheet_height = getattr(
            self.animation_sheet,
            "h",
            PLAYER_ANIMATION_SHEET_HEIGHT,
        )
        if not isinstance(sheet_height, (int, float)):
            sheet_height = PLAYER_ANIMATION_SHEET_HEIGHT
        bottom = sheet_height - (self.animation_action.row + 1) * PLAYER_ANIMATION_FRAME_HEIGHT
        return (
            left,
            bottom,
            PLAYER_ANIMATION_FRAME_WIDTH,
            PLAYER_ANIMATION_FRAME_HEIGHT,
        )

    def reset_animation(self):
        """Return to the standing pose and clear every one-shot animation."""
        self.animation_action = PlayerAnimation.STAND
        self.animation_frame = 0
        self._animation_elapsed = 0.0
        self._hit_animation_remaining = 0.0
        self._die_intro_remaining = 0.0
        self._die_animation_remaining = 0.0
        self._die_hold_remaining = 0.0
        self._die_animation_finished = False
        self._die_sequence_finished = False
        self._is_moving = False
        self.facing_left = False

    def _set_animation(self, action):
        if self.animation_action is action:
            return
        self.animation_action = action
        self.animation_frame = 0
        self._animation_elapsed = 0.0

    def start_hit_animation(self):
        """Play every hit frame over exactly one second."""
        if self.is_die_animating:
            return
        self._hit_animation_remaining = PLAYER_HIT_ANIMATION_SECONDS
        self._animation_elapsed = 0.0
        self.animation_frame = 0
        self.animation_action = PlayerAnimation.HIT

    def start_die_animation(self):
        """Zoom in on the frozen player, play death frames, hold, then allow defeat."""
        if self.is_die_animating:
            return
        self._hit_animation_remaining = 0.0
        self._die_intro_remaining = PLAYER_DIE_INTRO_HOLD_SECONDS
        self._die_animation_remaining = PLAYER_DIE_ANIMATION_SECONDS
        self._die_hold_remaining = PLAYER_DIE_HOLD_SECONDS
        self._die_animation_finished = False
        self._die_sequence_finished = False
        self._animation_elapsed = 0.0
        self.animation_frame = 0
        self._move_x = 0.0
        self._move_y = 0.0
        self._is_moving = False

    def take_damage(self, amount):
        if amount < 0:
            raise ValueError("damage must be non-negative")
        if self.is_invulnerable or not self.is_alive:
            return self.is_defeated
        self.hp = max(0, self.hp - amount)
        if amount > 0:
            if self._damage_callback is not None:
                self._damage_callback()
            self._invulnerability_remaining = PLAYER_INVULNERABILITY_SECONDS
            self._hit_flash_remaining = PLAYER_HIT_FLASH_SECONDS
            if self.is_defeated:
                self.start_die_animation()
            else:
                self.start_hit_animation()
        return self.is_defeated

    def set_damage_callback(self, callback):
        self._damage_callback = callback

    def heal(self, amount):
        if amount < 0:
            raise ValueError("damage must be non-negative")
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
        self._is_moving = math.hypot(self._move_x, self._move_y) > 0
        if self.animation_action is PlayerAnimation.RUN and not self._is_moving:
            self._set_animation(PlayerAnimation.STAND)
        elif self.animation_action is PlayerAnimation.STAND and self._is_moving:
            self._set_animation(PlayerAnimation.RUN)

    def aim_at(self, world_x, world_y):
        direction_x = world_x - self.x
        direction_y = world_y - self.y
        if direction_x == 0 and direction_y == 0:
            return self.aim_angle
        if direction_x != 0:
            self.facing_left = direction_x < 0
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
        if self.is_defeated:
            self.start_die_animation()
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
        self.update_animation(delta_time)

    def update_animation(self, delta_time):
        """이동 없이 애니메이션 프레임만 진행한다(로비/전시용)."""
        if not math.isfinite(delta_time) or delta_time < 0:
            raise ValueError("delta_time must be a finite non-negative number")
        if self.is_die_animating:
            self._advance_die_animation(delta_time)
            return
        if self.is_hit_animating:
            self._advance_hit_animation(delta_time)
            return
        self._advance_loop_animation(delta_time)

    def _advance_hit_animation(self, delta_time):
        self._hit_animation_remaining = max(
            0.0,
            self._hit_animation_remaining - delta_time,
        )
        if self._hit_animation_remaining == 0.0:
            self._set_animation(
                PlayerAnimation.RUN if self._is_moving else PlayerAnimation.STAND
            )
            return
        elapsed = PLAYER_HIT_ANIMATION_SECONDS - self._hit_animation_remaining
        frame_seconds = PLAYER_HIT_ANIMATION_SECONDS / PLAYER_ANIMATION_FRAMES_PER_ACTION
        self.animation_frame = frame_from_elapsed(
            elapsed,
            frame_seconds,
            PLAYER_ANIMATION_FRAMES_PER_ACTION,
        )

    def _advance_die_animation(self, delta_time):
        if self._die_sequence_finished:
            return
        if self._die_intro_remaining > 0:
            intro_time = min(delta_time, self._die_intro_remaining)
            self._die_intro_remaining -= intro_time
            delta_time -= intro_time
            if self._die_intro_remaining > 0:
                return
            self._set_animation(PlayerAnimation.DIE)
        if self._die_animation_remaining > 0:
            animation_time = min(delta_time, self._die_animation_remaining)
            self._die_animation_remaining -= animation_time
            delta_time -= animation_time
            elapsed = PLAYER_DIE_ANIMATION_SECONDS - self._die_animation_remaining
            frame_seconds = (
                PLAYER_DIE_ANIMATION_SECONDS / PLAYER_ANIMATION_FRAMES_PER_ACTION
            )
            self.animation_frame = frame_from_elapsed(
                elapsed,
                frame_seconds,
                PLAYER_ANIMATION_FRAMES_PER_ACTION,
            )
            if self._die_animation_remaining > 0:
                return
            self._die_animation_finished = True
            self.animation_frame = PLAYER_ANIMATION_FRAMES_PER_ACTION - 1
        if delta_time <= 0:
            return
        self._die_hold_remaining = max(
            0.0,
            self._die_hold_remaining - delta_time,
        )
        if self._die_hold_remaining == 0.0:
            self._die_sequence_finished = True

    def _advance_loop_animation(self, delta_time):
        self.animation_frame, self._animation_elapsed = advance_looping_frame(
            self.animation_frame,
            self._animation_elapsed,
            delta_time,
            PLAYER_ANIMATION_FRAME_SECONDS,
            PLAYER_ANIMATION_FRAMES_PER_ACTION,
        )

    def draw(self, screen_x=None, screen_y=None, angle=None, opacity=None, scale=None):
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
        if (
            self.is_flashing_white
            and not self.is_die_animating
            and self.flash_image is not None
        ):
            self._draw_image(self.flash_image, x, y, angle, size, opacity)
            return
        if self.animation_sheet is not None:
            self._draw_animation_sheet(x, y, angle, size, opacity)
            return
        if self.image is None:
            raise RuntimeError("Player.draw requires a loaded player image")
        self._draw_image(self.image, x, y, angle, size, opacity)

    def _draw_animation_sheet(self, x, y, angle, size, opacity):
        sheet = self.animation_sheet
        clip_composite_draw = getattr(sheet, "clip_composite_draw", None)
        if not callable(clip_composite_draw):
            fallback_image = (
                sheet if callable(getattr(sheet, "draw", None)) else self.image
            )
            if fallback_image is None:
                raise RuntimeError("Player.draw requires a loaded player image")
            self._draw_image(fallback_image, x, y, angle, size, opacity)
            return
        left, bottom, width, height = self.animation_frame_rect
        flip = "h" if self.facing_left else ""
        opacify = getattr(sheet, "opacify", None)
        if opacity is not None and opacity < 1.0 and opacify is not None:
            opacify(opacity)
        try:
            clip_composite_draw(
                left,
                bottom,
                width,
                height,
                0.0 if angle is None else angle,
                flip,
                x,
                y,
                size,
                size,
            )
        finally:
            if opacity is not None and opacity < 1.0 and opacify is not None:
                opacify(1.0)

    def _draw_image(self, image, x, y, angle, size, opacity):
        if opacity is not None and opacity < 1.0:
            image.opacify(opacity)
            try:
                self._draw_image_without_opacity(image, x, y, angle, size)
            finally:
                image.opacify(1.0)
            return
        self._draw_image_without_opacity(image, x, y, angle, size)

    def _draw_image_without_opacity(self, image, x, y, angle, size):
        if angle is None:
            image.draw(x, y, size, size)
            return
        rotate_draw = getattr(image, "rotate_draw", None)
        if rotate_draw is None:
            image.draw(x, y, size, size)
            return
        rotate_draw(angle, x, y, size, size)
