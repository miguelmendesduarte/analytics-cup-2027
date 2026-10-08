"""Triggered presses: a defence holding shape that suddenly jumps forward together."""

from typing import Any, cast

import pandas as pd

from ..core.config import Settings
from ..loading.tracking import FRAMES_PER_SECOND
from .build_up import build_up_segments, segment_tracking
from .movement import add_movement

KMH_PER_MS = 3.6

PRESS_COLUMNS = [
    "match_id",
    "phase_index",
    "attacking_team_id",
    "defending_team_id",
    "start_frame",
    "formed_frame",
    "pressers",
    "n_pressing",
    "n_new",
    "peak_kmh",
]


def _frames(settings_seconds: float) -> int:
    return round(settings_seconds * FRAMES_PER_SECOND)


def defender_states(settings: Settings, tracking: pd.DataFrame) -> pd.DataFrame:
    """Each defender's speeds and press-related state, frame by frame.

    Args:
        settings: Application settings.
        tracking: A segment's tracking, as returned by `segment_tracking`.

    Returns:
        One row per defender per frame (from each defender's second frame), with
        `frame`, `player_id`, `is_detected`, `speed_kmh`, `forward_kmh` (towards the
        attacking team's goal), `active` (no longer holding position: faster than
        `press_jog_kmh`) and `pressing` (jogging forward for the last
        `press_sustain_seconds`, whether detected on camera or extrapolated).
    """
    moving = add_movement(tracking)
    defenders = moving[moving["role"] == "defender"].dropna(subset=["vx"])
    defenders = defenders.sort_values(["player_id", "frame"])
    forward = -defenders["vx"] * KMH_PER_MS
    speed = defenders["speed"] * KMH_PER_MS
    jogging = forward >= settings.press_jog_kmh
    sustain = _frames(settings.press_sustain_seconds)
    pressing = (
        jogging
        .astype(int)
        .groupby(defenders["player_id"])
        .transform(lambda v: v.rolling(sustain).min())
        == 1
    )
    return defenders.assign(
        speed_kmh=speed,
        forward_kmh=forward,
        active=speed > settings.press_jog_kmh,
        pressing=pressing,
    )[
        [
            "frame",
            "player_id",
            "is_detected",
            "speed_kmh",
            "forward_kmh",
            "active",
            "pressing",
        ]
    ]


def holding_shape(settings: Settings, states: pd.DataFrame) -> pd.Series:
    """Whether the defence holds its shape, frame by frame.

    Args:
        settings: Application settings.
        states: Defender states, as returned by `defender_states`.

    Returns:
        A boolean Series indexed by frame: true when, for the last
        `press_hold_seconds`, at most `press_max_active` defenders were active.
    """
    n_active = states.groupby("frame")["active"].sum()
    held = (n_active <= settings.press_max_active).astype(int)
    return held.rolling(_frames(settings.press_hold_seconds)).min() == 1


def detect_triggered_presses(settings: Settings, match_id: int) -> pd.DataFrame:
    """Find the triggered presses in a match's build-ups.

    A triggered press starts the moment a hold breaks (the defence holds shape: at most
    `press_max_active` defenders faster than `press_jog_kmh`, in any direction, for
    `press_hold_seconds`) after which, within `press_window_seconds`, at least
    `press_min_new` defenders who were holding position throughout the hold are
    pressing at once. It must start within the build-up,
    `press_restart_settle_seconds` after a restart, and `press_gap_seconds` after
    the same team's previous press.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.

    Returns:
        One row per triggered press, with columns `PRESS_COLUMNS`: the frame the hold breaks
        (`start_frame`) and the frame the press is formed; then, over the
        `press_window_seconds` after the start, the ids of the defenders who pressed
        (`pressers`), how many they were (`n_pressing`), how many of them joined from holding position (`n_new`) and
        the fastest forward speed among them (`peak_kmh`).
    """
    segments = build_up_segments(settings, match_id).sort_values("frame_start")
    candidates = [
        candidate
        for _, segment in segments.iterrows()
        for candidate in _segment_candidates(
            settings,
            segment,
            defender_states(settings, segment_tracking(settings, segment)),
        )
    ]
    return pd.DataFrame(
        _apply_gap(candidates, _frames(settings.press_gap_seconds)),
        columns=PRESS_COLUMNS,
    )


def _segment_candidates(
    settings: Settings, segment: pd.Series, states: pd.DataFrame
) -> list[dict[str, Any]]:
    hold = _frames(settings.press_hold_seconds)
    sustain = _frames(settings.press_sustain_seconds)
    window = _frames(settings.press_window_seconds)
    build_up_end = int(segment["frame_end"]) - _frames(settings.build_up_tail_seconds)
    earliest = int(segment["frame_start"])
    if segment["starts_from_restart"]:
        earliest += _frames(settings.press_restart_settle_seconds)

    held = holding_shape(settings, states)
    hold_ends = held.index[held.to_numpy()]
    n_pressing = states.groupby("frame")["pressing"].sum()

    candidates = []
    for formed in n_pressing.index[n_pressing >= settings.press_min_new]:
        # The hold must end before the pressers started jogging.
        ends = hold_ends[
            (hold_ends >= formed - window) & (hold_ends <= formed - sustain)
        ]
        if ends.empty:
            continue
        start = int(ends.max()) + 1  # the press starts the frame the hold breaks
        if not earliest <= start <= build_up_end:
            continue
        during_hold = states[states["frame"].between(start - hold, start - 1)]
        already_active = set(during_hold.loc[during_hold["active"], "player_id"])
        now = states[states["frame"] == formed]
        pressers = set(now.loc[now["pressing"], "player_id"])
        if len(pressers - already_active) < settings.press_min_new:
            continue
        candidates.append({
            "match_id": int(segment["match_id"]),
            "phase_index": int(segment["phase_index"]),
            "attacking_team_id": int(segment["attacking_team_id"]),
            "defending_team_id": int(segment["defending_team_id"]),
            "start_frame": start,
            "formed_frame": int(formed),
            **_size(settings, states, start, already_active),
        })
    return candidates


def _size(
    settings: Settings, states: pd.DataFrame, start: int, already_active: set[Any]
) -> dict[str, Any]:
    # Everyone who presses at some point in the window, as the press chart shows.
    after = states[
        states["frame"].between(start, start + _frames(settings.press_window_seconds))
    ]
    pressers = after[after["player_id"].isin(after.loc[after["pressing"], "player_id"])]
    return {
        "pressers": sorted(int(pid) for pid in pressers["player_id"].unique()),
        "n_pressing": int(pressers["player_id"].nunique()),
        "n_new": len(set(pressers["player_id"]) - already_active),
        "peak_kmh": float(pressers["forward_kmh"].max()),
    }


def jog_starts(
    settings: Settings, tracking: pd.DataFrame, press: pd.Series
) -> dict[int, int]:
    """When each player in a triggered press started jogging forward.

    Args:
        settings: Application settings.
        tracking: The press's segment tracking, as returned by `segment_tracking`.
        press: A row of `detect_triggered_presses`.

    Returns:
        For every player pressing within `press_window_seconds` of the press start,
        the first frame of the jogging-forward run that made him a presser. It falls
        before the press start for players already moving.
    """
    states = defender_states(settings, tracking)
    start = int(press["start_frame"])
    window = states["frame"].between(
        start, start + _frames(settings.press_window_seconds)
    )
    starts = {}
    for player_id, player in states.groupby("player_id"):
        pressing = player.loc[window[player.index] & player["pressing"], "frame"]
        if pressing.empty:
            continue
        before = player[player["frame"] <= pressing.min()]
        not_jogging = before.loc[
            before["forward_kmh"] < settings.press_jog_kmh, "frame"
        ]
        run_start = (
            not_jogging.max() + 1 if not not_jogging.empty else before["frame"].min()
        )
        starts[cast(int, player_id)] = int(run_start)
    return starts


def _apply_gap(candidates: list[dict[str, Any]], gap: int) -> list[dict[str, Any]]:
    presses = []
    last_start: dict[int, int] = {}
    for candidate in sorted(candidates, key=lambda c: c["formed_frame"]):
        team = candidate["defending_team_id"]
        if candidate["start_frame"] < last_start.get(team, -gap) + gap:
            continue
        presses.append(candidate)
        last_start[team] = candidate["start_frame"]
    return presses
