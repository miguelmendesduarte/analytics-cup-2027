"""Animate a play frame by frame on a pitch."""

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.animation import FuncAnimation
from matplotlib.artist import Artist

from ..loading.match import Match
from .pitch import PLAYER_SIZE, FrameArtists, pitch_figure

FRAME_INTERVAL_MS = 100  # tracking is 10 frames per second, so this plays in real time
HIGHLIGHT_COLOR = "#d6248a"  # magenta: clashes with neither the pitch nor the kits


def animate_play(
    match: Match,
    tracking: pd.DataFrame,
    events: pd.DataFrame,
    highlights: dict[int, int] | None = None,
) -> FuncAnimation:
    """Animate every frame in the tracking data, in order.

    Args:
        match: Metadata of the match the tracking belongs to.
        tracking: Positions as returned by `load_tracking`.
        events: Events of the match as returned by `load_events`, for the score.
        highlights: Players to ring, each from the given frame on, e.g. the
            pressing players from `jog_starts`.

    Returns:
        The animation. Save it with `anim.save("play.mp4")` (needs ffmpeg) or
        `anim.save("play.gif")`.
    """
    highlights = highlights or {}
    fig, ax = pitch_figure(match)
    plt.close(fig)  # otherwise notebooks also show the empty figure
    artists = FrameArtists(ax, match, events)
    rings = ax.scatter(
        [],
        [],
        s=PLAYER_SIZE * 2.1,
        facecolors="none",
        edgecolors=HIGHLIGHT_COLOR,
        linewidths=3,
        zorder=6,
    )
    frames = dict(list(tracking.groupby("frame")))

    def draw(frame: int) -> list[Artist]:
        rows = frames[frame]
        artists.show(rows)
        ringed = [pid for pid, since in highlights.items() if since <= frame]
        rings.set_offsets(
            rows.loc[rows["player_id"].isin(ringed), ["x", "y"]].to_numpy()
        )
        return ax.get_children()

    return FuncAnimation(fig, draw, frames=sorted(frames), interval=FRAME_INTERVAL_MS)
