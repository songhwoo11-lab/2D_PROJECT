"""Projectile visuals and movement for player shots."""

import math

import pico2d

import game_world
from game_config import BULLET_SIZE, BULLET_SPEED, PISTOL_DAMAGE, WORLD_HEIGHT, WORLD_WIDTH
from enemy import Enemy
from shot_result import HitResult, damage_for_result, roll_hit_result


BULLET_TRAIL_LENGTH = 18.0
BULLET_TRAIL_COLOR = (255, 210, 135, 150)


class Bullet:
    def __init__(
        self,
        x,
        y,
        angle,
        image,
        speed=BULLET_SPEED,
        damage=PISTOL_DAMAGE,
        result_resolver=None,
    ):
        self.x = float(x)
        self.y = float(y)
        self.angle = float(angle)
        self.image = image
        self.speed = float(speed)
        self.damage = damage
        self.result_resolver = result_resolver or roll_hit_result
        self.radius = BULLET_SIZE / 2
        self.hit_target = None
        self.hit_result = None
        self.damage_dealt = 0
        self._screen_position = None

    def set_screen_position(self, screen_x, screen_y):
        self._screen_position = (screen_x, screen_y)

    def update(self, delta_time):
        distance = self.speed * delta_time
        self.x += math.cos(self.angle) * distance
        self.y += math.sin(self.angle) * distance
        for layer in tuple(game_world.world):
            for obj in tuple(layer):
                if (
                    isinstance(obj, Enemy)
                    and obj.is_hittable
                    and self.collides_with(obj)
                ):
                    self.hit_target = obj
                    self.hit_result = self.result_resolver()
                    self.damage_dealt = damage_for_result(
                        self.damage,
                        self.hit_result,
                    )
                    obj.take_damage(self.damage_dealt)
                    game_world.remove_object(self)
                    return
        if not (0 <= self.x <= WORLD_WIDTH and 0 <= self.y <= WORLD_HEIGHT):
            game_world.remove_object(self)

    def collides_with(self, enemy):
        if not enemy.is_hittable:
            return False
        return math.hypot(enemy.x - self.x, enemy.y - self.y) <= (
            enemy.hitbox_radius + self.radius
        )

    def draw(self):
        if self.image is None:
            raise RuntimeError("Bullet.draw requires a loaded bullet image")
        x, y = self._screen_position or (self.x, self.y)
        tail_x = x - math.cos(self.angle) * BULLET_TRAIL_LENGTH
        tail_y = y - math.sin(self.angle) * BULLET_TRAIL_LENGTH
        pico2d.draw_line(
            tail_x,
            tail_y,
            x,
            y,
            *BULLET_TRAIL_COLOR,
        )
        self.image.rotate_draw(
            self.angle - math.pi / 4,
            x,
            y,
            BULLET_SIZE,
            BULLET_SIZE,
        )
