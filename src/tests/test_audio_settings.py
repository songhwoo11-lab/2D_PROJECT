import tempfile
import unittest
from pathlib import Path

from audio_settings import (
    AudioSettingsError,
    read_audio_settings,
    write_audio_settings,
)
from save_paths import audio_settings_path


class AudioSettingsTests(unittest.TestCase):
    def test_missing_settings_file_returns_none(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            self.assertIsNone(read_audio_settings(temp_dir))

    def test_settings_round_trip(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            write_audio_settings(25, 80, root=temp_dir)

            self.assertEqual(read_audio_settings(temp_dir), (25, 80))
            self.assertTrue(audio_settings_path(temp_dir).is_file())

    def test_invalid_settings_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = audio_settings_path(temp_dir)
            path.parent.mkdir(parents=True)
            path.write_text(
                "music_volume = 101\nsound_volume = 50\n",
                encoding="utf-8",
            )

            with self.assertRaises(AudioSettingsError):
                read_audio_settings(temp_dir)

    def test_non_utf8_settings_are_reported_as_invalid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = audio_settings_path(temp_dir)
            path.parent.mkdir(parents=True)
            path.write_bytes(b"\xff")

            with self.assertRaises(AudioSettingsError):
                read_audio_settings(temp_dir)

    def test_invalid_values_cannot_be_saved(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaises(AudioSettingsError):
                write_audio_settings(-1, 50, root=temp_dir)

            self.assertFalse(Path(temp_dir, "settings").exists())
