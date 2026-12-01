"""Short-lived, non-interactive visual effects for the battle scene."""


class TimedCircleEffect:
    def __init__(
        self,
        x,
        y,
        duration,
        start_radius,
        end_radius,
        color,
        filled=False,
    ):
        if duration <= 0:
            raise ValueError("effect duration must be positive")
        if start_radius < 0 or end_radius < 0:
            raise ValueError("effect radii must be non-negative")
        if len(color) != 4:
            raise ValueError("effect color must be RGBA")
        self.x = float(x)
        self.y = float(y)
        self.duration = float(duration)
        self.start_radius = float(start_radius)
        self.end_radius = float(end_radius)
        self.color = tuple(color)
        self.filled = bool(filled)
        self.elapsed = 0.0

    @property
    def is_finished(self):
        return self.elapsed >= self.duration

    @property
    def progress(self):
        return min(max(self.elapsed / self.duration, 0.0), 1.0)

    def update(self, delta_time):
        if delta_time < 0:
            raise ValueError("delta_time must be non-negative")
        self.elapsed = min(self.duration, self.elapsed + delta_time)

    def draw(self, camera, draw_circle):
        if self.is_finished:
            return False
        screen_x, screen_y = camera.world_to_screen(self.x, self.y)
        radius = self.start_radius + (
            self.end_radius - self.start_radius
        ) * self.progress
        red, green, blue, alpha = self.color
        draw_circle(
            round(screen_x),
            round(screen_y),
            round(radius),
            red,
            green,
            blue,
            round(alpha * (1.0 - self.progress)),
            self.filled,
        )
        return True
