"""Enemy archetypes backed by shared enemy behavior and stat data."""

import math
import random
from enum import Enum

import pico2d

from arrow import Arrow
from animation_timing import advance_looping_frame, frame_from_elapsed
import game_world
from enemy import (
    ASSASSIN_SPRITE_SCALE,
    ENEMY_STATS,
    DAMAGE_SOURCE_EXPLOSION,
    Enemy,
    EnemyType,
)
from explosion import Explosion, ExplosionTarget
from game_config import DISTANCE_EPSILON


def _supports_animation_sheet(animation_sheet):
    return callable(getattr(animation_sheet, "clip_composite_draw", None))


# 기본 적이 생성될 때 15% 확률로 부활하도록 내장한다.
BASIC_ENEMY_REVIVE_CHANCE = 0.15
BASIC_ENEMY_REVIVE_DELAY_SECONDS = 1.0
BASIC_ENEMY_REVIVE_HEALTH_RATIO = 0.5
BASIC_ENEMY_REVIVE_TYPES = (
    EnemyType.ARCHER,
    EnemyType.ASSASSIN,
    EnemyType.TANKER,
    EnemyType.EXPLOSIVE,
)

BASIC_ANIMATION_FRAME_WIDTH = 128
BASIC_ANIMATION_FRAME_HEIGHT = 136
BASIC_ANIMATION_COLUMNS = 16
BASIC_ANIMATION_FRAMES_PER_ACTION = 16
BASIC_ANIMATION_SHEET_HEIGHT = 682
BASIC_ANIMATION_FRAME_SECONDS = 0.1
BASIC_BASIC_ATTACK_HIT_FRAME = 9
BASIC_BULLET_HIT_SECONDS = 0.3
BASIC_DIE_SECONDS = 0.5
BASIC_GRAVE_SECONDS = 0.5

ASSASSIN_ANIMATION_FRAME_WIDTH = 128
ASSASSIN_ANIMATION_FRAME_HEIGHT = 136
ASSASSIN_ANIMATION_COLUMNS = 16
ASSASSIN_ANIMATION_FRAMES_PER_ACTION = 16
ASSASSIN_ANIMATION_SHEET_HEIGHT = 682
ASSASSIN_ANIMATION_FRAME_SECONDS = 0.1
ASSASSIN_BASIC_ATTACK_SECONDS = 0.5
ASSASSIN_BASIC_ATTACK_HIT_FRAME = 7
ASSASSIN_BULLET_HIT_SECONDS = 0.3
ASSASSIN_STRAIGHT_ATTACK_FIRE_FRAME = 6
ASSASSIN_STRAIGHT_ATTACK_FIRE_SECONDS = 0.8
ASSASSIN_STRAIGHT_ATTACK_FRAME_SECONDS = (
    ASSASSIN_STRAIGHT_ATTACK_FIRE_SECONDS / (ASSASSIN_STRAIGHT_ATTACK_FIRE_FRAME + 1)
)
ASSASSIN_STRAIGHT_ATTACK_SECONDS = (
    ASSASSIN_STRAIGHT_ATTACK_FRAME_SECONDS
    * ASSASSIN_ANIMATION_FRAMES_PER_ACTION
)
ASSASSIN_DIE_SECONDS = 0.5

EXPLOSIVE_ANIMATION_FRAME_WIDTH = 128
EXPLOSIVE_ANIMATION_FRAME_HEIGHT = 170
EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION = 16
EXPLOSIVE_ANIMATION_SHEET_HEIGHT = 682
EXPLOSIVE_WALK_FRAME_SECONDS = 0.1
EXPLOSIVE_ATTACK_SECONDS = 0.8
EXPLOSIVE_ATTACK_FRAMES = 10
EXPLOSIVE_ATTACK_HIT_FRAME = 9
EXPLOSIVE_BULLET_HIT_SECONDS = 0.3
EXPLOSIVE_DIE_SECONDS = 0.8
EXPLOSIVE_DIE_FRAMES = 14
EXPLOSIVE_DIE_EXPLOSION_FRAME = 13
EXPLOSIVE_ATTACK_ANIMATION_SECONDS = (
    EXPLOSIVE_ATTACK_SECONDS
    * EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION
    / EXPLOSIVE_ATTACK_FRAMES
)
EXPLOSIVE_DIE_ANIMATION_SECONDS = (
    EXPLOSIVE_DIE_SECONDS
    * EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION
    / EXPLOSIVE_DIE_FRAMES
)
EXPLOSIVE_PLAYER_KILL_ENEMY_DAMAGE_MULTIPLIER = 0.5
LEGACY_EXPLOSION_ANIMATION_SECONDS = 0.8

TANKER_ANIMATION_FRAME_WIDTH = 128
TANKER_ANIMATION_FRAME_HEIGHT = 136
TANKER_ANIMATION_COLUMNS = 16
TANKER_ANIMATION_FRAMES_PER_ACTION = 16
TANKER_ANIMATION_SHEET_HEIGHT = 682
TANKER_ANIMATION_FRAME_SECONDS = 0.1
# 기본 공격 8번째 프레임(0부터 세는 인덱스 7)에서 플레이어 피격 판정을 낸다.
TANKER_BASIC_ATTACK_HIT_FRAME = 7
TANKER_BULLET_HIT_SECONDS = 0.3
TANKER_DIE_SECONDS = 0.5
TANKER_JUMP_ATTACK_TRIGGER_DIAMETER = 1000.0
TANKER_JUMP_ATTACK_TRIGGER_DISTANCE = TANKER_JUMP_ATTACK_TRIGGER_DIAMETER / 2
TANKER_JUMP_ATTACK_SPAWN_GRACE_SECONDS = 5.0
TANKER_JUMP_ATTACK_TARGET_DIAMETER = 200.0
TANKER_JUMP_ATTACK_TARGET_RADIUS = TANKER_JUMP_ATTACK_TARGET_DIAMETER / 2
TANKER_JUMP_ATTACK_DIAMETER = 400.0
TANKER_JUMP_ATTACK_RADIUS = TANKER_JUMP_ATTACK_DIAMETER / 2
TANKER_JUMP_ATTACK_WINDUP_SECONDS = 0.5
TANKER_JUMP_ATTACK_DIVE_SECONDS = 0.5
TANKER_JUMP_ATTACK_RECOVERY_SECONDS = 0.5
TANKER_JUMP_ATTACK_HIT_TIME = (
    TANKER_JUMP_ATTACK_WINDUP_SECONDS + TANKER_JUMP_ATTACK_DIVE_SECONDS
)
TANKER_JUMP_ATTACK_SECONDS = (
    TANKER_JUMP_ATTACK_HIT_TIME + TANKER_JUMP_ATTACK_RECOVERY_SECONDS
)
TANKER_JUMP_ATTACK_WINDUP_FRAMES = 4
TANKER_JUMP_ATTACK_DIVE_FRAMES = 7
TANKER_JUMP_ATTACK_RECOVERY_FRAMES = 4
TANKER_JUMP_ATTACK_FRAME_DIVE_START = 5
TANKER_JUMP_ATTACK_FRAME_RECOVERY_START = 12
TANKER_JUMP_ATTACK_WARNING_YELLOW = (255, 255, 0, 160)
TANKER_JUMP_ATTACK_WARNING_RED = (255, 0, 0, 200)

ARCHER_ANIMATION_FRAME_WIDTH = 128
ARCHER_ANIMATION_FRAME_HEIGHT = 170
ARCHER_ANIMATION_COLUMNS = 16
ARCHER_ANIMATION_FRAMES_PER_ACTION = 16
ARCHER_ANIMATION_SHEET_HEIGHT = 682
ARCHER_ANIMATION_FRAME_SECONDS = 0.1
ARCHER_BULLET_HIT_SECONDS = 0.3
ARCHER_DIE_SECONDS = 0.5
# 공격 행은 16프레임이다. 1번 프레임부터 충전(8프레임), 9번 프레임 경고,
# 10번 프레임부터 화살 발사 후 나머지 프레임을 재생한다.
ARCHER_ATTACK_CHARGE_FRAMES = 8
ARCHER_ATTACK_WARNING_FRAME = ARCHER_ATTACK_CHARGE_FRAMES
ARCHER_ATTACK_FIRE_FIRST_FRAME = ARCHER_ATTACK_WARNING_FRAME + 1
ARCHER_ATTACK_FIRE_FRAMES = (
    ARCHER_ANIMATION_FRAMES_PER_ACTION - ARCHER_ATTACK_FIRE_FIRST_FRAME
)
ARCHER_ATTACK_FIRE_SECONDS = (
    ARCHER_ATTACK_FIRE_FRAMES * ARCHER_ANIMATION_FRAME_SECONDS
)


class AssassinAnimation(Enum):
    WALK = 0
    BASIC_ATTACK = 1
    BULLET_HIT = 2
    STRAIGHT_ATTACK = 3
    DIE = 4

    @property
    def row(self):
        return self.value


class BasicAnimation(Enum):
    WALK = 0
    BASIC_ATTACK = 1
    BULLET_HIT = 2
    DIE = 3
    DIE2 = 4

    @property
    def row(self):
        return self.value


class TankerAnimation(Enum):
    WALK = 0
    BASIC_ATTACK = 1
    BULLET_HIT = 2
    JUMP_ATTACK = 3
    DIE = 4

    @property
    def row(self):
        return self.value


class ExplosiveAnimation(Enum):
    WALK = 0
    BASIC_ATTACK = 1
    BULLET_HIT = 2
    DIE = 3

    @property
    def row(self):
        return self.value


class ArcherAnimation(Enum):
    WALK = 0
    ATTACK = 1
    HIT = 2
    DIE = 3

    @property
    def row(self):
        return self.value


class BasicEnemy(Enemy):
    def __init__(
        self,
        x,
        y,
        image=None,
        player=None,
        draw_rectangle=None,
        grave_image=None,
        revive_random_source=None,
        on_revive=None,
        animation_sheet=None,
    ):
        super().__init__(
            x,
            y,
            ENEMY_STATS[EnemyType.BASIC],
            image=image,
            player=player,
            draw_rectangle=draw_rectangle,
        )
        revive_random = (
            random if revive_random_source is None else revive_random_source
        )
        # 부활 여부와 부활할 적 종류는 생성 시점에 결정해 저장한다.
        self.will_revive = revive_random.random() < BASIC_ENEMY_REVIVE_CHANCE
        self._revive_type = None
        if self.will_revive:
            index = min(
                int(revive_random.random() * len(BASIC_ENEMY_REVIVE_TYPES)),
                len(BASIC_ENEMY_REVIVE_TYPES) - 1,
            )
            self._revive_type = BASIC_ENEMY_REVIVE_TYPES[index]
        self.grave_image = grave_image
        self.on_revive = on_revive
        self.is_reviving = False
        self.revival_remaining = 0.0
        self.animation_sheet = animation_sheet
        self.facing_left = False
        self._animation_action = BasicAnimation.WALK
        self._animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = 0.0
        self._basic_attack_hit_done = False
        self._pending_attack_resume_elapsed = None

    @property
    def revive_type(self):
        return self._revive_type

    @property
    def _animation_enabled(self):
        return _supports_animation_sheet(self.animation_sheet)

    @property
    def animation_frame_rect(self):
        left = self._animation_frame * BASIC_ANIMATION_FRAME_WIDTH
        bottom = BASIC_ANIMATION_SHEET_HEIGHT - (
            self._animation_action.row + 1
        ) * BASIC_ANIMATION_FRAME_HEIGHT
        return (
            left,
            bottom,
            BASIC_ANIMATION_FRAME_WIDTH,
            BASIC_ANIMATION_FRAME_HEIGHT,
        )

    @property
    def is_basic_attack_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is BasicAnimation.BASIC_ATTACK
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_bullet_hit_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is BasicAnimation.BULLET_HIT
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_die_animating(self):
        return (
            self._animation_enabled
            and self._animation_action in (BasicAnimation.DIE, BasicAnimation.DIE2)
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_animation_busy(self):
        return (
            self.is_basic_attack_animating
            or self.is_bullet_hit_animating
            or self.is_die_animating
        )

    def take_damage(self, amount, source=None):
        # 무덤 상태에서는 히트 판정 자체가 없으므로 추가 피해도 받지 않는다.
        if self.is_reviving:
            return False
        was_alive = self.is_alive
        defeated = super().take_damage(amount, source=source)
        if amount <= 0 or not was_alive:
            return defeated
        if defeated:
            if (
                self.will_revive
                and source != DAMAGE_SOURCE_EXPLOSION
            ):
                self._begin_revival()
                if self._animation_enabled:
                    self._set_animation(
                        BasicAnimation.DIE,
                        BASIC_DIE_SECONDS,
                    )
            elif self._animation_enabled:
                self._set_animation(
                    BasicAnimation.DIE2,
                    BASIC_DIE_SECONDS,
                )
            return defeated
        if not self._animation_enabled:
            return defeated
        if self.is_basic_attack_animating:
            self._pending_attack_resume_elapsed = self._animation_elapsed
        self._set_animation(
            BasicAnimation.BULLET_HIT,
            BASIC_BULLET_HIT_SECONDS,
        )
        return defeated

    def _begin_revival(self):
        self.is_reviving = True
        self.revival_remaining = BASIC_DIE_SECONDS + BASIC_GRAVE_SECONDS
        if self.grave_image is not None:
            self.image = self.grave_image

    def _update_revival(self, delta_time):
        if not self.is_reviving:
            return
        self.revival_remaining = max(
            0.0, self.revival_remaining - delta_time
        )
        if self.revival_remaining > 0.0:
            return
        self.is_reviving = False
        if self.on_revive is not None:
            self.on_revive(self, self._revive_type)

    def update(self, delta_time):
        if not self._animation_enabled:
            super().update(delta_time)
            self._update_revival(delta_time)
            return
        if not self.is_alive:
            self._advance_animation(delta_time)
            self._update_revival(delta_time)
            return
        if self.player is None or self.player.is_defeated:
            self._advance_animation(delta_time)
            return
        basic_attack_was_animating = self.is_basic_attack_animating
        self._advance_animation(delta_time)
        if basic_attack_was_animating and not self.is_animation_busy:
            return
        if self.is_animation_busy:
            return
        self._update_attack_cooldown(delta_time)
        touching = self._move_toward_player(delta_time)
        self._update_facing(self.player.x - self.x)
        if touching:
            self._begin_basic_attack(delta_time)

    def _set_animation(self, action, duration=0.0):
        self._animation_action = action
        self._animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = max(0.0, duration)

    def _advance_animation(self, delta_time):
        if self._animation_duration <= 0:
            self._advance_walk_animation(delta_time)
            return
        self._animation_elapsed = min(
            self._animation_duration,
            self._animation_elapsed + delta_time,
        )
        frame_seconds = max(
            1e-9,
            self._animation_duration / BASIC_ANIMATION_FRAMES_PER_ACTION,
        )
        self._animation_frame = frame_from_elapsed(
            self._animation_elapsed,
            frame_seconds,
            BASIC_ANIMATION_FRAMES_PER_ACTION,
        )
        self._handle_animation_frame()
        if self._animation_elapsed >= self._animation_duration:
            self._finish_animation()

    def _advance_walk_animation(self, delta_time):
        self._animation_frame, self._animation_elapsed = advance_looping_frame(
            self._animation_frame,
            self._animation_elapsed,
            delta_time,
            BASIC_ANIMATION_FRAME_SECONDS,
            BASIC_ANIMATION_FRAMES_PER_ACTION,
        )

    def _handle_animation_frame(self):
        if (
            self._animation_action is BasicAnimation.BASIC_ATTACK
            and not self._basic_attack_hit_done
            and self._animation_frame >= BASIC_BASIC_ATTACK_HIT_FRAME
        ):
            self._basic_attack_hit_done = True
            self._apply_melee_damage()

    def _finish_animation(self):
        finished_action = self._animation_action
        if finished_action in (BasicAnimation.DIE, BasicAnimation.DIE2):
            self._animation_duration = 0.0
            return
        if (
            finished_action is BasicAnimation.BULLET_HIT
            and self._pending_attack_resume_elapsed is not None
        ):
            elapsed = self._pending_attack_resume_elapsed
            self._pending_attack_resume_elapsed = None
            self._animation_action = BasicAnimation.BASIC_ATTACK
            self._animation_elapsed = elapsed
            self._animation_duration = self.attack_interval
            frame_seconds = max(
                1e-9,
                self._animation_duration / BASIC_ANIMATION_FRAMES_PER_ACTION,
            )
            self._animation_frame = frame_from_elapsed(
                elapsed,
                frame_seconds,
                BASIC_ANIMATION_FRAMES_PER_ACTION,
            )
            return
        self._set_animation(BasicAnimation.WALK)

    def _begin_basic_attack(self, delta_time):
        self._update_facing(self.player.x - self.x)
        self._basic_attack_hit_done = False
        self._set_animation(
            BasicAnimation.BASIC_ATTACK,
            self.attack_interval,
        )
        self._advance_animation(delta_time)

    def _apply_melee_damage(self):
        if self.player is None or self.player.is_defeated:
            return
        if not self._is_in_attack_range():
            return
        self.player.take_damage(self.attack_damage)
        self._attack_cooldown_remaining = self.attack_interval

    def _is_touching_player(self):
        distance = math.hypot(self.player.x - self.x, self.player.y - self.y)
        contact_distance = self.radius + self.player.radius
        return distance <= contact_distance + DISTANCE_EPSILON or distance == 0

    def _update_facing(self, direction_x):
        if abs(direction_x) <= DISTANCE_EPSILON:
            return
        self.facing_left = direction_x < 0.0

    def draw(self):
        if not self._animation_enabled:
            if self.is_reviving:
                if self.grave_image is None:
                    raise RuntimeError("Reviving BasicEnemy requires a grave image")
                if self.draw_rectangle is None:
                    raise RuntimeError(
                        "BasicEnemy.draw requires a rectangle drawing function"
                    )
                x, y = self._screen_position or (self.x, self.y)
                self.grave_image.draw(x, y, self.radius * 2, self.radius * 2)
                return
            super().draw()
            return
        if self.is_reviving and not self.is_die_animating:
            if self.grave_image is None:
                raise RuntimeError("Reviving BasicEnemy requires a grave image")
            if self.draw_rectangle is None:
                raise RuntimeError(
                    "BasicEnemy.draw requires a rectangle drawing function"
                )
            x, y = self._screen_position or (self.x, self.y)
            self.grave_image.draw(x, y, self.radius * 2, self.radius * 2)
            return
        if self.is_alive and self.draw_rectangle is None:
            raise RuntimeError("BasicEnemy.draw requires a rectangle drawing function")
        x, y = self._screen_position or (self.x, self.y)
        size = self.radius * 2
        texture = getattr(self.animation_sheet, "texture", None)
        tinted_texture = self._apply_stat_tint(texture=texture)
        try:
            left, bottom, width, height = self.animation_frame_rect
            self.animation_sheet.clip_composite_draw(
                left,
                bottom,
                width,
                height,
                0.0,
                "h" if self.facing_left else "",
                x,
                y,
                size,
                size,
            )
        finally:
            self._restore_stat_tint(tinted_texture)
        if self.is_alive:
            self.draw_health_bar(x, y)


TANKER_ANIMATION_FRAME_BOXES = {
    TankerAnimation.WALK: (
        (33, 10, 80, 103),
        (32, 10, 78, 103),
        (30, 10, 82, 103),
        (39, 10, 72, 104),
        (43, 10, 67, 109),
        (42, 11, 68, 108),
        (44, 10, 66, 105),
        (38, 10, 74, 104),
        (37, 10, 73, 104),
        (36, 10, 75, 103),
        (37, 10, 75, 104),
        (37, 11, 74, 104),
        (39, 13, 72, 105),
        (39, 13, 72, 105),
        (38, 11, 73, 104),
        (33, 10, 80, 104),
    ),
    TankerAnimation.BASIC_ATTACK: (
        (33, 19, 80, 103),
        (32, 19, 74, 102),
        (32, 19, 72, 102),
        (31, 19, 75, 102),
        (32, 19, 76, 102),
        (36, 20, 92, 103),
        (40, 19, 92, 98),
        (34, 19, 97, 94),
        (33, 19, 94, 88),
        (32, 19, 92, 92),
        (35, 19, 75, 99),
        (37, 19, 70, 102),
        (38, 19, 79, 102),
        (37, 19, 77, 102),
        (35, 19, 78, 102),
        (34, 19, 78, 103),
    ),
    TankerAnimation.BULLET_HIT: (
        (33, 28, 80, 102),
        (32, 28, 76, 101),
        (37, 27, 72, 100),
        (36, 28, 76, 96),
        (36, 28, 81, 95),
        (36, 28, 82, 89),
        (36, 28, 82, 85),
        (36, 28, 82, 84),
        (38, 29, 80, 88),
        (42, 28, 69, 98),
        (39, 28, 72, 99),
        (37, 28, 74, 99),
        (38, 28, 74, 100),
        (38, 28, 73, 100),
        (36, 28, 77, 101),
        (34, 28, 79, 102),
    ),
    TankerAnimation.JUMP_ATTACK: (
        (32, 35, 81, 104),
        (30, 34, 83, 95),
        (29, 32, 86, 87),
        (30, 30, 85, 82),
        (33, 42, 83, 96),
        (33, 56, 80, 96),
        (33, 59, 84, 97),
        (34, 50, 82, 97),
        (27, 33, 88, 95),
        (26, 27, 88, 90),
        (9, 23, 119, 85),
        (15, 24, 109, 84),
        (26, 27, 91, 90),
        (30, 33, 86, 91),
        (35, 34, 78, 101),
        (34, 35, 78, 104),
    ),
    TankerAnimation.DIE: (
        (33, 42, 80, 104),
        (34, 40, 79, 103),
        (35, 36, 75, 101),
        (33, 35, 85, 87),
        (32, 35, 84, 77),
        (25, 33, 93, 66),
        (23, 33, 97, 57),
        (19, 32, 101, 56),
        (19, 32, 101, 54),
        (20, 32, 99, 57),
        (22, 31, 96, 63),
        (23, 32, 93, 77),
        (27, 32, 87, 77),
        (30, 33, 82, 76),
        (30, 34, 78, 63),
        (30, 35, 74, 62),
    ),
}


class TankerEnemy(Enemy):
    def __init__(
        self,
        x,
        y,
        image=None,
        player=None,
        draw_rectangle=None,
        animation_sheet=None,
    ):
        super().__init__(
            x,
            y,
            ENEMY_STATS[EnemyType.TANKER],
            image=image,
            player=player,
            draw_rectangle=draw_rectangle,
        )
        self.animation_sheet = animation_sheet
        self.facing_left = False
        self._animation_action = TankerAnimation.WALK
        self._animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = 0.0
        self._basic_attack_hit_done = False
        self._pending_attack_resume_elapsed = None
        self._jump_attack_center = None
        self._jump_attack_start_position = None
        self._jump_attack_hit_done = False
        self._jump_attack_spawn_grace_remaining = 0.0
        if (
            self.player is not None
            and self._distance_to_player()
            > TANKER_JUMP_ATTACK_TRIGGER_DISTANCE
        ):
            self._jump_attack_spawn_grace_remaining = (
                TANKER_JUMP_ATTACK_SPAWN_GRACE_SECONDS
            )

    @property
    def _animation_enabled(self):
        return _supports_animation_sheet(self.animation_sheet)

    @property
    def animation_frame_rect(self):
        left = self._animation_frame * TANKER_ANIMATION_FRAME_WIDTH
        bottom = TANKER_ANIMATION_SHEET_HEIGHT - (
            self._animation_action.row + 1
        ) * TANKER_ANIMATION_FRAME_HEIGHT
        return (
            left,
            bottom,
            TANKER_ANIMATION_FRAME_WIDTH,
            TANKER_ANIMATION_FRAME_HEIGHT,
        )

    @property
    def animation_frame_box(self):
        frames = TANKER_ANIMATION_FRAME_BOXES[self._animation_action]
        index = min(max(self._animation_frame, 0), len(frames) - 1)
        return frames[index]

    @property
    def is_basic_attack_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is TankerAnimation.BASIC_ATTACK
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_bullet_hit_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is TankerAnimation.BULLET_HIT
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_jump_attack_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is TankerAnimation.JUMP_ATTACK
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_hittable(self):
        if not super().is_hittable:
            return False
        return not (
            self.is_jump_attack_animating
            and TANKER_JUMP_ATTACK_WINDUP_SECONDS
            <= self._animation_elapsed
            < TANKER_JUMP_ATTACK_HIT_TIME
        )

    @property
    def jump_attack_warning(self):
        if (
            not self.is_jump_attack_animating
            or self._jump_attack_center is None
        ):
            return None
        if self._animation_elapsed < TANKER_JUMP_ATTACK_WINDUP_SECONDS:
            color = TANKER_JUMP_ATTACK_WARNING_YELLOW
        elif self._animation_elapsed < TANKER_JUMP_ATTACK_HIT_TIME:
            color = TANKER_JUMP_ATTACK_WARNING_RED
        else:
            return None
        center_x, center_y = self._jump_attack_center
        return center_x, center_y, TANKER_JUMP_ATTACK_RADIUS, *color

    @property
    def is_die_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is TankerAnimation.DIE
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_animation_busy(self):
        return (
            self.is_basic_attack_animating
            or self.is_bullet_hit_animating
            or self.is_jump_attack_animating
            or self.is_die_animating
        )

    def take_damage(self, amount, source=None):
        was_alive = self.is_alive
        defeated = super().take_damage(amount, source=source)
        if amount <= 0 or not was_alive:
            return defeated
        if defeated:
            if self._animation_enabled:
                self._set_animation(TankerAnimation.DIE, TANKER_DIE_SECONDS)
            return defeated
        if not self._animation_enabled:
            return defeated
        if self.is_basic_attack_animating:
            self._pending_attack_resume_elapsed = self._animation_elapsed
        self._set_animation(
            TankerAnimation.BULLET_HIT,
            TANKER_BULLET_HIT_SECONDS,
        )
        return defeated

    def update(self, delta_time):
        if not self._animation_enabled:
            super().update(delta_time)
            return
        if not self.is_alive:
            self._advance_animation(delta_time)
            return
        if self.player is None or self.player.is_defeated:
            self._advance_animation(delta_time)
            return
        distance_to_player = self._distance_to_player()
        spawn_grace_move_time = self._update_jump_attack_spawn_grace(
            distance_to_player,
            delta_time,
        )
        basic_attack_was_animating = self.is_basic_attack_animating
        jump_attack_was_animating = self.is_jump_attack_animating
        self._advance_animation(delta_time)
        if basic_attack_was_animating and not self.is_animation_busy:
            return
        if jump_attack_was_animating and not self.is_animation_busy:
            return
        if self.is_animation_busy:
            return
        self._update_attack_cooldown(delta_time)
        distance_to_player = self._distance_to_player()
        if distance_to_player > TANKER_JUMP_ATTACK_TRIGGER_DISTANCE:
            if spawn_grace_move_time <= 0.0:
                if self._jump_attack_spawn_grace_remaining > 0.0:
                    self._update_facing(self.player.x - self.x)
                    return
                self._begin_jump_attack()
                return
            touching = self._move_toward_player(spawn_grace_move_time)
            distance_to_player = self._distance_to_player()
            if distance_to_player > TANKER_JUMP_ATTACK_TRIGGER_DISTANCE:
                if self._jump_attack_spawn_grace_remaining <= 0.0:
                    self._begin_jump_attack()
                else:
                    self._update_facing(self.player.x - self.x)
                return
            self._jump_attack_spawn_grace_remaining = 0.0
            self._update_facing(self.player.x - self.x)
            if touching:
                self._begin_basic_attack(delta_time)
            return
        self._jump_attack_spawn_grace_remaining = 0.0
        touching = self._move_toward_player(delta_time)
        self._update_facing(self.player.x - self.x)
        if touching:
            self._begin_basic_attack(delta_time)

    def _set_animation(self, action, duration=0.0):
        if (
            self._animation_action is TankerAnimation.JUMP_ATTACK
            and action is not TankerAnimation.JUMP_ATTACK
        ):
            self._clear_jump_attack_state()
        self._animation_action = action
        self._animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = max(0.0, duration)

    def _advance_animation(self, delta_time):
        if self._animation_duration <= 0:
            self._advance_walk_animation(delta_time)
            return
        if self._animation_action is TankerAnimation.JUMP_ATTACK:
            self._advance_jump_attack_animation(delta_time)
            return
        self._animation_elapsed = min(
            self._animation_duration,
            self._animation_elapsed + delta_time,
        )
        frame_seconds = max(
            1e-9,
            self._animation_duration / TANKER_ANIMATION_FRAMES_PER_ACTION,
        )
        self._animation_frame = frame_from_elapsed(
            self._animation_elapsed,
            frame_seconds,
            TANKER_ANIMATION_FRAMES_PER_ACTION,
        )
        self._handle_animation_frame()
        if self._animation_elapsed >= self._animation_duration:
            self._finish_animation()

    def _advance_jump_attack_animation(self, delta_time):
        self._animation_elapsed = min(
            self._animation_duration,
            self._animation_elapsed + delta_time,
        )
        elapsed = self._animation_elapsed
        if elapsed < TANKER_JUMP_ATTACK_WINDUP_SECONDS:
            frame_seconds = (
                TANKER_JUMP_ATTACK_WINDUP_SECONDS
                / TANKER_JUMP_ATTACK_WINDUP_FRAMES
            )
            self._animation_frame = frame_from_elapsed(
                elapsed,
                frame_seconds,
                TANKER_JUMP_ATTACK_WINDUP_FRAMES,
            )
        elif elapsed < TANKER_JUMP_ATTACK_HIT_TIME:
            phase_elapsed = elapsed - TANKER_JUMP_ATTACK_WINDUP_SECONDS
            frame_seconds = (
                TANKER_JUMP_ATTACK_DIVE_SECONDS
                / TANKER_JUMP_ATTACK_DIVE_FRAMES
            )
            dive_frame = frame_from_elapsed(
                phase_elapsed,
                frame_seconds,
                TANKER_JUMP_ATTACK_DIVE_FRAMES,
            )
            self._animation_frame = (
                TANKER_JUMP_ATTACK_FRAME_DIVE_START + dive_frame
            )
            progress = min(
                phase_elapsed / TANKER_JUMP_ATTACK_DIVE_SECONDS,
                1.0,
            )
            self._set_jump_attack_progress(progress)
            if (
                not self._jump_attack_hit_done
                and dive_frame >= TANKER_JUMP_ATTACK_DIVE_FRAMES - 1
            ):
                self._apply_jump_attack_damage()
        else:
            self._set_jump_attack_progress(1.0)
            if not self._jump_attack_hit_done:
                self._apply_jump_attack_damage()
            phase_elapsed = elapsed - TANKER_JUMP_ATTACK_HIT_TIME
            frame_seconds = (
                TANKER_JUMP_ATTACK_RECOVERY_SECONDS
                / TANKER_JUMP_ATTACK_RECOVERY_FRAMES
            )
            recovery_frame = frame_from_elapsed(
                phase_elapsed,
                frame_seconds,
                TANKER_JUMP_ATTACK_RECOVERY_FRAMES,
            )
            self._animation_frame = (
                TANKER_JUMP_ATTACK_FRAME_RECOVERY_START
                + recovery_frame
            )
        if elapsed >= self._animation_duration:
            self._finish_animation()

    def _set_jump_attack_progress(self, progress):
        if (
            self._jump_attack_start_position is None
            or self._jump_attack_center is None
        ):
            return
        start_x, start_y = self._jump_attack_start_position
        center_x, center_y = self._jump_attack_center
        self.x = start_x + (center_x - start_x) * progress
        self.y = start_y + (center_y - start_y) * progress
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        game_world.refresh_spatial_position(self)

    def _clear_jump_attack_state(self):
        self._jump_attack_center = None
        self._jump_attack_start_position = None
        self._jump_attack_hit_done = False

    def _update_jump_attack_spawn_grace(self, distance, delta_time):
        if self._jump_attack_spawn_grace_remaining <= 0.0:
            return 0.0
        if distance <= TANKER_JUMP_ATTACK_TRIGGER_DISTANCE:
            self._jump_attack_spawn_grace_remaining = 0.0
            return 0.0
        move_time = min(
            max(delta_time, 0.0),
            self._jump_attack_spawn_grace_remaining,
        )
        self._jump_attack_spawn_grace_remaining -= move_time
        return move_time

    def _advance_walk_animation(self, delta_time):
        self._animation_frame, self._animation_elapsed = advance_looping_frame(
            self._animation_frame,
            self._animation_elapsed,
            delta_time,
            TANKER_ANIMATION_FRAME_SECONDS,
            TANKER_ANIMATION_FRAMES_PER_ACTION,
        )

    def _handle_animation_frame(self):
        if (
            self._animation_action is TankerAnimation.BASIC_ATTACK
            and not self._basic_attack_hit_done
            and self._animation_frame >= TANKER_BASIC_ATTACK_HIT_FRAME
        ):
            self._basic_attack_hit_done = True
            self._apply_melee_damage()

    def _finish_animation(self):
        finished_action = self._animation_action
        if finished_action is TankerAnimation.DIE:
            self._animation_duration = 0.0
            return
        if (
            finished_action is TankerAnimation.BULLET_HIT
            and self._pending_attack_resume_elapsed is not None
        ):
            elapsed = self._pending_attack_resume_elapsed
            self._pending_attack_resume_elapsed = None
            self._animation_action = TankerAnimation.BASIC_ATTACK
            self._animation_elapsed = elapsed
            self._animation_duration = self.attack_interval
            frame_seconds = max(
                1e-9,
                self._animation_duration / TANKER_ANIMATION_FRAMES_PER_ACTION,
            )
            self._animation_frame = frame_from_elapsed(
                elapsed,
                frame_seconds,
                TANKER_ANIMATION_FRAMES_PER_ACTION,
            )
            return
        self._set_animation(TankerAnimation.WALK)

    def _begin_basic_attack(self, delta_time):
        self._update_facing(self.player.x - self.x)
        self._basic_attack_hit_done = False
        self._set_animation(
            TankerAnimation.BASIC_ATTACK,
            self.attack_interval,
        )
        self._advance_animation(delta_time)

    def play_jump_attack(self, delta_time=0.0):
        """Start a jump attack at a random point near the player."""
        return self._begin_jump_attack(delta_time)

    def _begin_jump_attack(self, delta_time=0.0):
        if (
            not self._animation_enabled
            or not self.is_alive
            or self.player is None
            or self.player.is_defeated
            or self.is_animation_busy
        ):
            return False
        self._jump_attack_start_position = (self.x, self.y)
        self._jump_attack_center = self._choose_jump_attack_center()
        self._jump_attack_hit_done = False
        self._jump_attack_spawn_grace_remaining = 0.0
        self._pending_attack_resume_elapsed = None
        self._update_facing(self._jump_attack_center[0] - self.x)
        self._set_animation(
            TankerAnimation.JUMP_ATTACK,
            TANKER_JUMP_ATTACK_SECONDS,
        )
        if delta_time > 0.0:
            self._advance_animation(delta_time)
        return True

    def _choose_jump_attack_center(self):
        angle = random.uniform(0.0, math.tau)
        distance = random.uniform(0.0, TANKER_JUMP_ATTACK_TARGET_RADIUS)
        return (
            self.player.x + math.cos(angle) * distance,
            self.player.y + math.sin(angle) * distance,
        )

    def _apply_jump_attack_damage(self):
        if self._jump_attack_hit_done:
            return
        self._jump_attack_hit_done = True
        if self.player is None or self.player.is_defeated:
            return
        if self._jump_attack_center is None:
            return
        center_x, center_y = self._jump_attack_center
        if math.hypot(self.player.x - center_x, self.player.y - center_y) > (
            TANKER_JUMP_ATTACK_RADIUS + DISTANCE_EPSILON
        ):
            return
        self.player.take_damage(self.attack_damage)
        self._attack_cooldown_remaining = self.attack_interval

    def _apply_melee_damage(self):
        if self.player is None or self.player.is_defeated:
            return
        if not self._is_in_attack_range():
            return
        self.player.take_damage(self.attack_damage)
        self._attack_cooldown_remaining = self.attack_interval

    def _distance_to_player(self):
        if self.player is None:
            return math.inf
        return math.hypot(self.player.x - self.x, self.player.y - self.y)

    def _is_touching_player(self):
        distance = math.hypot(self.player.x - self.x, self.player.y - self.y)
        contact_distance = self.radius + self.player.radius
        return distance <= contact_distance + DISTANCE_EPSILON or distance == 0

    def _update_facing(self, direction_x):
        if abs(direction_x) <= DISTANCE_EPSILON:
            return
        self.facing_left = direction_x < 0.0

    def draw(self):
        if not self._animation_enabled:
            super().draw()
            return
        if self.is_alive and self.draw_rectangle is None:
            raise RuntimeError(
                "TankerEnemy.draw requires a rectangle drawing function"
            )
        x, y = self._screen_position or (self.x, self.y)
        size = self.radius * 2
        texture = getattr(self.animation_sheet, "texture", None)
        tinted_texture = self._apply_stat_tint(texture=texture)
        try:
            left, bottom, _, _ = self.animation_frame_rect
            offset_x, offset_y, box_width, box_height = (
                self.animation_frame_box
            )
            scale_x = size / TANKER_ANIMATION_FRAME_WIDTH
            scale_y = size / TANKER_ANIMATION_FRAME_HEIGHT
            draw_width = box_width * scale_x
            draw_height = box_height * scale_y
            if self.facing_left:
                dest_x = (
                    x
                    - size / 2
                    + (
                        TANKER_ANIMATION_FRAME_WIDTH
                        - offset_x
                        - box_width
                    )
                    * scale_x
                    + draw_width / 2
                )
                flip = "h"
            else:
                dest_x = x - size / 2 + offset_x * scale_x + draw_width / 2
                flip = ""
            dest_y = y - size / 2 + offset_y * scale_y + draw_height / 2
            self.animation_sheet.clip_composite_draw(
                left + offset_x,
                bottom + offset_y,
                box_width,
                box_height,
                0.0,
                flip,
                dest_x,
                dest_y,
                draw_width,
                draw_height,
            )
        finally:
            self._restore_stat_tint(tinted_texture)
        if self.is_alive:
            self.draw_health_bar(x, y)


class AssassinEnemy(Enemy):
    FADE_DISTANCE = 350.0
    HEALTH_BAR_DISTANCE = 200.0
    HIT_FLASH_DURATION_SECONDS = 0.2
    ATTACK_LENGTH = 400.0
    PREPARE_DURATION_SECONDS = 0.8
    # 방향이 확정된 뒤 실제 공격까지 0.3초가 남도록 추적 시간을 늘린다.
    STRAIGHT_ATTACK_LOCK_DURATION_SECONDS = 0.3
    TRACK_DURATION_SECONDS = (
        PREPARE_DURATION_SECONDS - STRAIGHT_ATTACK_LOCK_DURATION_SECONDS
    )
    STRAIGHT_ATTACK_INTERVAL_MIN_SECONDS = 0.5
    STRAIGHT_ATTACK_INTERVAL_MAX_SECONDS = 2.5
    STRIKE_VISIBLE_SECONDS = 0.2
    STRIKE_WIDTH = 5.0
    BASIC_ATTACK_HIT_FRAME = ASSASSIN_BASIC_ATTACK_HIT_FRAME
    STRAIGHT_ATTACK_FIRE_FRAME = ASSASSIN_STRAIGHT_ATTACK_FIRE_FRAME

    def __init__(
        self,
        x,
        y,
        image=None,
        player=None,
        draw_rectangle=None,
        animation_sheet=None,
    ):
        super().__init__(
            x,
            y,
            ENEMY_STATS[EnemyType.ASSASSIN],
            image=image,
            player=player,
            draw_rectangle=draw_rectangle,
        )
        # 암살자는 다른 적과 충돌하지 않고, 다른 적도 암살자를 피하지 않는다.
        self._uses_spatial_collision = False
        self._checks_enemy_collisions = False
        self.animation_sheet = animation_sheet
        self._hit_flash_remaining = 0.0
        self._attack_prepare_remaining = 0.0
        self._attack_direction = (1.0, 0.0)
        self._strike_remaining = 0.0
        self._strike_origin = (self.x, self.y)
        self._strike_direction = self._attack_direction
        self.facing_left = False
        self._pending_bullet_hit = False
        self._pending_straight_resume_elapsed = None
        self._basic_attack_hit_done = False
        self._straight_attack_fired = False
        self.reset_animation()

    @property
    def distance_to_player(self):
        if self.player is None:
            return 0.0
        return math.hypot(self.player.x - self.x, self.player.y - self.y)

    @property
    def animation_frame_rect(self):
        left = self.animation_frame * ASSASSIN_ANIMATION_FRAME_WIDTH
        sheet_height = getattr(
            self.animation_sheet,
            "h",
            ASSASSIN_ANIMATION_SHEET_HEIGHT,
        )
        if not isinstance(sheet_height, (int, float)):
            sheet_height = ASSASSIN_ANIMATION_SHEET_HEIGHT
        bottom = sheet_height - (
            self.animation_action.row + 1
        ) * ASSASSIN_ANIMATION_FRAME_HEIGHT
        return (
            left,
            bottom,
            ASSASSIN_ANIMATION_FRAME_WIDTH,
            ASSASSIN_ANIMATION_FRAME_HEIGHT,
        )

    @property
    def is_basic_attack_animating(self):
        return (
            self.animation_action is AssassinAnimation.BASIC_ATTACK
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_bullet_hit_animating(self):
        return (
            self.animation_action is AssassinAnimation.BULLET_HIT
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_straight_attack_animating(self):
        return (
            self.animation_action is AssassinAnimation.STRAIGHT_ATTACK
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_die_animating(self):
        return (
            self.animation_action is AssassinAnimation.DIE
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_animation_busy(self):
        return (
            self.is_basic_attack_animating
            or self.is_bullet_hit_animating
            or self.is_straight_attack_animating
            or self.is_die_animating
        )

    @property
    def is_attack_visible(self):
        return (
            self.is_preparing_attack
            or self.is_strike_visible
            or self.is_basic_attack_animating
            or self.is_straight_attack_animating
        )

    @property
    def opacity_alpha(self):
        # 체력바가 보이거나 공격/피격/죽음 연출 중에는 암살자도 완전히 드러낸다.
        if (
            self.is_attack_visible
            or self.is_bullet_hit_animating
            or self.is_die_animating
            or self._hit_flash_remaining > 0
            or self.health_bar_alpha > 0
        ):
            return 255
        opacity = min(
            max(1.0 - self.distance_to_player / self.FADE_DISTANCE, 0.0),
            1.0,
        )
        return round(opacity * 255)

    @property
    def health_bar_alpha(self):
        if (
            self.is_attack_visible
            or self.is_die_animating
            or self.distance_to_player <= self.HEALTH_BAR_DISTANCE
            or self._hit_flash_remaining > 0
        ):
            return 255
        return 0

    def take_damage(self, amount, source=None):
        was_alive = self.is_alive
        defeated = super().take_damage(amount, source=source)
        if amount <= 0 or not was_alive:
            return defeated
        self._hit_flash_remaining = self.HIT_FLASH_DURATION_SECONDS
        if defeated:
            self._pending_bullet_hit = False
            self._pending_straight_resume_elapsed = None
            self._basic_attack_hit_done = True
            self._straight_attack_fired = True
            self._set_animation(AssassinAnimation.DIE, ASSASSIN_DIE_SECONDS)
            return True
        if self.is_basic_attack_animating or self.is_straight_attack_animating:
            interrupted_elapsed = self._animation_elapsed
            was_straight = self.is_straight_attack_animating
            will_resume_straight = was_straight and not self._straight_attack_fired
            self._pending_bullet_hit = False
            self._pending_straight_resume_elapsed = (
                interrupted_elapsed if will_resume_straight else None
            )
            if self.is_basic_attack_animating:
                self._basic_attack_hit_done = True
            self._set_animation(
                AssassinAnimation.BULLET_HIT,
                ASSASSIN_BULLET_HIT_SECONDS,
            )
            return False
        self._set_animation(AssassinAnimation.BULLET_HIT, ASSASSIN_BULLET_HIT_SECONDS)
        return False

    @property
    def is_fully_visible(self):
        if self.player is None:
            return False
        return self.health_bar_alpha > 0

    @property
    def can_start_straight_attack(self):
        # 피격 플래시로 노출된 것만으로는 직선 공격을 시작하지 않는다.
        # 플레이어가 암살자를 희미하게라도 인식할 수 있는 범위에서부터 계산한다.
        if self.player is None:
            return False
        return self.distance_to_player <= self.FADE_DISTANCE

    @property
    def is_preparing_attack(self):
        return self._attack_prepare_remaining > 0

    @property
    def attack_prepare_progress(self):
        if not self.is_preparing_attack:
            return 0.0
        return min(
            1.0,
            1.0 - self._attack_prepare_remaining / self.PREPARE_DURATION_SECONDS,
        )

    @property
    def attack_direction(self):
        return self._attack_direction

    @property
    def is_strike_visible(self):
        return self._strike_remaining > 0

    def update(self, delta_time):
        self._hit_flash_remaining = max(
            0.0,
            self._hit_flash_remaining - delta_time,
        )
        if (
            self.player is not None
            and self.is_alive
            and not self.player.is_defeated
        ):
            if not self.is_animation_busy:
                self._update_attack_cooldown(delta_time)
            self._strike_remaining = max(0.0, self._strike_remaining - delta_time)
        basic_attack_was_animating = self.is_basic_attack_animating
        self._advance_animation(delta_time)
        if self.player is None or not self.is_alive or self.player.is_defeated:
            return
        if basic_attack_was_animating and not self.is_animation_busy:
            return

        if self.is_preparing_attack:
            self._advance_attack_preparation(delta_time)
            return

        if self.is_animation_busy:
            return

        if self._is_in_attack_range():
            self.velocity_x = 0.0
            self.velocity_y = 0.0
            self._begin_basic_attack(delta_time)
            return

        if self.can_start_straight_attack and self._attack_cooldown_remaining <= 0:
            self._begin_straight_attack(delta_time)
            return
        self._move_toward_player(delta_time)
        if math.hypot(self.velocity_x, self.velocity_y) > 0:
            self._update_facing(self.velocity_x, self.velocity_y)

    def reset_animation(self):
        self.animation_action = AssassinAnimation.WALK
        self.animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = 0.0
        self._pending_bullet_hit = False
        self._basic_attack_hit_done = False
        self._straight_attack_fired = False

    def _set_animation(self, action, duration=0.0):
        self.animation_action = action
        self.animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = max(0.0, duration)

    def _advance_animation(self, delta_time):
        if self._animation_duration <= 0:
            self._advance_walk_animation(delta_time)
            return
        self._animation_elapsed = min(
            self._animation_duration,
            self._animation_elapsed + delta_time,
        )
        frame_seconds = max(
            1e-9,
            self._animation_duration / ASSASSIN_ANIMATION_FRAMES_PER_ACTION,
        )
        self.animation_frame = frame_from_elapsed(
            self._animation_elapsed,
            frame_seconds,
            ASSASSIN_ANIMATION_FRAMES_PER_ACTION,
        )
        self._handle_animation_frame()
        if self._animation_elapsed >= self._animation_duration:
            self._finish_animation()

    def _advance_walk_animation(self, delta_time):
        self.animation_frame, self._animation_elapsed = advance_looping_frame(
            self.animation_frame,
            self._animation_elapsed,
            delta_time,
            ASSASSIN_ANIMATION_FRAME_SECONDS,
            ASSASSIN_ANIMATION_FRAMES_PER_ACTION,
        )

    def _handle_animation_frame(self):
        if (
            self.animation_action is AssassinAnimation.BASIC_ATTACK
            and not self._basic_attack_hit_done
            and self.animation_frame >= self.BASIC_ATTACK_HIT_FRAME
        ):
            self._basic_attack_hit_done = True
            self._apply_melee_damage()
            return
        if (
            self.animation_action is AssassinAnimation.STRAIGHT_ATTACK
            and not self._straight_attack_fired
            and self.animation_frame >= self.STRAIGHT_ATTACK_FIRE_FRAME
            and self._attack_prepare_remaining <= 0
        ):
            self._fire_strike()

    def _finish_animation(self):
        finished_action = self.animation_action
        if finished_action is AssassinAnimation.DIE:
            self._animation_duration = 0.0
            return
        if (
            finished_action is AssassinAnimation.BULLET_HIT
            and self._pending_straight_resume_elapsed is not None
        ):
            elapsed = self._pending_straight_resume_elapsed
            self._pending_straight_resume_elapsed = None
            self.animation_action = AssassinAnimation.STRAIGHT_ATTACK
            self.animation_frame = frame_from_elapsed(
                elapsed,
                ASSASSIN_ANIMATION_FRAME_SECONDS,
                ASSASSIN_ANIMATION_FRAMES_PER_ACTION,
            )
            self._animation_elapsed = elapsed
            self._animation_duration = ASSASSIN_STRAIGHT_ATTACK_SECONDS
            return
        if self._pending_bullet_hit:
            self._pending_bullet_hit = False
            self._set_animation(
                AssassinAnimation.BULLET_HIT,
                ASSASSIN_BULLET_HIT_SECONDS,
            )
            return
        self._set_animation(AssassinAnimation.WALK)

    def _update_facing(self, direction_x, direction_y):
        if abs(direction_x) <= DISTANCE_EPSILON:
            return
        self.facing_left = direction_x < 0.0

    def _begin_basic_attack(self, delta_time):
        self._aim_at_player()
        self._basic_attack_hit_done = False
        self._set_animation(
            AssassinAnimation.BASIC_ATTACK,
            ASSASSIN_BASIC_ATTACK_SECONDS,
        )
        self._advance_animation(delta_time)

    def _apply_melee_damage(self):
        if self.player is None or self.player.is_defeated:
            return
        if not self._is_in_basic_attack_hit_range():
            return
        self.player.take_damage(self.attack_damage)
        self._attack_cooldown_remaining = self.attack_interval

    def _begin_straight_attack(self, delta_time):
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        self._aim_at_player()
        self._attack_prepare_remaining = self.PREPARE_DURATION_SECONDS
        self._straight_attack_fired = False
        self._set_animation(
            AssassinAnimation.STRAIGHT_ATTACK,
            ASSASSIN_STRAIGHT_ATTACK_SECONDS,
        )
        self._advance_attack_preparation(delta_time)
        self._advance_animation(delta_time)

    def _is_touching_player(self):
        distance = math.hypot(self.player.x - self.x, self.player.y - self.y)
        contact_distance = self.radius + self.player.radius
        return distance <= contact_distance + DISTANCE_EPSILON or distance == 0

    def _is_in_basic_attack_hit_range(self):
        return self._is_in_attack_range()

    def _advance_attack_preparation(self, delta_time):
        elapsed = self.PREPARE_DURATION_SECONDS - self._attack_prepare_remaining
        if elapsed < self.TRACK_DURATION_SECONDS:
            self._aim_at_player()
        self._attack_prepare_remaining = max(
            0.0,
            self._attack_prepare_remaining - delta_time,
        )
        if (
            self._attack_prepare_remaining <= 0
            and self.animation_action is AssassinAnimation.STRAIGHT_ATTACK
            and self.animation_frame >= self.STRAIGHT_ATTACK_FIRE_FRAME
        ):
            self._fire_strike()

    def _aim_at_player(self):
        direction_x = self.player.x - self.x
        direction_y = self.player.y - self.y
        distance = math.hypot(direction_x, direction_y)
        if distance <= 0:
            return
        self._attack_direction = (direction_x / distance, direction_y / distance)
        self._update_facing(direction_x, direction_y)

    def _strike_end(self):
        origin_x, origin_y = self._strike_origin
        direction_x, direction_y = self._strike_direction
        return (
            origin_x + direction_x * self.ATTACK_LENGTH,
            origin_y + direction_y * self.ATTACK_LENGTH,
        )

    def _fire_strike(self):
        if self._straight_attack_fired:
            return
        self._straight_attack_fired = True
        self._strike_origin = (self.x, self.y)
        self._strike_direction = self._attack_direction
        self._strike_remaining = self.STRIKE_VISIBLE_SECONDS
        self._attack_cooldown_remaining = random.uniform(
            self.STRAIGHT_ATTACK_INTERVAL_MIN_SECONDS,
            self.STRAIGHT_ATTACK_INTERVAL_MAX_SECONDS,
        )
        end_x, end_y = self._strike_end()
        if self._player_on_strike_line(end_x, end_y):
            self.player.take_damage(self.attack_damage)
        self.x = end_x
        self.y = end_y
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        game_world.refresh_spatial_position(self)

    def _player_on_strike_line(self, end_x, end_y):
        origin_x, origin_y = self._strike_origin
        distance = Enemy._distance_to_segment(
            self.player.x,
            self.player.y,
            origin_x,
            origin_y,
            end_x,
            end_y,
        )
        return distance <= self.player.radius + self.STRIKE_WIDTH / 2.0

    def _draw_strike_line(self, screen_x, screen_y, direction, color):
        direction_x, direction_y = direction
        end_x = screen_x + direction_x * self.ATTACK_LENGTH
        end_y = screen_y + direction_y * self.ATTACK_LENGTH
        length = math.hypot(direction_x, direction_y)
        if length == 0:
            pico2d.draw_line(screen_x, screen_y, end_x, end_y, *color, 255)
            return
        perpendicular_x = -direction_y / length
        perpendicular_y = direction_x / length
        half_offset = int((self.STRIKE_WIDTH - 1) / 2.0)
        for offset in range(-half_offset, half_offset + 1):
            offset_x = perpendicular_x * offset
            offset_y = perpendicular_y * offset
            pico2d.draw_line(
                screen_x + offset_x,
                screen_y + offset_y,
                end_x + offset_x,
                end_y + offset_y,
                *color,
                255,
            )

    def draw(self):
        clip_composite_draw = getattr(
            self.animation_sheet,
            "clip_composite_draw",
            None,
        )
        if not callable(clip_composite_draw):
            clip_composite_draw = None
        source = self.animation_sheet if clip_composite_draw is not None else self.image
        if source is None:
            raise RuntimeError("AssassinEnemy.draw requires a loaded enemy image")
        if self.draw_rectangle is None:
            raise RuntimeError(
                "AssassinEnemy.draw requires a rectangle drawing function"
            )

        alpha = self.opacity_alpha
        if alpha == 0:
            return

        texture = getattr(source, "texture", None)
        if texture is None:
            raise RuntimeError("AssassinEnemy.draw requires a texture")
        if pico2d.SDL_SetTextureBlendMode(
            texture,
            pico2d.SDL_BLENDMODE_BLEND,
        ) != 0:
            raise RuntimeError(
                "Unable to enable assassin sprite blending: {}".format(
                    pico2d.SDL_GetError()
                )
            )
        if pico2d.SDL_SetTextureAlphaMod(texture, alpha) != 0:
            raise RuntimeError(
                "Unable to set assassin sprite opacity: {}".format(
                    pico2d.SDL_GetError()
                )
            )

        x, y = self._screen_position or (self.x, self.y)
        size = self.radius * 2 * ASSASSIN_SPRITE_SCALE
        tinted_texture = self._apply_stat_tint(texture=texture)
        try:
            if clip_composite_draw is not None:
                left, bottom, width, height = self.animation_frame_rect
                clip_composite_draw(
                    left,
                    bottom,
                    width,
                    height,
                    0.0,
                    "h" if self.facing_left else "",
                    x,
                    y,
                    size,
                    size,
                )
            else:
                source.draw(x, y, size, size)

        finally:
            self._restore_stat_tint(tinted_texture)
            if pico2d.SDL_SetTextureAlphaMod(texture, 255) != 0:
                raise RuntimeError(
                    "Unable to restore assassin sprite opacity: {}".format(
                        pico2d.SDL_GetError()
                    )
                )
        health_bar_alpha = self.health_bar_alpha
        if health_bar_alpha > 0:
            self.draw_health_bar(x, y, health_bar_alpha)

        if self.is_preparing_attack:
            locked = self.attack_prepare_progress >= (
                self.TRACK_DURATION_SECONDS / self.PREPARE_DURATION_SECONDS
            )
            color = (255, 70, 60) if locked else (255, 200, 60)
            self._draw_strike_line(x, y, self._attack_direction, color)
        if self.is_strike_visible:
            origin_x, origin_y = self._strike_origin
            line_x = x + (origin_x - self.x)
            line_y = y + (origin_y - self.y)
            self._draw_strike_line(
                line_x,
                line_y,
                self._strike_direction,
                (255, 245, 150),
            )


class ArcherEnemy(Enemy):
    CHARGE_SPEED_MULTIPLIER = 2
    WARNING_DURATION_SECONDS = 15.0 / 60.0
    ARROW_MAX_DISTANCE = 1200.0

    def __init__(
        self,
        x,
        y,
        image=None,
        player=None,
        draw_rectangle=None,
        arrow_image=None,
        animation_sheet=None,
    ):
        super().__init__(
            x,
            y,
            ENEMY_STATS[EnemyType.ARCHER],
            image=image,
            player=player,
            draw_rectangle=draw_rectangle,
        )
        self.attack_charge = 0.0
        self._attack_charge_elapsed = 0.0
        self.attack_warning_remaining = 0.0
        self.arrow_image = arrow_image
        self.animation_sheet = animation_sheet
        self.facing_left = False
        self.animation_action = ArcherAnimation.WALK
        self.animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = 0.0
        self._attack_fire_elapsed = None

    @property
    def is_attack_warning(self):
        return self.attack_warning_remaining > 0

    @property
    def _animation_enabled(self):
        return _supports_animation_sheet(self.animation_sheet)

    @property
    def animation_frame_rect(self):
        sheet_height = getattr(
            self.animation_sheet,
            "h",
            ARCHER_ANIMATION_SHEET_HEIGHT,
        )
        if not isinstance(sheet_height, (int, float)):
            sheet_height = ARCHER_ANIMATION_SHEET_HEIGHT
        left = self.animation_frame * ARCHER_ANIMATION_FRAME_WIDTH
        bottom = sheet_height - (
            self.animation_action.row + 1
        ) * ARCHER_ANIMATION_FRAME_HEIGHT
        return (
            left,
            bottom,
            ARCHER_ANIMATION_FRAME_WIDTH,
            ARCHER_ANIMATION_FRAME_HEIGHT,
        )

    @property
    def is_attack_animating(self):
        return (
            self._animation_enabled
            and self.animation_action is ArcherAnimation.ATTACK
        )

    @property
    def is_bullet_hit_animating(self):
        return (
            self._animation_enabled
            and self.animation_action is ArcherAnimation.HIT
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_die_animating(self):
        return (
            self._animation_enabled
            and self.animation_action is ArcherAnimation.DIE
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_animation_busy(self):
        return self.is_bullet_hit_animating or self.is_die_animating

    def take_damage(self, amount, source=None):
        was_alive = self.is_alive
        defeated = super().take_damage(amount, source=source)
        if amount <= 0 or not was_alive:
            return defeated
        if defeated:
            if self._animation_enabled:
                self._attack_fire_elapsed = None
                self._set_animation(
                    ArcherAnimation.DIE,
                    ARCHER_DIE_SECONDS,
                )
            return defeated
        if self._animation_enabled:
            self._set_animation(
                ArcherAnimation.HIT,
                ARCHER_BULLET_HIT_SECONDS,
            )
        return defeated

    def update(self, delta_time):
        if not self._animation_enabled:
            self._update_legacy(delta_time)
            return
        if not self.is_alive:
            self._advance_fixed_animation(delta_time)
            return
        if self.player is None or self.player.is_defeated:
            self._advance_walk_animation(delta_time)
            return
        if self.is_bullet_hit_animating:
            self._advance_fixed_animation(delta_time)
            return
        if self._attack_fire_elapsed is not None:
            self._advance_fire_animation(delta_time)
            self._update_facing()
            return

        charge_duration = (
            self.attack_interval / self.CHARGE_SPEED_MULTIPLIER
        )
        distance_x = self.player.x - self.x
        distance_y = self.player.y - self.y
        distance = math.hypot(distance_x, distance_y)
        if distance > self.stats.attack_range + DISTANCE_EPSILON:
            if not self.is_attack_warning and self.attack_charge > 0:
                self._attack_charge_elapsed = max(
                    0.0,
                    self._attack_charge_elapsed - delta_time,
                )
                self.attack_charge = (
                    self._attack_charge_elapsed / charge_duration
                )
            elif self.is_attack_warning:
                if self._advance_attack_warning(delta_time):
                    self._begin_fire_animation()
            if distance > 0:
                travel_distance = min(
                    self.move_speed * delta_time,
                    distance - self.stats.attack_range,
                )
                self.move_towards(
                    self.player.x,
                    self.player.y,
                    travel_distance,
                )
            self._update_facing()
            self._advance_walk_animation(delta_time)
            self._sync_attack_animation()
            return
        if self.is_attack_warning:
            if self._advance_attack_warning(delta_time):
                self._begin_fire_animation()
            self._update_facing()
            self._sync_attack_animation()
            return
        self._attack_charge_elapsed += delta_time
        self.attack_charge = min(
            1.0,
            self._attack_charge_elapsed / charge_duration,
        )
        if self._attack_charge_elapsed >= charge_duration:
            self.attack_charge = 1.0
            self.attack_warning_remaining = self.WARNING_DURATION_SECONDS
        self._update_facing()
        self._sync_attack_animation()

    def _update_legacy(self, delta_time):
        """시트가 없을 때 사용하는 기존 공격 로직."""
        if self.player is None or not self.is_alive or self.player.is_defeated:
            return
        charge_duration = (
            self.attack_interval / self.CHARGE_SPEED_MULTIPLIER
        )
        self._update_facing()
        distance = math.hypot(self.player.x - self.x, self.player.y - self.y)
        if distance > self.stats.attack_range + DISTANCE_EPSILON:
            if not self.is_attack_warning and self.attack_charge > 0:
                self._attack_charge_elapsed = max(
                    0.0,
                    self._attack_charge_elapsed - delta_time,
                )
                self.attack_charge = (
                    self._attack_charge_elapsed / charge_duration
                )
            elif self.is_attack_warning:
                self._advance_attack_warning(delta_time)
            if distance > 0:
                travel_distance = min(
                    self.move_speed * delta_time,
                    distance - self.stats.attack_range,
                )
                self.move_towards(
                    self.player.x,
                    self.player.y,
                    travel_distance,
                )
            return
        if self.is_attack_warning:
            self._advance_attack_warning(delta_time)
            return
        self._attack_charge_elapsed += delta_time
        self.attack_charge = min(
            1.0,
            self._attack_charge_elapsed / charge_duration,
        )
        if self._attack_charge_elapsed >= charge_duration:
            self.attack_charge = 1.0
            self.attack_warning_remaining = self.WARNING_DURATION_SECONDS

    def _update_facing(self):
        if self.player is None:
            return
        direction_x = self.player.x - self.x
        if abs(direction_x) <= DISTANCE_EPSILON:
            return
        self.facing_left = direction_x < 0.0

    def _advance_attack_warning(self, delta_time):
        self.attack_warning_remaining = max(
            0.0,
            self.attack_warning_remaining - delta_time,
        )
        if self.attack_warning_remaining > 0:
            return False
        game_world.add_object(
            Arrow(
                self.x,
                self.y,
                self.player.x,
                self.player.y,
                self.arrow_image,
                target=self.player,
                damage=self.attack_damage,
                max_distance=self.ARROW_MAX_DISTANCE,
            ),
            depth=2,
        )
        self.attack_charge = 0.0
        self._attack_charge_elapsed = 0.0
        return True

    def _set_animation(self, action, duration=0.0):
        self.animation_action = action
        self.animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = max(0.0, duration)

    def _switch_action(self, action):
        if self.animation_action is action:
            return
        self.animation_action = action
        self.animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = 0.0

    def _begin_fire_animation(self):
        self._attack_fire_elapsed = 0.0
        self._sync_attack_animation()

    def _sync_attack_animation(self):
        if self._attack_fire_elapsed is not None:
            frame = ARCHER_ATTACK_FIRE_FIRST_FRAME + frame_from_elapsed(
                self._attack_fire_elapsed,
                ARCHER_ANIMATION_FRAME_SECONDS,
                ARCHER_ANIMATION_FRAMES_PER_ACTION
                - ARCHER_ATTACK_FIRE_FIRST_FRAME,
            )
            self._switch_action(ArcherAnimation.ATTACK)
            self.animation_frame = frame
            return
        if self.is_attack_warning:
            self._switch_action(ArcherAnimation.ATTACK)
            self.animation_frame = ARCHER_ATTACK_WARNING_FRAME
            return
        if self.attack_charge > 0:
            frame = frame_from_elapsed(
                self.attack_charge * ARCHER_ATTACK_CHARGE_FRAMES,
                1.0,
                ARCHER_ATTACK_CHARGE_FRAMES,
            )
            self._switch_action(ArcherAnimation.ATTACK)
            self.animation_frame = frame
            return
        self._switch_action(ArcherAnimation.WALK)

    def _advance_walk_animation(self, delta_time):
        if self.animation_action is not ArcherAnimation.WALK:
            return
        self.animation_frame, self._animation_elapsed = advance_looping_frame(
            self.animation_frame,
            self._animation_elapsed,
            delta_time,
            ARCHER_ANIMATION_FRAME_SECONDS,
            ARCHER_ANIMATION_FRAMES_PER_ACTION,
        )

    def _advance_fixed_animation(self, delta_time):
        if self._animation_duration <= 0:
            return
        self._animation_elapsed = min(
            self._animation_duration,
            self._animation_elapsed + delta_time,
        )
        frame_seconds = max(
            1e-9,
            self._animation_duration / ARCHER_ANIMATION_FRAMES_PER_ACTION,
        )
        self.animation_frame = frame_from_elapsed(
            self._animation_elapsed,
            frame_seconds,
            ARCHER_ANIMATION_FRAMES_PER_ACTION,
        )
        if self._animation_elapsed >= self._animation_duration:
            self._finish_animation()

    def _advance_fire_animation(self, delta_time):
        self._attack_fire_elapsed += delta_time
        if self._attack_fire_elapsed >= ARCHER_ATTACK_FIRE_SECONDS:
            self._attack_fire_elapsed = None
            self._switch_action(ArcherAnimation.WALK)
            return
        self._sync_attack_animation()

    def _finish_animation(self):
        if self.animation_action is ArcherAnimation.DIE:
            self._animation_duration = 0.0
            return
        if self.animation_action is ArcherAnimation.HIT:
            self._sync_attack_animation()
            return
        self._switch_action(ArcherAnimation.WALK)

    def draw(self):
        if self.draw_rectangle is None:
            raise RuntimeError("ArcherEnemy.draw requires a rectangle drawing function")
        x, y = self._screen_position or (self.x, self.y)
        if not self._animation_enabled:
            super().draw()
        else:
            size = self.radius * 2
            texture = getattr(self.animation_sheet, "texture", None)
            tinted_texture = self._apply_stat_tint(texture=texture)
            try:
                left, bottom, width, height = self.animation_frame_rect
                self.animation_sheet.clip_composite_draw(
                    left,
                    bottom,
                    width,
                    height,
                    0.0,
                    "h" if self.facing_left else "",
                    x,
                    y,
                    size,
                    size,
                )
            finally:
                self._restore_stat_tint(tinted_texture)
            if self.is_alive:
                self.draw_health_bar(x, y)
        bar_width = self.radius * 2
        bar_left = x - self.radius
        bar_bottom = y + self.radius + 18
        color = (255, 220, 40) if self.is_attack_warning else (80, 200, 255)
        self.draw_rectangle(
            bar_left,
            bar_bottom,
            bar_left + bar_width * self.attack_charge,
            bar_bottom + 6,
            *color,
            255,
            True,
        )


class ExplosiveEnemy(Enemy):
    PLAYER_ATTACK_RADIUS = 300.0
    DEATH_EXPLOSION_RADIUS = 300.0
    SELF_DETONATION_RANGE_COLOR = (255, 80, 40, 160)

    def __init__(
        self,
        x,
        y,
        image=None,
        player=None,
        draw_rectangle=None,
        on_explode=None,
        draw_circle=None,
        animation_sheet=None,
        on_explosion_effect=None,
    ):
        super().__init__(
            x,
            y,
            ENEMY_STATS[EnemyType.EXPLOSIVE],
            image=image,
            player=player,
            draw_rectangle=draw_rectangle,
        )
        self.on_explode = on_explode
        self.on_explosion_effect = on_explosion_effect
        self.draw_circle = draw_circle
        self.animation_sheet = animation_sheet
        self.facing_left = False
        self._animation_action = ExplosiveAnimation.WALK
        self._animation_frame = 0
        self._animation_elapsed = 0.0
        self._animation_duration = 0.0
        self._attack_hit_done = False
        self._die_explosion_done = False
        self._killed_by_player = False
        self._pending_attack_resume_elapsed = None
        self._detonation_origin = None
        self._legacy_explosion_remaining = 0.0
        self._legacy_pending_explosion = None
        self._set_animation(
            ExplosiveAnimation.WALK,
            EXPLOSIVE_WALK_FRAME_SECONDS * EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION,
        )

    @property
    def _animation_enabled(self):
        return _supports_animation_sheet(self.animation_sheet)

    @property
    def animation_frame_rect(self):
        left = self._animation_frame * EXPLOSIVE_ANIMATION_FRAME_WIDTH
        bottom = EXPLOSIVE_ANIMATION_SHEET_HEIGHT - (
            self._animation_action.row + 1
        ) * EXPLOSIVE_ANIMATION_FRAME_HEIGHT
        return (
            left,
            bottom,
            EXPLOSIVE_ANIMATION_FRAME_WIDTH,
            EXPLOSIVE_ANIMATION_FRAME_HEIGHT,
        )

    @property
    def is_attack_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is ExplosiveAnimation.BASIC_ATTACK
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_bullet_hit_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is ExplosiveAnimation.BULLET_HIT
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_die_animating(self):
        return (
            self._animation_enabled
            and self._animation_action is ExplosiveAnimation.DIE
            and self._animation_duration > 0
            and self._animation_elapsed < self._animation_duration
        )

    @property
    def is_animation_busy(self):
        return (
            self.is_attack_animating
            or self.is_bullet_hit_animating
            or self.is_die_animating
        )

    @property
    def is_hittable(self):
        if self.is_attack_animating:
            return False
        return super().is_hittable

    @property
    def is_explosion_animating(self):
        return (
            self.is_animation_busy or self._legacy_explosion_remaining > 0.0
        )

    @property
    def shows_attack_range(self):
        if self._animation_enabled:
            return self.is_attack_animating
        return (
            self._legacy_explosion_remaining > 0.0
            and self._legacy_pending_explosion is ExplosionTarget.PLAYER_ONLY
        )

    def update(self, delta_time):
        if self._legacy_explosion_remaining > 0.0:
            self._advance_legacy_animation(delta_time)
            return
        if self.is_animation_busy:
            self._advance_animation(delta_time)
            return
        if self.player is None or not self.is_alive or self.player.is_defeated:
            return
        self._update_attack_cooldown(delta_time)
        distance_x = self.player.x - self.x
        distance_y = self.player.y - self.y
        distance = math.hypot(distance_x, distance_y)
        attack_range = self.stats.attack_range
        self._update_facing(distance_x)
        if distance > attack_range + DISTANCE_EPSILON:
            if distance > 0:
                travel_distance = min(
                    self.move_speed * delta_time,
                    distance - attack_range,
                )
                self.move_towards(
                    self.player.x,
                    self.player.y,
                    travel_distance,
                )
            self._advance_animation(delta_time)
            return
        if self._attack_cooldown_remaining > 0:
            return
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        self._attack_cooldown_remaining = self.attack_interval
        if self._animation_enabled:
            self._begin_attack(delta_time)
            return
        self._begin_legacy_explosion(ExplosionTarget.PLAYER_ONLY)
        Enemy.take_damage(self, self.hp, source=DAMAGE_SOURCE_EXPLOSION)

    def take_damage(self, amount, source=None):
        was_alive = self.is_alive
        defeated = super().take_damage(amount, source=source)
        if amount <= 0 or not was_alive:
            return defeated
        if defeated:
            # 폭발로 죽었을 때도 플레이어에게 죽었을 때와 동일하게 DIE 액션을
            # 재생하고, 13번째 프레임(레거시에서는 0.8초 후)에 폭발한다.
            self._detonation_origin = (self.x, self.y)
            self._die_explosion_done = False
            self._killed_by_player = source != DAMAGE_SOURCE_EXPLOSION
            if self._animation_enabled:
                self._set_animation(
                    ExplosiveAnimation.DIE,
                    EXPLOSIVE_DIE_ANIMATION_SECONDS,
                )
            else:
                self._begin_legacy_explosion(ExplosionTarget.ENEMIES_ONLY)
            return defeated
        if not self._animation_enabled:
            return defeated
        if self.is_attack_animating:
            self._pending_attack_resume_elapsed = self._animation_elapsed
        self._set_animation(
            ExplosiveAnimation.BULLET_HIT,
            EXPLOSIVE_BULLET_HIT_SECONDS,
        )
        return defeated

    def _begin_attack(self, delta_time):
        self._detonation_origin = (self.x, self.y)
        self._attack_hit_done = False
        self._set_animation(
            ExplosiveAnimation.BASIC_ATTACK,
            EXPLOSIVE_ATTACK_ANIMATION_SECONDS,
        )
        self._advance_animation(delta_time)

    def _set_animation(self, action, duration):
        self._animation_action = action
        self._animation_elapsed = 0.0
        self._animation_duration = duration
        self._animation_frame = 0

    def _animation_frames(self):
        return EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION

    def _animation_frame_seconds(self):
        if self._animation_action is ExplosiveAnimation.WALK:
            return EXPLOSIVE_WALK_FRAME_SECONDS
        if self._animation_action is ExplosiveAnimation.BASIC_ATTACK:
            return max(
                1e-9,
                EXPLOSIVE_ATTACK_SECONDS / EXPLOSIVE_ATTACK_FRAMES,
            )
        if self._animation_action is ExplosiveAnimation.DIE:
            return max(
                1e-9,
                EXPLOSIVE_DIE_SECONDS / EXPLOSIVE_DIE_FRAMES,
            )
        return max(1e-9, self._animation_duration / self._animation_frames())

    def _advance_animation(self, delta_time):
        if self._animation_duration <= 0:
            self._finish_animation()
            return
        elapsed = self._animation_elapsed + delta_time
        frame_seconds = self._animation_frame_seconds()
        frames = self._animation_frames()
        if self._animation_action is ExplosiveAnimation.WALK:
            (
                self._animation_frame,
                self._animation_elapsed,
            ) = advance_looping_frame(
                self._animation_frame,
                self._animation_elapsed,
                delta_time,
                frame_seconds,
                frames,
            )
        else:
            self._animation_elapsed = min(self._animation_duration, elapsed)
            self._animation_frame = frame_from_elapsed(
                self._animation_elapsed,
                frame_seconds,
                frames,
            )
        self._handle_animation_frame()
        if (
            self._animation_action is not ExplosiveAnimation.WALK
            and self._animation_elapsed >= self._animation_duration - 1e-9
        ):
            self._finish_animation()

    def _handle_animation_frame(self):
        if (
            self._animation_action is ExplosiveAnimation.BASIC_ATTACK
            and not self._attack_hit_done
            and self._animation_frame >= EXPLOSIVE_ATTACK_HIT_FRAME
        ):
            self._attack_hit_done = True
            self._apply_attack_explosion()
        elif (
            self._animation_action is ExplosiveAnimation.DIE
            and not self._die_explosion_done
            and self._animation_frame >= EXPLOSIVE_DIE_EXPLOSION_FRAME
        ):
            self._die_explosion_done = True
            self._resolve_explosion(
                ExplosionTarget.ENEMIES_ONLY,
                self._detonation_origin[0],
                self._detonation_origin[1],
            )

    def _apply_attack_explosion(self):
        origin_x, origin_y = self._detonation_origin
        self._resolve_explosion(
            ExplosionTarget.PLAYER_ONLY,
            origin_x,
            origin_y,
        )
        Enemy.take_damage(self, self.hp, source=DAMAGE_SOURCE_EXPLOSION)

    def _finish_animation(self):
        finished_action = self._animation_action
        if finished_action is ExplosiveAnimation.DIE:
            self._animation_duration = 0.0
            return
        if (
            finished_action is ExplosiveAnimation.BULLET_HIT
            and self._pending_attack_resume_elapsed is not None
        ):
            elapsed = self._pending_attack_resume_elapsed
            self._pending_attack_resume_elapsed = None
            self._animation_action = ExplosiveAnimation.BASIC_ATTACK
            self._animation_elapsed = elapsed
            self._animation_duration = EXPLOSIVE_ATTACK_ANIMATION_SECONDS
            frame_seconds = max(
                1e-9,
                EXPLOSIVE_ATTACK_SECONDS / EXPLOSIVE_ATTACK_FRAMES,
            )
            self._animation_frame = frame_from_elapsed(
                elapsed,
                frame_seconds,
                EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION,
            )
            return
        self._set_animation(
            ExplosiveAnimation.WALK,
            EXPLOSIVE_WALK_FRAME_SECONDS * EXPLOSIVE_ANIMATION_FRAMES_PER_ACTION,
        )

    def _begin_legacy_explosion(self, target):
        if (
            self._legacy_explosion_remaining > 0.0
            or self._legacy_pending_explosion is not None
        ):
            return
        self._detonation_origin = (self.x, self.y)
        self._legacy_pending_explosion = target
        self._legacy_explosion_remaining = LEGACY_EXPLOSION_ANIMATION_SECONDS

    def _advance_legacy_animation(self, delta_time):
        self._legacy_explosion_remaining = max(
            0.0,
            self._legacy_explosion_remaining - delta_time,
        )
        if self._legacy_explosion_remaining > 0.0:
            return
        target = self._legacy_pending_explosion
        origin_x, origin_y = self._detonation_origin
        self._legacy_pending_explosion = None
        self._resolve_explosion(target, origin_x, origin_y)

    def _resolve_explosion(self, target, x, y):
        damage = self.attack_damage
        if (
            target is ExplosionTarget.ENEMIES_ONLY
            and self._killed_by_player
        ):
            damage *= EXPLOSIVE_PLAYER_KILL_ENEMY_DAMAGE_MULTIPLIER
        if target is ExplosionTarget.PLAYER_ONLY:
            explosion_radius = self.PLAYER_ATTACK_RADIUS
            self._apply_explosion(
                target,
                x,
                y,
                explosion_radius,
                damage,
                player=self.player,
            )
        else:
            explosion_radius = self.DEATH_EXPLOSION_RADIUS
            self._apply_explosion(
                ExplosionTarget.ENEMIES_ONLY,
                x,
                y,
                explosion_radius,
                damage,
                player=None,
            )
        self._notify_explosion(x, y, explosion_radius)

    def _apply_explosion(self, target, x, y, radius, damage, player=None):
        explosion = Explosion(
            x,
            y,
            radius,
            damage,
            target,
            owner=self,
        )
        if target is ExplosionTarget.PLAYER_ONLY:
            explosion.apply(player=player)
            return
        enemies = (
            obj
            for layer in game_world.world
            for obj in layer
            if isinstance(obj, Enemy) and obj is not self
        )
        explosion.apply(enemies=enemies)

    def _notify_explosion(self, x, y, radius):
        if self.on_explode is not None:
            self.on_explode()
        if self.on_explosion_effect is not None:
            self.on_explosion_effect(x, y, radius)

    def _update_facing(self, direction_x):
        if abs(direction_x) <= DISTANCE_EPSILON:
            return
        self.facing_left = direction_x < 0.0

    def _draw_attack_range(self, screen_x, screen_y):
        color = self.SELF_DETONATION_RANGE_COLOR
        if self.draw_circle is not None:
            self.draw_circle(
                round(screen_x),
                round(screen_y),
                round(self.PLAYER_ATTACK_RADIUS),
                *color,
            )
            return
        try:
            pico2d.draw_circle(
                round(screen_x),
                round(screen_y),
                round(self.PLAYER_ATTACK_RADIUS),
                *color,
                False,
            )
        except Exception:
            pass

    def draw(self):
        if not self._animation_enabled:
            super().draw()
            if self.shows_attack_range:
                x, y = self._screen_position or (self.x, self.y)
                self._draw_attack_range(x, y)
            return
        if self.is_alive and self.draw_rectangle is None:
            raise RuntimeError("ExplosiveEnemy.draw requires a rectangle drawing function")
        x, y = self._screen_position or (self.x, self.y)
        draw_width = self.radius * 2
        draw_height = (
            draw_width
            * EXPLOSIVE_ANIMATION_FRAME_HEIGHT
            / EXPLOSIVE_ANIMATION_FRAME_WIDTH
        )
        texture = getattr(self.animation_sheet, "texture", None)
        tinted_texture = self._apply_stat_tint(texture=texture)
        try:
            left, bottom, width, height = self.animation_frame_rect
            self.animation_sheet.clip_composite_draw(
                left,
                bottom,
                width,
                height,
                0.0,
                "h" if self.facing_left else "",
                x,
                y,
                draw_width,
                draw_height,
            )
        finally:
            self._restore_stat_tint(tinted_texture)
        if self.shows_attack_range:
            self._draw_attack_range(x, y)
        if self.is_alive:
            self.draw_health_bar(x, y)


ENEMY_CLASSES = {
    EnemyType.BASIC: BasicEnemy,
    EnemyType.EXPLOSIVE: ExplosiveEnemy,
    EnemyType.TANKER: TankerEnemy,
    EnemyType.ASSASSIN: AssassinEnemy,
    EnemyType.ARCHER: ArcherEnemy,
}


def create_enemy(
    enemy_type,
    x,
    y,
    image,
    player,
    draw_rectangle,
    arrow_image=None,
    on_explode=None,
    draw_circle=None,
    grave_image=None,
    revive_random_source=None,
    on_revive=None,
    animation_sheet=None,
    basic_animation_sheet=None,
    explosive_animation_sheet=None,
    archer_animation_sheet=None,
    tanker_animation_sheet=None,
    on_explosion_effect=None,
):
    try:
        enemy_class = ENEMY_CLASSES[enemy_type]
    except KeyError as error:
        raise ValueError("unsupported enemy type: {!r}".format(enemy_type)) from error
    kwargs = {
        "image": image,
        "player": player,
        "draw_rectangle": draw_rectangle,
    }
    if enemy_type is EnemyType.ARCHER:
        kwargs["arrow_image"] = arrow_image
        kwargs["animation_sheet"] = archer_animation_sheet
    if enemy_type is EnemyType.ASSASSIN:
        kwargs["animation_sheet"] = animation_sheet
    if enemy_type is EnemyType.EXPLOSIVE:
        if on_explode is not None:
            kwargs["on_explode"] = on_explode
        if on_explosion_effect is not None:
            kwargs["on_explosion_effect"] = on_explosion_effect
        if draw_circle is not None:
            kwargs["draw_circle"] = draw_circle
        kwargs["animation_sheet"] = explosive_animation_sheet
    if enemy_type is EnemyType.BASIC:
        kwargs["grave_image"] = grave_image
        kwargs["revive_random_source"] = revive_random_source
        kwargs["on_revive"] = on_revive
        kwargs["animation_sheet"] = basic_animation_sheet
    if enemy_type is EnemyType.TANKER:
        kwargs["animation_sheet"] = tanker_animation_sheet
    return enemy_class(x, y, **kwargs)
