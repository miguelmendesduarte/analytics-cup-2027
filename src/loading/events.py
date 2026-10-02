"""SkillCorner dynamic events: possessions, passing options, runs and engagements."""

import pandas as pd

from ..core.config import Settings
from .match import Match


def load_events(settings: Settings, match_id: int) -> pd.DataFrame:
    """Load the dynamic events of a match.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.

    Returns:
        One row per event, ordered by `frame_start`.

    Raises:
        FileNotFoundError: If the match is not in the data directory.
    """
    path = (
        settings.data_dir / "matches" / str(match_id) / f"{match_id}_dynamic_events.csv"
    )
    events = pd.read_csv(path, low_memory=False)
    return events.sort_values("frame_start", kind="stable", ignore_index=True)


def score_at(match: Match, events: pd.DataFrame, frame: int) -> tuple[int, int]:
    """Score at a frame, from the last event that started at or before it.

    The score updates at the first event after a goal, usually the kick-off.

    Args:
        match: Metadata of the match the events belong to.
        events: Events as returned by `load_events`, sorted by `frame_start`.
        frame: Frame to get the score at.

    Returns:
        Home and away goals.
    """
    n_before = int(events["frame_start"].searchsorted(frame, side="right"))
    if n_before == 0:
        return 0, 0
    last = events.iloc[n_before - 1]
    team, opponent = int(last["team_score"]), int(last["opponent_team_score"])
    return (
        (team, opponent) if last["team_id"] == match.home_team.id else (opponent, team)
    )
