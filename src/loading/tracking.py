"""Player and ball positions from the broadcast tracking data."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from ..core.config import Settings

FRAMES_PER_SECOND = 10


class FrameMismatchError(ValueError):
    """A line of the tracking file does not hold the frame its line number implies."""

    def __init__(self, path: Path, line: int, frame: int) -> None:
        super().__init__(f"{path.name}: line {line} holds frame {frame}")


class MissingFramesError(ValueError):
    """The tracking file holds fewer frames than requested."""

    def __init__(
        self, path: Path, frame_start: int, frame_end: int, found: int
    ) -> None:
        super().__init__(
            f"{path.name}: requested frames {frame_start}-{frame_end}, found {found}."
            " Either the range runs past the end of the match, or the file is a"
            " Git LFS pointer (run `git lfs pull`)."
        )


def load_tracking(
    settings: Settings, match_id: int, frame_start: int, frame_end: int
) -> pd.DataFrame:
    """Load player and ball positions for the frames in `[frame_start, frame_end]`.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.
        frame_start: First frame to load, inclusive.
        frame_end: Last frame to load, inclusive.

    Returns:
        One row per object per frame, with columns `frame`, `period` (`<NA>` outside
        play), `timestamp` (match clock, restarting at 45:00 in the second half),
        `player_id` (`<NA>` for the ball), `x`, `y` and `is_detected`. Frames with no
        players (replays, close-ups) contribute only a ball row.

    Raises:
        FileNotFoundError: If the tracking file is not in the data directory.
        FrameMismatchError: If a line number doesn't match its frame number.
        MissingFramesError: If the file holds fewer frames than requested.
    """
    path = (
        settings.data_dir
        / "matches"
        / str(match_id)
        / f"{match_id}_tracking_extrapolated.jsonl"
    )
    rows: list[dict[str, Any]] = []
    n_frames = 0
    # Line N holds frame N, so take the range without parsing other lines.
    lines = _lines(path)[frame_start : frame_end + 1]
    for expected, line in enumerate(lines, start=frame_start):
        frame = json.loads(line)
        if frame["frame"] != expected:
            raise FrameMismatchError(path, expected, frame["frame"])
        n_frames += 1
        objects = [{**frame["ball_data"], "player_id": None}, *frame["player_data"]]
        rows.extend(
            {
                "frame": expected,
                "period": frame["period"],
                "timestamp": frame["timestamp"],
                "player_id": o["player_id"],
                "x": o["x"],
                "y": o["y"],
                "is_detected": o["is_detected"],
            }
            for o in objects
        )

    # A Git LFS pointer file (3 lines) ends up here rather than failing to parse.
    if n_frames != frame_end - frame_start + 1:
        raise MissingFramesError(path, frame_start, frame_end, n_frames)
    df = pd.DataFrame(rows)
    df["period"] = df["period"].astype("Int64")
    df["timestamp"] = pd.to_timedelta(df["timestamp"])
    df["player_id"] = df["player_id"].astype("Int64")
    return df


@lru_cache(maxsize=1)
def _lines(path: Path) -> list[str]:
    # A match is loaded build-up by build-up: read its file once, not each time.
    with path.open(encoding="utf-8") as f:
        return f.readlines()
