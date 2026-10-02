"""Playing direction: which way a team attacks, and rotating data to a common one."""

from typing import Literal

import pandas as pd

from ..loading.match import Match

Direction = Literal[1, -1]  # 1: attacks left to right (towards positive x)

EVENT_COORDINATE_COLUMNS = [
    "x_start",
    "y_start",
    "x_end",
    "y_end",
    "player_in_possession_x_start",
    "player_in_possession_y_start",
    "player_in_possession_x_end",
    "player_in_possession_y_end",
    "player_targeted_x_pass",
    "player_targeted_y_pass",
    "player_targeted_x_reception",
    "player_targeted_y_reception",
    "last_defensive_line_x_start",
    "last_defensive_line_x_end",
]

# Directions in degrees, 0 towards the goal the event's team attacks. Not
# `angle_of_engagement`: it is the angle between two movements, the same in any view.
EVENT_ANGLE_COLUMNS = [
    "pass_angle",
    "pass_angle_received",
    "trajectory_angle",
    "interplayer_angle",
    "player_targeted_angle_to_goal_start",
    "player_targeted_angle_to_goal_end",
]


class TeamNotInMatchError(ValueError):
    """The team did not play in the match."""

    def __init__(self, team_id: int, match_id: int) -> None:
        super().__init__(f"Team {team_id} did not play in match {match_id}")


class PeriodNotInMatchError(ValueError):
    """The match has no such period."""

    def __init__(self, period: int, match_id: int) -> None:
        super().__init__(f"Match {match_id} has no period {period}")


def attacking_direction(match: Match, team_id: int, period: int) -> Direction:
    """Direction a team attacks in during a period.

    Args:
        match: Metadata of the match.
        team_id: Team to get the direction of.
        period: Period, starting at 1.

    Returns:
        1 if the team attacks left to right (towards positive x), -1 otherwise.

    Raises:
        TeamNotInMatchError: If the team did not play in the match.
        PeriodNotInMatchError: If the match has no such period.
    """
    if team_id not in (match.home_team.id, match.away_team.id):
        raise TeamNotInMatchError(team_id, match.id)
    if not 1 <= period <= len(match.home_team_side):
        raise PeriodNotInMatchError(period, match.id)
    home_left_to_right = match.home_team_side[period - 1] == "left_to_right"
    is_home = team_id == match.home_team.id
    return 1 if home_left_to_right == is_home else -1


def normalise_direction(tracking: pd.DataFrame, direction: Direction) -> pd.DataFrame:
    """Rotate tracking by 180 degrees if needed, so the team attacks left to right.

    Rotating rather than mirroring keeps each side of the pitch the same relative to
    the team: its left-back stays on its left.

    Args:
        tracking: Positions as returned by `load_tracking`.
        direction: The team's attacking direction, from `attacking_direction`.

    Returns:
        A copy of the tracking with `x` and `y` rotated if `direction` is -1.
    """
    return tracking.assign(x=tracking["x"] * direction, y=tracking["y"] * direction)


def rotate_events(events: pd.DataFrame, rotate: pd.Series) -> pd.DataFrame:
    """Rotate some events by 180 degrees: their positions and their directions.

    Labels and counts relative to a team (channel, third, forward/backward,
    ahead/behind, opponents ahead, ...) are left unchanged.

    Args:
        events: Events as returned by `load_events`.
        rotate: Whether to rotate each event, aligned with `events`.

    Returns:
        A copy of the events with `EVENT_COORDINATE_COLUMNS` and
        `EVENT_ANGLE_COLUMNS` rotated where `rotate` is true.
    """
    sign = rotate.map({True: -1, False: 1})
    positions = {column: events[column] * sign for column in EVENT_COORDINATE_COLUMNS}
    directions = {
        column: events[column].where(~rotate, events[column] % 360 - 180)
        for column in EVENT_ANGLE_COLUMNS
    }
    return events.assign(**positions, **directions)
