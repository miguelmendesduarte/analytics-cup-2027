"""Build-up segments: the attacking team's build-up phases with clean tracking."""

import pandas as pd

from ..core.config import Settings
from ..loading.events import load_events
from ..loading.match import Match, load_match
from ..loading.phases import load_phases
from ..loading.tracking import FRAMES_PER_SECOND, load_tracking
from .direction import attacking_direction, normalise_direction, rotate_events

COLUMNS = [
    "match_id",
    "phase_index",
    "frame_start",
    "frame_end",
    "attacking_team_id",
    "defending_team_id",
    "attacking_direction",
    "starts_from_restart",
]


def build_up_segments(settings: Settings, match_id: int) -> pd.DataFrame:
    """Build-up phases of a match, each extended by a tail, with clean tracking.

    A segment is the build-up plus `settings.build_up_tail_seconds` after it. It is
    dropped if any of its frames has no players (replay, close-up) or falls outside
    the build-up's half.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.

    Returns:
        One row per segment, with columns `match_id`, `phase_index`, `frame_start`,
        `frame_end` (tail included), `attacking_team_id`, `defending_team_id`,
        `attacking_direction` and `starts_from_restart` (throw-in, goal kick, free
        kick or corner: everyone starts moving when play resumes).
    """
    match = load_match(settings, match_id)
    phases = load_phases(settings, match_id)
    open_play = _open_play_phases(load_events(settings, match_id))
    build_ups = phases[phases["team_in_possession_phase_type"] == "build_up"]
    tail = round(settings.build_up_tail_seconds * FRAMES_PER_SECOND)

    rows = []
    for phase in build_ups.to_dict("records"):
        start, end = int(phase["frame_start"]), int(phase["frame_end"]) + tail
        half = int(phase["period"])
        tracking = load_tracking(settings, match_id, start, end)
        players = tracking[tracking["player_id"].notna() & (tracking["period"] == half)]
        if players["frame"].nunique() < end - start + 1:
            continue

        attacking = int(phase["team_in_possession_id"])
        defending = (
            match.away_team.id
            if attacking == match.home_team.id
            else match.home_team.id
        )
        rows.append({
            "match_id": match_id,
            "phase_index": int(phase["index"]),
            "frame_start": start,
            "frame_end": end,
            "attacking_team_id": attacking,
            "defending_team_id": defending,
            "attacking_direction": attacking_direction(match, attacking, half),
            "starts_from_restart": int(phase["index"]) not in open_play,
        })
    return pd.DataFrame(rows, columns=COLUMNS)


def _open_play_phases(events: pd.DataFrame) -> set[int]:
    """The phases that start in open play rather than from a restart.

    A phase starts in open play when nothing stopped play before its first
    possession (SkillCorner's `game_interruption_before` is empty). Phases with no
    possession are left out, so they count as restarts: the cautious side, as it
    only delays triggered-press detection.

    Args:
        events: Events of the match, in time order, as returned by `load_events`.

    Returns:
        The `phase_index` of each phase that starts in open play.
    """
    possessions = events[events["event_type"] == "player_possession"]
    first = possessions.drop_duplicates("phase_index")  # events are in time order
    open_play = first.loc[first["game_interruption_before"].isna(), "phase_index"]
    return set(open_play.astype(int))


def segment_tracking(settings: Settings, segment: pd.Series) -> pd.DataFrame:
    """Tracking of a segment, rotated so the attacking team plays left to right.

    Args:
        settings: Application settings.
        segment: A row of `build_up_segments`.

    Returns:
        Positions as returned by `load_tracking`, rotated, plus a `role` column:
        `"attacker"`, `"defender"` or `"ball"`.

    Raises:
        KeyError: If a tracked player is not in the match squad.
    """
    match_id = int(segment["match_id"])
    tracking = load_tracking(
        settings, match_id, int(segment["frame_start"]), int(segment["frame_end"])
    )
    roles = _roles(
        load_match(settings, match_id),
        int(segment["attacking_team_id"]),
        tracking["player_id"],
    )
    return normalise_direction(
        tracking.assign(role=roles), segment["attacking_direction"]
    )


def _roles(match: Match, attacking_team_id: int, player_ids: pd.Series) -> list[str]:
    roles = {
        player.id: "attacker" if player.team_id == attacking_team_id else "defender"
        for player in match.players
    }
    return ["ball" if pd.isna(pid) else roles[pid] for pid in player_ids]


def segment_events(events: pd.DataFrame, segment: pd.Series) -> pd.DataFrame:
    """Events overlapping a segment, in the same frame as `segment_tracking`.

    SkillCorner describes each event from its own team's view, attacking left to
    right, so defending-team events are rotated into the segment's view. Labels and
    counts relative to a team (channel, third, forward/backward, ...) stay in the
    event's own team's view: they cannot all be converted, and one rule is clearer
    than a mix of views.

    Args:
        events: Events of the segment's match, as returned by `load_events`.
        segment: A row of `build_up_segments`.

    Returns:
        The events overlapping the segment's frames, in the segment's view.
    """
    inside: pd.DataFrame = events[
        (events["frame_end"] >= segment["frame_start"])
        & (events["frame_start"] <= segment["frame_end"])
    ]
    return rotate_events(inside, inside["team_id"].eq(segment["defending_team_id"]))
