"""A triggered press when SkillCorner logs an engagement: who pressed, who it logged."""

import pandas as pd
from matplotlib.axes import Axes

from ..loading.match import Match
from .pitch import highlight_rings, plot_frame


def plot_logged_engagement(
    match: Match,
    tracking: pd.DataFrame,
    events: pd.DataFrame,
    press: pd.Series,
    engagement: pd.Series,
) -> Axes:
    """Draw the pitch when SkillCorner logs an engagement during a triggered press.

    Every pressing player is ringed, as in the press clips, and the player
    SkillCorner logged is named.

    Args:
        match: Metadata of the match.
        tracking: The press's segment tracking, as returned by `segment_tracking`.
        events: Events of the match as returned by `load_events`, for the score.
        press: A row of `detect_triggered_presses`.
        engagement: A row of `triggered_press_engagements` for that press.

    Returns:
        The axes, so callers can add to the drawing.

    Raises:
        FrameNotLoadedError: If the engagement's frame is not in `tracking`.
    """
    frame = int(engagement["frame_start"])
    ax = plot_frame(match, tracking, events, frame)
    rows = tracking[tracking["frame"] == frame]
    pressers = rows[rows["player_id"].isin(press["pressers"])]
    highlight_rings(ax).set_offsets(pressers[["x", "y"]].to_numpy())
    logged = rows[rows["player_id"] == engagement["player_id"]].iloc[0]
    ax.annotate(
        f"SkillCorner: {engagement['event_subtype']}",
        xy=(logged["x"], logged["y"]),
        xytext=(40, -15),
        textcoords="offset points",
        ha="left",
        va="center",
        color="white",
        fontsize=10,
        fontweight="bold",
        # A dark box keeps the label legible over the pitch lines and players.
        bbox={"boxstyle": "round,pad=0.3", "fc": "#0b0b0b", "ec": "none", "alpha": 0.8},
        arrowprops={"arrowstyle": "-", "color": "white", "lw": 1.2, "shrinkB": 12},
        zorder=7,
    )
    return ax
