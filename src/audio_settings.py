"""Persistence helpers for background music and sound effect volumes."""

import re

from audio import DEFAULT_VOLUME, MAX_VOLUME, MIN_VOLUME
from save_paths import audio_settings_path


class AudioSettingsError(ValueError):
    """Raised when audio settings cannot be read, validated, or written."""


def _validate_volume(value, label):
    if isinstance(value, bool) or not isinstance(value, int):
        raise AudioSettingsError("{} must be an integer".format(label))
    if not MIN_VOLUME <= value <= MAX_VOLUME:
        raise AudioSettingsError(
            "{} must be between {} and {}".format(
                label, MIN_VOLUME, MAX_VOLUME
            )
        )
    return value


def read_audio_settings(root=None):
    """Read the saved music and SFX volumes, or return None if absent."""
    path = audio_settings_path(root)
    if not path.exists():
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise AudioSettingsError(
            "cannot read {}: {}".format(path, error)
        ) from error

    match = re.fullmatch(
        r"\s*music_volume\s*=\s*(-?\d+)\s*"
        r"\nsound_volume\s*=\s*(-?\d+)\s*",
        text,
    )
    if match is None:
        raise AudioSettingsError("invalid audio settings format")
    try:
        music_volume = int(match.group(1))
        sound_volume = int(match.group(2))
    except ValueError as error:
        raise AudioSettingsError("invalid audio volume value") from error
    music_volume = _validate_volume(music_volume, "music_volume")
    sound_volume = _validate_volume(sound_volume, "sound_volume")
    return music_volume, sound_volume


def write_audio_settings(music_volume, sound_volume, root=None):
    """Atomically save both volume values in the gamefile settings directory."""
    music_volume = _validate_volume(music_volume, "music_volume")
    sound_volume = _validate_volume(sound_volume, "sound_volume")
    path = audio_settings_path(root)
    temp_path = path.with_name(path.name + ".tmp")
    text = "music_volume = {}\nsound_volume = {}".format(
        music_volume,
        sound_volume,
    )
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path.write_text(text + "\n", encoding="utf-8")
        temp_path.replace(path)
    except OSError as error:
        try:
            temp_path.unlink()
        except FileNotFoundError:
            pass
        except OSError as cleanup_error:
            raise AudioSettingsError(
                "cannot write {}: {}; cannot remove temporary file {}: {}".format(
                    path, error, temp_path, cleanup_error
                )
            ) from error
        raise AudioSettingsError(
            "cannot write {}: {}".format(path, error)
        ) from error


def default_audio_settings():
    """Return the default music and SFX volumes."""
    return DEFAULT_VOLUME, DEFAULT_VOLUME
