"""Our triggered presses next to SkillCorner's on-ball engagements and pressing
chains."""

import pandas as pd

from ..core.config import Settings
from ..loading.events import load_events
from ..loading.phases import load_phases
from ..loading.tracking import FRAMES_PER_SECOND

ENGAGEMENT_COLUMNS = [
    "event_id",
    "frame_start",
    "player_id",
    "event_subtype",
    "pressing_chain_index",
    "pressing_chain_end_type",
]


def triggered_press_engagements(
    settings: Settings, match_id: int, presses: pd.DataFrame
) -> pd.DataFrame:
    """On-ball engagements by each triggered press's pressers, within its window.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.
        presses: The match's triggered presses, as returned by
            `detect_triggered_presses`.

    Returns:
        One row per engagement that starts within `press_window_seconds` of a press
        start and is by one of that press's pressers: the press's `start_frame` and
        `ENGAGEMENT_COLUMNS`. `pressing_chain_index` is missing when the engagement
        is not part of a pressing chain.
    """
    engagements = _engagements(load_events(settings, match_id))
    window = round(settings.press_window_seconds * FRAMES_PER_SECOND)
    matched = []
    for _, press in presses.iterrows():
        start = int(press["start_frame"])
        by_pressers = engagements[
            engagements["frame_start"].between(start, start + window)
            & engagements["player_id"].isin(press["pressers"])
        ]
        matched.append(by_pressers[ENGAGEMENT_COLUMNS].assign(start_frame=start))
    # The empty case keeps the events' column types, as a typeless frame would not.
    found = (
        pd.concat(matched)
        if matched
        else engagements[ENGAGEMENT_COLUMNS].iloc[:0].assign(start_frame=0)
    )
    return found[["start_frame", *ENGAGEMENT_COLUMNS]]


def build_up_chains(settings: Settings, match_id: int) -> pd.DataFrame:
    """SkillCorner's pressing chains that start in a build-up.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.

    Returns:
        One row per chain whose first engagement falls in a SkillCorner build-up
        phase, with `pressing_chain_index`, `defending_team_id`, `phase_index` and
        `frame_start` (of the first engagement), `n_engagements` and
        `pressing_chain_end_type`.
    """
    engagements = _engagements(load_events(settings, match_id))
    in_chains = engagements[engagements["pressing_chain_index"].notna()]
    # Events are in time order, so "first" is the chain's first engagement.
    chains = in_chains.groupby("pressing_chain_index", as_index=False).agg(
        defending_team_id=("team_id", "first"),
        phase_index=("phase_index", "first"),
        frame_start=("frame_start", "first"),
        n_engagements=("event_id", "size"),
        pressing_chain_end_type=("pressing_chain_end_type", "first"),
    )
    phases = load_phases(settings, match_id)
    build_ups = phases.loc[
        phases["team_in_possession_phase_type"] == "build_up", "index"
    ]
    return chains[chains["phase_index"].isin(build_ups)].reset_index(drop=True)


def _engagements(events: pd.DataFrame) -> pd.DataFrame:
    return events[events["event_type"] == "on_ball_engagement"]
