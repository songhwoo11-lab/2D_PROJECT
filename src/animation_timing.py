"""Shared frame calculations for time-based animation updates."""


FRAME_TIME_EPSILON = 1e-9


def frame_from_elapsed(elapsed, frame_seconds, frame_count):
    """Return a clamped frame index for a non-looping animation."""
    if frame_seconds <= 0:
        raise ValueError("frame duration must be positive")
    if frame_count <= 0:
        raise ValueError("frame count must be positive")
    return min(
        frame_count - 1,
        max(0, int(elapsed / frame_seconds + FRAME_TIME_EPSILON)),
    )


def advance_looping_frame(frame, elapsed, delta_time, frame_seconds, frame_count):
    """Advance a looping animation and retain any partial-frame time."""
    if frame_seconds <= 0:
        raise ValueError("frame duration must be positive")
    if frame_count <= 0:
        raise ValueError("frame count must be positive")
    if delta_time < 0:
        raise ValueError("delta_time must be non-negative")

    elapsed += delta_time
    steps = int(elapsed / frame_seconds + FRAME_TIME_EPSILON)
    if steps == 0:
        return frame, elapsed
    return (frame + steps) % frame_count, elapsed - steps * frame_seconds
