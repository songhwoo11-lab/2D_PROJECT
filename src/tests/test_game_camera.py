import unittest

from game_camera import Camera


class CameraZoomTests(unittest.TestCase):
    def test_default_camera_has_no_zoom(self):
        camera = Camera()

        self.assertEqual(camera.zoom, 1.0)
        self.assertEqual(camera.world_to_screen(120.0, 80.0), (120.0, 80.0))
        self.assertEqual(camera.screen_to_world(120.0, 80.0), (120.0, 80.0))

    def test_zoom_keeps_the_focus_point_fixed(self):
        camera = Camera()
        camera.set_zoom(2.0, 300.0, 200.0)
        camera.x = 100.0
        camera.y = 50.0

        focus_world_x, focus_world_y = camera.screen_to_world(
            300.0, 200.0, origin_top=True
        )
        logical_x, logical_y = camera.world_to_screen(focus_world_x, focus_world_y)

        # pico2d 논리 y를 SDL 물리 y로 바꾸려면 (H - y) * zoom 이다.
        self.assertAlmostEqual(logical_x * camera.zoom, 300.0)
        self.assertAlmostEqual((camera.screen_height - logical_y) * camera.zoom, 200.0)

    def test_world_and_screen_conversion_round_trip_while_zoomed(self):
        camera = Camera()
        camera.set_zoom(1.75, 420.0, 260.0)
        camera.x = 150.0
        camera.y = 90.0

        for world_x, world_y in ((0.0, 0.0), (420.0, 260.0), (900.0, 500.0)):
            logical_x, logical_y = camera.world_to_screen(world_x, world_y)
            physical_x = logical_x * camera.zoom
            physical_y = (camera.screen_height - logical_y) * camera.zoom
            back_x, back_y = camera.screen_to_world(
                physical_x, physical_y, origin_top=True
            )
            self.assertAlmostEqual(back_x, world_x)
            self.assertAlmostEqual(back_y, world_y)

    def test_screen_to_world_honours_top_origin_while_zoomed(self):
        camera = Camera()
        camera.set_zoom(2.0, 400.0, 300.0)

        world_x, world_y = camera.screen_to_world(400.0, 100.0, origin_top=True)
        logical_x, logical_y = camera.world_to_screen(world_x, world_y)

        self.assertAlmostEqual(logical_x * camera.zoom, 400.0)
        self.assertAlmostEqual(
            (camera.screen_height - logical_y) * camera.zoom, 100.0
        )

    def test_reset_zoom_restores_plain_coordinates(self):
        camera = Camera()
        camera.set_zoom(3.0, 200.0, 150.0)

        camera.reset_zoom()

        self.assertEqual(camera.zoom, 1.0)
        self.assertEqual(camera.zoom_offset, (0.0, 0.0))
        self.assertEqual(camera.world_to_screen(50.0, 60.0), (50.0, 60.0))

    def test_non_positive_zoom_is_rejected(self):
        with self.assertRaises(ValueError):
            Camera().set_zoom(0.0)


if __name__ == "__main__":
    unittest.main()
