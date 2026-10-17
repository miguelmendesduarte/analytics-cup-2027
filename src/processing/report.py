"""Match report: the build-up passes a team's triggered presses followed, out of its
chances."""

from typing import NamedTuple

import pandas as pd

from ..core.config import Settings
from ..loading.events import load_events, score_at
from ..loading.match import load_match
from ..loading.tracking import FRAMES_PER_SECOND, load_tracking
from .build_up import build_up_segments, segment_tracking
from .press import defender_states, detect_triggered_presses, holding_shape

# SkillCorner's position codes, grouped into the roles an analyst talks about.
ROLES = {
    "GK": "goalkeeper",
    "CB": "centre-back",
    "LCB": "centre-back",
    "RCB": "centre-back",
    "LB": "full-back",
    "RB": "full-back",
    "LWB": "full-back",
    "RWB": "full-back",
    "DM": "midfielder",
    "LDM": "midfielder",
    "RDM": "midfielder",
    "LM": "midfielder",
    "RM": "midfielder",
    "AM": "midfielder",
    "LW": "winger or forward",
    "RW": "winger or forward",
    "CF": "winger or forward",
    "LF": "winger or forward",
    "RF": "winger or forward",
}
DIRECTIONS = {
    "backward": "backward",
    "forward": "forward",
    "sideway_left": "sideways",
    "sideway_right": "sideways",
}

PASS_COLUMNS = [
    "match_id",
    "phase_index",
    "attacking_team_id",
    "defending_team_id",
    "frame",
    "passer_id",
    "receiver_id",
    "role",
    "direction",
    "chance",
    "pressed",
]
PRESS_REPORT_COLUMNS = [
    "clock",
    "score",
    "minutes_left",
    "trigger",
    "receiver",
    "seconds_after",
    "n_pressing",
    "peak_kmh",
    "start_frame",
]


def build_up_passes(
    settings: Settings, match_id: int, presses: pd.DataFrame
) -> pd.DataFrame:
    """Every successful pass played in the match's build-ups, and whether a triggered
    press followed.

    A pass is a chance to press when the detector could have found a triggered
    press after it: the defence holds its shape (`holding_shape`) at some point
    within `press_window_seconds` after the pass, the build-up has settled after a
    restart, and the defending team's previous triggered press was at least
    `press_gap_seconds` earlier. A chance is `pressed` when it is the last chance
    played within `press_window_seconds` before a triggered press starts: teams
    often press while the pass is still travelling.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.
        presses: The match's triggered presses, as returned by
            `detect_triggered_presses`.

    Returns:
        One row per pass, with columns `PASS_COLUMNS`: the frame it is played, the
        receiver's `role` (`ROLES`) and the pass `direction` (`DIRECTIONS`).

    Raises:
        KeyError: If SkillCorner uses a position code or pass direction not listed.
    """
    events = load_events(settings, match_id)
    # Failed passes end the build-up, so no press can follow them inside it.
    # (`pass_outcome` is a football pass, not a password.)
    played = events[
        (events["event_type"] == "player_possession")
        & (events["end_type"] == "pass")
        & (events["pass_outcome"] == "successful")  # noqa: S105  # nosec B105
    ]
    segments = build_up_segments(settings, match_id).sort_values("frame_start")
    passes = pd.concat(
        [
            _segment_passes(settings, segment, played, presses)
            for _, segment in segments.iterrows()
        ],
        ignore_index=True,
    )
    # A pass that ends one build-up and starts the next belongs to the next.
    passes = passes.drop_duplicates(["frame", "passer_id"], keep="last")
    return _mark_pressed(
        passes, presses, round(settings.press_window_seconds * FRAMES_PER_SECOND)
    )


class MatchReport(NamedTuple):
    """A team's triggered presses on its opponent's build-up in one match."""

    situations: pd.DataFrame
    receivers: pd.DataFrame
    presses: pd.DataFrame


def match_report(settings: Settings, match_id: int, team_id: int) -> MatchReport:
    """A team's triggered presses on its opponent's build-up in one match.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.
        team_id: The pressing team.

    Returns:
        Three tables, each counting the opponent's passes that were `chances` to
        press and how many a triggered press followed (`pressed`), most pressed
        first: `situations`, by the receiver's `role` and the pass `direction`;
        `receivers`, by `receiver` (shirt number and name). And `presses`: one row
        per triggered press with
        its `clock` (mm:ss), the `score` for the pressing team (e.g. "losing 0-1"),
        the `minutes_left` of normal time, its `trigger` (the pass it followed, or
        "other" when none was played in the window), the pass's `receiver`,
        `seconds_after` the pass, `n_pressing`, `peak_kmh` and `start_frame`.
    """
    passes, presses = _match_tables(settings, match_id)
    passes = passes[passes["defending_team_id"] == team_id]
    presses = presses[presses["team_id"] == team_id]
    return MatchReport(
        situations=_count(passes, ["role", "direction"]),
        receivers=_count(passes, ["receiver"]),
        presses=presses[PRESS_REPORT_COLUMNS].reset_index(drop=True),
    )


def match_triggered_presses(settings: Settings, match_id: int) -> pd.DataFrame:
    """Every triggered press in a match, by either team, with what came before it.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.

    Returns:
        One row per triggered press, with the `match_id`, the pressing `team_id`,
        `team` and `opponent` (SkillCorner's short names), then the columns of
        `match_report`'s `presses`.
    """
    return _match_tables(settings, match_id)[1]


def _match_tables(
    settings: Settings, match_id: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    # The match's passes with their receivers' names, and its triggered presses
    # with what came before each: detected once for both teams.
    match = load_match(settings, match_id)
    events = load_events(settings, match_id)
    names = {p.id: f"#{p.number} {p.short_name}" for p in match.players}
    teams = {t.id: t for t in (match.home_team, match.away_team)}
    presses = detect_triggered_presses(settings, match_id)
    passes = build_up_passes(settings, match_id, presses).assign(
        receiver=lambda p: p["receiver_id"].map(names)
    )

    window = round(settings.press_window_seconds * FRAMES_PER_SECOND)
    rows = []
    for _, press in presses.iterrows():
        start, team_id = int(press["start_frame"]), int(press["defending_team_id"])
        trigger = passes[
            passes["pressed"]
            & (passes["defending_team_id"] == team_id)
            & passes["frame"].between(start - window, start)
        ]
        clock = load_tracking(settings, match_id, start, start)["timestamp"].iloc[0]
        home, away = score_at(match, events, start)
        own, other = (home, away) if team_id == match.home_team.id else (away, home)
        state = "winning" if own > other else "losing" if own < other else "drawing"
        minutes, seconds = divmod(int(clock.total_seconds()), 60)
        rows.append({
            "match_id": match_id,
            "team_id": team_id,
            "team": teams[team_id].short_name,
            "opponent": teams[int(press["attacking_team_id"])].short_name,
            "clock": f"{minutes:02d}:{seconds:02d}",
            "score": f"{state} {own}-{other}",
            # The clock restarts at 45:00 in the second half, so 90:00 ends the match.
            "minutes_left": max(0, 90 - minutes - 1),
            "trigger": (
                f"{trigger['direction'].iloc[0]} pass to {trigger['role'].iloc[0]}"
                if not trigger.empty
                else "other"
            ),
            "receiver": trigger["receiver"].iloc[0] if not trigger.empty else None,
            "seconds_after": (
                (start - int(trigger["frame"].iloc[0])) / FRAMES_PER_SECOND
                if not trigger.empty
                else None
            ),
            "n_pressing": int(press["n_pressing"]),
            "peak_kmh": round(float(press["peak_kmh"]), 1),
            "start_frame": start,
        })
    columns = ["match_id", "team_id", "team", "opponent", *PRESS_REPORT_COLUMNS]
    return passes, pd.DataFrame(rows, columns=columns)


def _count(passes: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    chances = passes[passes["chance"]]
    return (
        chances
        .groupby(by, as_index=False)
        .agg(chances=("chance", "size"), pressed=("pressed", "sum"))
        .sort_values(["pressed", "chances"], ascending=False, ignore_index=True)
    )


def _segment_passes(
    settings: Settings,
    segment: pd.Series,
    played: pd.DataFrame,
    presses: pd.DataFrame,
) -> pd.DataFrame:
    window = round(settings.press_window_seconds * FRAMES_PER_SECOND)
    tail = round(settings.build_up_tail_seconds * FRAMES_PER_SECOND)
    settle = round(settings.press_restart_settle_seconds * FRAMES_PER_SECOND)
    gap = round(settings.press_gap_seconds * FRAMES_PER_SECOND)
    start, end = int(segment["frame_start"]), int(segment["frame_end"]) - tail
    earliest = start + settle if segment["starts_from_restart"] else start
    defending = int(segment["defending_team_id"])

    # SkillCorner starts a build-up at a reception, so the pass that starts it is
    # played just before: keep passes from up to one press window earlier.
    own = played[
        (played["team_id"] == segment["attacking_team_id"])
        & played["frame_end"].between(start - window, end)
    ]
    held = holding_shape(
        settings, defender_states(settings, segment_tracking(settings, segment))
    )
    hold_frames = held.index[held.to_numpy()]
    previous_presses = presses.loc[
        presses["defending_team_id"] == defending, "start_frame"
    ]
    frames = own["frame_end"].astype(int)
    # A press after the pass must start once the build-up has settled.
    chance = [
        (
            (hold_frames >= max(frame, earliest - 1)) & (hold_frames <= frame + window)
        ).any()
        and not ((previous_presses < frame) & (previous_presses > frame - gap)).any()
        for frame in frames
    ]
    return pd.DataFrame({
        "match_id": int(segment["match_id"]),
        "phase_index": int(segment["phase_index"]),
        "attacking_team_id": int(segment["attacking_team_id"]),
        "defending_team_id": defending,
        "frame": frames.to_numpy(),
        "passer_id": own["player_id"].astype(int).to_numpy(),
        "receiver_id": own["player_targeted_id"].astype(int).to_numpy(),
        "role": [ROLES[code] for code in own["player_targeted_position"]],
        "direction": [DIRECTIONS[d] for d in own["pass_direction"]],
        "chance": chance,
        "pressed": False,
    }).astype({"chance": bool})  # an empty list would leave it untyped


def _mark_pressed(
    passes: pd.DataFrame, presses: pd.DataFrame, window: int
) -> pd.DataFrame:
    # Each press goes to the last chance before it: the pass the team reacted to.
    passes = passes.copy()
    for _, press in presses.iterrows():
        start = int(press["start_frame"])
        before = passes[
            passes["chance"]
            & (passes["defending_team_id"] == press["defending_team_id"])
            & passes["frame"].between(start - window, start)
        ]
        if not before.empty:
            passes.loc[before["frame"].idxmax(), "pressed"] = True
    return passes[PASS_COLUMNS]
