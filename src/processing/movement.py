"""Player and ball movement: velocity, speed and acceleration from tracking."""

import pandas as pd

from ..loading.tracking import FRAMES_PER_SECOND


def add_movement(tracking: pd.DataFrame) -> pd.DataFrame:
    """Add each object's velocity, speed and acceleration, from frame-to-frame changes.

    Values describe the movement since the object's previous frame, so each object's
    first frame has none. In a segment's view (`segment_tracking`), a defender
    stepping up towards the attacking team's goal has a negative `vx`.

    Args:
        tracking: Positions with `frame`, `player_id`, `x` and `y` columns.

    Returns:
        A copy with `vx`, `vy` and `speed` (m/s) and `acceleration` (change in
        speed, m/s²).
    """
    ordered = tracking.sort_values(["player_id", "frame"], na_position="last")
    objects = ordered.groupby("player_id", dropna=False, sort=False)
    seconds = objects["frame"].diff() / FRAMES_PER_SECOND
    vx = objects["x"].diff() / seconds
    vy = objects["y"].diff() / seconds
    speed = (vx**2 + vy**2) ** 0.5
    acceleration = speed.groupby(ordered["player_id"], dropna=False).diff() / seconds
    return ordered.assign(
        vx=vx, vy=vy, speed=speed, acceleration=acceleration
    ).sort_index()
