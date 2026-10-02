"""Animate a play frame by frame on a pitch."""

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.animation import FuncAnimation
from matplotlib.artist import Artist

from ..loading.match import Match
from .pitch import FrameArtists, pitch_figure

FRAME_INTERVAL_MS = 100  # tracking is 10 frames per second, so this plays in real time


def animate_play(
    match: Match, tracking: pd.DataFrame, events: pd.DataFrame
) -> FuncAnimation:
    """Animate every frame in the tracking data, in order.

    Args:
        match: Metadata of the match the tracking belongs to.
        tracking: Positions as returned by `load_tracking`.
        events: Events of the match as returned by `load_events`, for the score.

    Returns:
        The animation. Save it with `anim.save("play.mp4")` (needs ffmpeg) or
        `anim.save("play.gif")`.
    """
    fig, ax = pitch_figure(match)
    plt.close(fig)  # otherwise notebooks also show the empty figure
    artists = FrameArtists(ax, match, events)
    frames = dict(list(tracking.groupby("frame")))

    def draw(frame: int) -> list[Artist]:
        artists.show(frames[frame])
        return ax.get_children()

    return FuncAnimation(fig, draw, frames=sorted(frames), interval=FRAME_INTERVAL_MS)
