"""Target-filtered explosion damage shared by explosive enemy behaviors."""

from enum import Enum
import math

from enemy import DAMAGE_SOURCE_EXPLOSION, Enemy
from game_config import DISTANCE_EPSILON


class ExplosionTarget(Enum):
    PLAYER_ONLY = "player"
    ENEMIES_ONLY = "enemies"


class Explosion:
    def __init__(
        self,
        x,
        y,
        radius,
        damage,
        target,
        owner=None,
    ):
        if radius < 0:
            raise ValueError("explosion radius must be non-negative")
        if damage < 0:
            raise ValueError("explosion damage must be non-negative")
        self.x = float(x)
        self.y = float(y)
        self.radius = float(radius)
        self.damage = float(damage)
        self.target = target
        self.owner = owner
        self._applied = False

    @staticmethod
    def _target_hit_radius(candidate):
        """Return the hit radius used by the candidate's own collision rules."""
        if isinstance(candidate, Enemy):
            return candidate.hitbox_radius
        return getattr(candidate, "radius", 0.0)

    def apply(self, player=None, enemies=()):
        if self._applied:
            return ()
        self._applied = True
        if self.target is ExplosionTarget.PLAYER_ONLY:
            candidates = (player,) if player is not None else ()
        elif self.target is ExplosionTarget.ENEMIES_ONLY:
            candidates = enemies
        else:
            raise ValueError("unsupported explosion target: {!r}".format(self.target))

        affected = []
        for candidate in candidates:
            if candidate is None or candidate is self.owner:
                continue
            if isinstance(candidate, Enemy) and not candidate.is_hittable:
                continue
            distance = math.hypot(candidate.x - self.x, candidate.y - self.y)
            hit_radius = self.radius + self._target_hit_radius(candidate)
            if distance <= hit_radius + DISTANCE_EPSILON:
                if isinstance(candidate, Enemy):
                    candidate.take_damage(
                        self.damage,
                        source=DAMAGE_SOURCE_EXPLOSION,
                    )
                else:
                    candidate.take_damage(self.damage)
                affected.append(candidate)
        return tuple(affected)
