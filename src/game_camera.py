"""World-to-screen camera conversion for the scrolling battle map."""

from game_config import (
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WORLD_HEIGHT,
    WORLD_WIDTH,
)


class Camera:
    def __init__(
        self,
        screen_width=SCREEN_WIDTH,
        screen_height=SCREEN_HEIGHT,
        world_width=WORLD_WIDTH,
        world_height=WORLD_HEIGHT,
    ):
        self.screen_width = float(screen_width)
        self.screen_height = float(screen_height)
        self.world_width = float(world_width)
        self.world_height = float(world_height)
        self.x = 0.0
        self.y = 0.0
        self.zoom = 1.0
        self._zoom_focus = (self.screen_width / 2, self.screen_height / 2)
        self._zoom_offset = (0.0, 0.0)

    def set_zoom(self, zoom, focus_x=None, focus_y=None):
        """줌 배율과 화면 기준점을 설정한다(기본 기준점은 화면 중앙)."""
        zoom = float(zoom)
        if zoom <= 0:
            raise ValueError("zoom must be positive")
        if focus_x is None or focus_y is None:
            focus_x, focus_y = self.screen_width / 2, self.screen_height / 2
        focus_x, focus_y = float(focus_x), float(focus_y)
        self.zoom = zoom
        self._zoom_focus = (focus_x, focus_y)
        if zoom == 1.0:
            self._zoom_offset = (0.0, 0.0)
            return
        # pico2d는 y축 원점이 아래, SDL 렌더러는 위에 있다.
        # SDL 스케일을 적용했을 때 focus 물리 좌표 (fx, H - fy)가 그대로
        # 유지되도록 pico2d 논리 좌표 오프셋을 계산한다.
        ratio = (1.0 - zoom) / zoom
        self._zoom_offset = (
            focus_x * ratio,
            (focus_y - self.screen_height) * ratio,
        )

    def reset_zoom(self):
        self.set_zoom(1.0)

    @property
    def zoom_focus(self):
        return self._zoom_focus

    @property
    def zoom_offset(self):
        return self._zoom_offset

    def follow(self, world_x, world_y):
        self.x = self._clamp_offset(
            world_x - self.screen_width / 2,
            self.world_width - self.screen_width,
        )
        self.y = self._clamp_offset(
            world_y - self.screen_height / 2,
            self.world_height - self.screen_height,
        )

    @staticmethod
    def _clamp_offset(offset, max_offset):
        return min(max(offset, 0.0), max(max_offset, 0.0))

    def world_to_screen(self, world_x, world_y):
        """SDL 렌더 스케일을 적용하기 전의 논리 화면 좌표를 반환한다."""
        offset_x, offset_y = self._zoom_offset
        return world_x - self.x + offset_x, world_y - self.y + offset_y

    def screen_to_world(self, screen_x, screen_y, origin_top=False):
        """마우스 등이 주는 물리 화면 좌표를 월드 좌표로 변환한다."""
        if origin_top:
            # 물리(top-origin) → SDL 논리 → pico2d 논리(bottom-origin).
            logical_x = screen_x / self.zoom
            logical_y = self.screen_height - screen_y / self.zoom
        else:
            logical_x, logical_y = screen_x, screen_y
        offset_x, offset_y = self._zoom_offset
        return (
            logical_x - offset_x + self.x,
            logical_y - offset_y + self.y,
        )
