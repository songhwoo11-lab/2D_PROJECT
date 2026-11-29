import unittest

from enemy_types import BasicEnemy, TankerEnemy
from explosion import Explosion, ExplosionTarget
from game_config import PLAYER_RADIUS
from player import Player


class AlwaysReviveRandom:
    def random(self):
        return 0.0


class ExplosionHitRadiusTests(unittest.TestCase):
    def make_player_explosion(self, radius=200.0):
        return Explosion(
            0.0,
            0.0,
            radius,
            10.0,
            ExplosionTarget.PLAYER_ONLY,
        )

    def make_enemy_explosion(self, radius=200.0):
        return Explosion(
            0.0,
            0.0,
            radius,
            10.0,
            ExplosionTarget.ENEMIES_ONLY,
        )

    def test_player_hitbox_radius_is_added_to_the_explosion_radius(self):
        player = Player(200.0 + PLAYER_RADIUS - 1.0, 0.0)
        hp_before = player.hp

        affected = self.make_player_explosion().apply(player=player)

        self.assertEqual(affected, (player,))
        self.assertEqual(player.hp, hp_before - 10)

    def test_player_outside_the_combined_radius_is_not_hit(self):
        player = Player(200.0 + PLAYER_RADIUS + 1.0, 0.0)
        hp_before = player.hp

        affected = self.make_player_explosion().apply(player=player)

        self.assertEqual(affected, ())
        self.assertEqual(player.hp, hp_before)

    def test_player_at_the_exact_combined_radius_is_hit(self):
        player = Player(200.0 + PLAYER_RADIUS, 0.0)

        affected = self.make_player_explosion().apply(player=player)

        self.assertEqual(affected, (player,))

    def test_enemy_explosion_uses_the_enemy_hitbox_radius(self):
        inside = BasicEnemy(200.0 + 40.0 - 1.0, 0.0)
        outside = BasicEnemy(200.0 + 40.0 + 1.0, 0.0)
        hp_before = (inside.hp, outside.hp)

        affected = self.make_enemy_explosion().apply(enemies=(inside, outside))

        self.assertEqual(affected, (inside,))
        self.assertEqual(inside.hp, hp_before[0] - 10)
        self.assertEqual(outside.hp, hp_before[1])

    def test_tanker_uses_its_larger_hitbox_radius(self):
        inside = TankerEnemy(200.0 + 96.0 - 1.0, 0.0)
        outside = TankerEnemy(200.0 + 96.0 + 1.0, 0.0)

        affected = self.make_enemy_explosion().apply(enemies=(inside, outside))

        self.assertEqual(affected, (inside,))

    def test_grave_is_still_excluded_inside_the_combined_radius(self):
        enemy = BasicEnemy(10.0, 0.0, revive_random_source=AlwaysReviveRandom())
        enemy.take_damage(enemy.hp)
        self.assertTrue(enemy.is_reviving)

        affected = self.make_enemy_explosion().apply(enemies=(enemy,))

        self.assertEqual(affected, ())
        self.assertEqual(enemy.hp, 0.0)

    def test_explosion_hit_radius_defaults_to_zero_for_plain_objects(self):
        class Target:
            def __init__(self, x):
                self.x = x
                self.y = 0.0
                self.hp = 10

            def take_damage(self, amount):
                self.hp -= amount

        inside = Target(199.0)
        outside = Target(201.0)

        inside_explosion = Explosion(
            0.0,
            0.0,
            200.0,
            1.0,
            ExplosionTarget.PLAYER_ONLY,
        )
        outside_explosion = Explosion(
            0.0,
            0.0,
            200.0,
            1.0,
            ExplosionTarget.PLAYER_ONLY,
        )

        self.assertEqual(inside_explosion.apply(player=inside), (inside,))
        self.assertEqual(inside.hp, 9)
        self.assertEqual(outside_explosion.apply(player=outside), ())
        self.assertEqual(outside.hp, 10)


if __name__ == "__main__":
    unittest.main()
