"""Shared state and lifecycle for enemy entities."""

from dataclasses import dataclass
from enum import Enum
import math
from typing import Optional

import pico2d

import game_world
from game_config import DISTANCE_EPSILON, KMH_TO_PIXELS_PER_SECOND
from hp_trail import HpTrail


ENEMY_DEFAULT_RADIUS = 48.0
# 기본/폭발 적의 히트 판정 지름 80px를 반경으로 환산한 값.
# 적의 표시 크기/이동 충돌 반경은 ENEMY_DEFAULT_RADIUS를 그대로 사용한다.
SMALL_ENEMY_HITBOX_RADIUS = 80.0 / 2
ASSASSIN_SPRITE_SCALE = 1.2
ASSASSIN_HITBOX_RADIUS = (70.0 / 2) * ASSASSIN_SPRITE_SCALE
ENEMY_HP_TRAIL_COLOR = (255, 170, 70)
# 색조가 없는 기본 상태 및 그리기 후 복원 값
ENEMY_WHITE_TINT = (255, 255, 255)
# 적 능력치 배율이 2/4/6배에 도달할 때마다 단계적으로 붉게 물든다.
ENEMY_STAT_TINT_COLORS = {
    2: (255, 170, 170),
    4: (255, 110, 110),
    6: (255, 60, 60),
}
# 폭발로 인한 피해처럼 플레이어가 직접 가하지 않은 피해의 출처.
# 이 출처로 쓰러진 적은 드롭 아이템을 남기지 않는다.
DAMAGE_SOURCE_EXPLOSION = "explosion"


class EnemyType(Enum):
    BASIC = "basic"
    EXPLOSIVE = "explosive"
    TANKER = "tanker"
    ASSASSIN = "assassin"
    ARCHER = "archer"


@dataclass(frozen=True)
class EnemyStats:
    name: str
    max_hp: float
    attack_damage: float
    attack_interval: float
    move_speed: float
    radius: float = ENEMY_DEFAULT_RADIUS
    attack_range: float = 0.0
    hitbox_radius: Optional[float] = None


def enemy_stat_tint_color(multiplier):
    """Return the sprite tint for an enemy stat multiplier."""
    tint = ENEMY_WHITE_TINT
    for threshold in sorted(ENEMY_STAT_TINT_COLORS):
        if multiplier >= threshold:
            tint = ENEMY_STAT_TINT_COLORS[threshold]
    return tint


ENEMY_STATS = {
    EnemyType.BASIC: EnemyStats(
        "basic",
        30,
        8,
        0.8,
        17.5 * KMH_TO_PIXELS_PER_SECOND,  # 17.5 km/h
        ENEMY_DEFAULT_RADIUS,
        attack_range=100,
        hitbox_radius=SMALL_ENEMY_HITBOX_RADIUS,
    ),
    EnemyType.EXPLOSIVE: EnemyStats(
        "explosive",
        50,
        15,
        1.5,
        18.5 * KMH_TO_PIXELS_PER_SECOND,  # 18.5 km/h
        ENEMY_DEFAULT_RADIUS,
        attack_range=200,
        hitbox_radius=SMALL_ENEMY_HITBOX_RADIUS,
    ),
    EnemyType.TANKER: EnemyStats(
        "tanker",
        60,
        5,
        2.0,
        16 * KMH_TO_PIXELS_PER_SECOND,  # 16 km/h
        ENEMY_DEFAULT_RADIUS * 2,
        attack_range=150,
    ),
    EnemyType.ASSASSIN: EnemyStats(
        "assassin",
        20,
        10,
        0.5,
        19 * KMH_TO_PIXELS_PER_SECOND,  # 19 km/h
        ENEMY_DEFAULT_RADIUS,
        attack_range=100,
        hitbox_radius=ASSASSIN_HITBOX_RADIUS,
    ),
    EnemyType.ARCHER: EnemyStats(
        "archer",
        40,
        10,
        1.2,
        18 * KMH_TO_PIXELS_PER_SECOND,  # 18 km/h
        ENEMY_DEFAULT_RADIUS,
        attack_range=600,
    ),
}


class Enemy:
    def __init__(self, x, y, stats, image=None, player=None, draw_rectangle=None):
        if stats.max_hp <= 0:
            raise ValueError("enemy max_hp must be positive")
        if stats.attack_interval <= 0:
            raise ValueError("enemy attack_interval must be positive")
        if stats.radius <= 0:
            raise ValueError("enemy radius must be positive")
        hitbox_radius = (
            stats.radius if stats.hitbox_radius is None else stats.hitbox_radius
        )
        if hitbox_radius <= 0:
            raise ValueError("enemy hitbox radius must be positive")
        self.x = float(x)
        self.y = float(y)
        self.stats = stats
        self.max_hp = float(stats.max_hp)
        self.hp = self.max_hp
        self.hp_trail = HpTrail(self.hp, self.max_hp)
        self.attack_damage = float(stats.attack_damage)
        self.attack_interval = float(stats.attack_interval)
        self.move_speed = float(stats.move_speed)
        self.radius = float(stats.radius)
        self.hitbox_radius = float(hitbox_radius)
        self.player = player
        self.image = image
        self.draw_rectangle = draw_rectangle
        self.stat_multiplier = 1.0
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        self._screen_position = None
        self._attack_cooldown_remaining = 0.0
        self._uses_spatial_collision = True
        # 다른 적과의 충돌을 무시하는 적(암살자)은 경로 검사에서 적을 제외한다.
        self._checks_enemy_collisions = True
        # 마지막으로 피해를 준 출처. None이면 플레이어 공격으로 간주한다.
        self.last_damage_source = None

    @property
    def is_alive(self):
        return self.hp > 0

    @property
    def is_hittable(self):
        """Alive enemies can be hit; graves and reviving enemies cannot."""
        return self.is_alive and not getattr(self, "is_reviving", False)

    def apply_stat_multiplier(self, multiplier):
        if multiplier < 0:
            raise ValueError("stat multiplier must be non-negative")
        self.stat_multiplier = multiplier
        self.max_hp *= multiplier
        self.hp = self.max_hp
        self.hp_trail.reset(self.hp, self.max_hp)
        self.attack_damage *= multiplier

    def stat_tint_color(self):
        """Return the sprite tint for the currently applied stat multiplier."""
        return enemy_stat_tint_color(self.stat_multiplier)

    def _apply_stat_tint(self, tint=None, texture=None):
        """Tint the enemy sprite and return the texture to restore afterwards."""
        tint = self.stat_tint_color() if tint is None else tint
        if tint == ENEMY_WHITE_TINT:
            return None
        if texture is None:
            texture = getattr(self.image, "texture", None)
        if texture is None:
            return None
        pico2d.SDL_SetTextureColorMod(texture, *tint)
        return texture

    def _restore_stat_tint(self, texture):
        if texture is not None:
            pico2d.SDL_SetTextureColorMod(texture, *ENEMY_WHITE_TINT)

    def _draw_image(self, x, y, tint=None):
        texture = self._apply_stat_tint(tint)
        try:
            self.image.draw(x, y, self.radius * 2, self.radius * 2)
        finally:
            self._restore_stat_tint(texture)

    def update_hp_trail(self, delta_time):
        self.hp_trail.update(self.hp, delta_time)

    def reset_hp_trail(self):
        self.hp_trail.reset(self.hp, self.max_hp)

    def take_damage(self, amount, source=None):
        if amount < 0:
            raise ValueError("damage must be non-negative")
        was_alive = self.is_alive
        self.hp = max(0.0, self.hp - amount)
        if amount > 0 and was_alive:
            self.last_damage_source = source
        return not self.is_alive

    def collides_with(self, other):
        distance = math.hypot(other.x - self.x, other.y - self.y)
        return distance <= self.radius + other.radius

    def shares_collision_type(self, other):
        """Only enemies of the same archetype block each other's movement."""
        return isinstance(other, Enemy) and self.stats.name == other.stats.name

    def move_towards(self, target_x, target_y, max_distance):
        direction_x = target_x - self.x
        direction_y = target_y - self.y
        distance = math.hypot(direction_x, direction_y)
        if max_distance <= 0:
            return False

        nearby_enemies = (
            game_world.nearby_spatial_objects(self, max_distance + self.radius)
            if self._checks_enemy_collisions
            else []
        )
        enemies = [
            other
            for other in nearby_enemies
            if self.shares_collision_type(other)
        ]
        if distance == 0 and not enemies:
            return False

        base_angle = math.atan2(direction_y, direction_x) if distance else 0.0
        angle_offsets = [0.0]
        for degrees in range(15, 180, 15):
            angle_offsets.extend(
                (math.radians(degrees), -math.radians(degrees))
            )
        angle_offsets.append(math.pi)

        best_position = None
        best_score = None
        for angle_offset in angle_offsets:
            angle = base_angle + angle_offset
            next_x = self.x + math.cos(angle) * max_distance
            next_y = self.y + math.sin(angle) * max_distance
            overlap_improvement = 0.0
            is_clear = True
            for other in enemies:
                minimum_distance = self.radius + other.radius
                current_distance = math.hypot(other.x - self.x, other.y - self.y)
                segment_distance = self._distance_to_segment(
                    other.x,
                    other.y,
                    self.x,
                    self.y,
                    next_x,
                    next_y,
                )
                next_distance = math.hypot(other.x - next_x, other.y - next_y)
                if current_distance < minimum_distance - DISTANCE_EPSILON:
                    if (
                        segment_distance + DISTANCE_EPSILON < current_distance
                        or next_distance <= current_distance + DISTANCE_EPSILON
                    ):
                        is_clear = False
                        break
                    overlap_improvement += next_distance - current_distance
                elif segment_distance + DISTANCE_EPSILON < minimum_distance:
                    is_clear = False
                    break

            if not is_clear:
                continue
            if angle_offset == 0:
                self.x = next_x
                self.y = next_y
                game_world.refresh_spatial_position(self)
                return True
            remaining_distance = math.hypot(
                target_x - next_x,
                target_y - next_y,
            )
            progress = distance - remaining_distance
            score = (overlap_improvement, progress)
            if best_score is None or score > best_score:
                best_score = score
                best_position = (next_x, next_y)

        if best_position is None:
            return False
        self.x, self.y = best_position
        game_world.refresh_spatial_position(self)
        return True

    @staticmethod
    def _distance_to_segment(point_x, point_y, start_x, start_y, end_x, end_y):
        segment_x = end_x - start_x
        segment_y = end_y - start_y
        segment_length_squared = segment_x * segment_x + segment_y * segment_y
        if segment_length_squared == 0:
            return math.hypot(point_x - start_x, point_y - start_y)
        projection = (
            (point_x - start_x) * segment_x
            + (point_y - start_y) * segment_y
        ) / segment_length_squared
        projection = min(1.0, max(0.0, projection))
        closest_x = start_x + projection * segment_x
        closest_y = start_y + projection * segment_y
        return math.hypot(point_x - closest_x, point_y - closest_y)

    def set_screen_position(self, screen_x, screen_y):
        self._screen_position = (screen_x, screen_y)

    def update(self, delta_time):
        if self.player is None or not self.is_alive or self.player.is_defeated:
            return
        self._update_attack_cooldown(delta_time)
        if self._move_toward_player(delta_time):
            self._attack_if_ready()

    def _move_toward_player(self, delta_time):
        """Advance toward the player; True when inside the attack range."""
        direction_x = self.player.x - self.x
        direction_y = self.player.y - self.y
        distance = math.hypot(direction_x, direction_y)
        contact_distance = self.radius + self.player.radius
        attack_distance = max(contact_distance, self.stats.attack_range)
        if distance <= attack_distance + DISTANCE_EPSILON or distance == 0:
            self.velocity_x = 0.0
            self.velocity_y = 0.0
            return True
        self.velocity_x = direction_x / distance
        self.velocity_y = direction_y / distance
        movement = self.move_speed * delta_time
        travel_distance = min(movement, distance - attack_distance)
        self.move_towards(
            self.player.x,
            self.player.y,
            travel_distance,
        )
        distance = math.hypot(
            self.player.x - self.x,
            self.player.y - self.y,
        )
        return distance <= attack_distance + DISTANCE_EPSILON

    def _is_in_attack_range(self):
        distance = math.hypot(self.player.x - self.x, self.player.y - self.y)
        attack_distance = max(
            self.radius + self.player.radius,
            self.stats.attack_range,
        )
        return distance <= attack_distance + DISTANCE_EPSILON or distance == 0

    def _update_attack_cooldown(self, delta_time):
        self._attack_cooldown_remaining = max(
            0.0,
            self._attack_cooldown_remaining - delta_time,
        )

    def _attack_if_ready(self):
        if self._attack_cooldown_remaining > 0 or self.attack_damage <= 0:
            return False
        self.player.take_damage(self.attack_damage)
        self._attack_cooldown_remaining = self.attack_interval
        return True

    def draw_health_bar(self, x, y, alpha=255):
        bar_width = self.radius * 2
        bar_height = 8
        bar_left = x - self.radius
        bar_bottom = y + self.radius + 6
        self.draw_rectangle(
            bar_left,
            bar_bottom,
            bar_left + bar_width * self.hp_trail.ratio,
            bar_bottom + bar_height,
            *ENEMY_HP_TRAIL_COLOR,
            alpha,
            True,
        )
        self.draw_rectangle(
            bar_left,
            bar_bottom,
            bar_left + bar_width * (self.hp / self.max_hp),
            bar_bottom + bar_height,
            255,
            0,
            0,
            alpha,
            True,
        )

    def draw(self):
        if self.image is None:
            raise RuntimeError("Enemy.draw requires a loaded enemy image")
        if self.draw_rectangle is None:
            raise RuntimeError("Enemy.draw requires a rectangle drawing function")
        x, y = self._screen_position or (self.x, self.y)
        self._draw_image(x, y)
        self.draw_health_bar(x, y)
