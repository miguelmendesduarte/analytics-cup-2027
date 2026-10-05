"""Draw tracking frames on a pitch."""

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.collections import PathCollection
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from matplotlib.text import Text
from mplsoccer import Pitch

from ..loading.events import score_at
from ..loading.match import Match

FIGURE_WIDTH = 10  # inches; height follows from the pitch shape
TITLE_HEIGHT = 0.4  # inches
PITCH_COLOR = "#3d8b37"  # not "grass": its texture bloats animations
PLAYER_SIZE = 300
BALL_SIZE = 40
UNDETECTED_ALPHA = 0.5  # players off camera, whose position SkillCorner extrapolated
HIGHLIGHT_COLOR = "#d6248a"  # magenta: clashes with neither the pitch nor the kits


class FrameNotLoadedError(ValueError):
    """The requested frame is not in the tracking data."""

    def __init__(self, frame: int) -> None:
        super().__init__(f"Frame {frame} is not in the tracking data")


def draw_pitch(match: Match, ax: Axes | None = None) -> Axes:
    """Draw an empty pitch at the match's dimensions.

    Args:
        match: Metadata of the match.
        ax: Axes to draw on. A new figure sized to the pitch is created if omitted.

    Returns:
        The axes the pitch was drawn on.
    """
    if ax is None:
        return pitch_figure(match)[1]
    Pitch(
        pitch_type="skillcorner",
        pitch_length=match.pitch_length,
        pitch_width=match.pitch_width,
        pitch_color=PITCH_COLOR,
        line_color="white",
    ).draw(ax=ax)
    return ax


def pitch_figure(match: Match) -> tuple[Figure, Axes]:
    """Create a figure with a pitch drawn on it, sized to leave no white margins.

    Args:
        match: Metadata of the match.

    Returns:
        The figure and the axes holding the pitch.
    """
    fig, ax = plt.subplots(layout="constrained")
    draw_pitch(match, ax)
    width = abs(ax.get_xlim()[1] - ax.get_xlim()[0])
    height = abs(ax.get_ylim()[1] - ax.get_ylim()[0])
    fig.set_size_inches(FIGURE_WIDTH, FIGURE_WIDTH * height / width + TITLE_HEIGHT)
    # Lay out once with a stand-in title, then freeze: re-laying out every
    # animation frame costs ~20% of the render time.
    ax.set_title(" ")
    fig.canvas.draw()
    fig.set_layout_engine("none")
    return fig, ax


def _clock(timestamp: pd.Timedelta) -> str:
    if pd.isna(timestamp):
        return ""
    seconds = int(timestamp.total_seconds())
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class FrameArtists:
    """Players, ball and header on a pitch, moved in place from frame to frame."""

    def __init__(self, ax: Axes, match: Match, events: pd.DataFrame) -> None:
        """Create the artists, empty until `show` is called.

        Args:
            ax: Axes with a pitch drawn on them.
            match: Metadata of the match.
            events: Events of the match as returned by `load_events`, for the score.
        """
        self._ax = ax
        self._match = match
        self._events = events
        self._kits = {team.id: team.kit for team in (match.home_team, match.away_team)}
        self._players = {player.id: player for player in match.players}
        self._dots = ax.scatter([], [], s=PLAYER_SIZE, edgecolors="black", zorder=3)
        self._ball = ax.scatter(
            [], [], s=BALL_SIZE, color="white", edgecolors="black", zorder=5
        )
        self._numbers: list[Text] = []

    def show(self, rows: pd.DataFrame) -> None:
        """Move the artists to one frame.

        Args:
            rows: Tracking rows of a single frame.

        Raises:
            KeyError: If a tracked player is not in the match squad.
        """
        on_pitch = rows[rows["player_id"].notna()]
        players = [self._players[pid] for pid in on_pitch["player_id"]]
        kits = [self._kits[player.team_id] for player in players]
        xy = on_pitch[["x", "y"]].to_numpy()

        self._dots.set_offsets(xy)
        self._dots.set_facecolor([
            to_rgba(kit.jersey_color, 1.0 if detected else UNDETECTED_ALPHA)
            for kit, detected in zip(kits, on_pitch["is_detected"], strict=True)
        ])

        while len(self._numbers) < len(players):
            self._numbers.append(
                self._ax.text(0, 0, "", fontsize=8, ha="center", va="center", zorder=4)
            )
        for text in self._numbers:
            text.set_visible(False)
        for text, player, kit, (x, y) in zip(
            self._numbers, players, kits, xy, strict=False
        ):
            text.set(
                position=(x, y),
                text=str(player.number),
                color=kit.number_color,
                visible=True,
            )

        ball = rows[rows["player_id"].isna()]
        self._ball.set_offsets(ball[["x", "y"]].to_numpy())

        home, away = score_at(self._match, self._events, int(rows["frame"].iloc[0]))
        self._ax.set_title(
            f"{self._match.home_team.short_name} {home}-{away}"
            f" {self._match.away_team.short_name}"
            f"   {_clock(rows['timestamp'].iloc[0])}"
        )


def highlight_rings(ax: Axes) -> PathCollection:
    """Empty magenta rings, to place around highlighted players with `set_offsets`.

    Args:
        ax: Axes with a pitch drawn on them.

    Returns:
        The rings' artist.
    """
    return ax.scatter(
        [],
        [],
        s=PLAYER_SIZE * 2.1,
        facecolors="none",
        edgecolors=HIGHLIGHT_COLOR,
        linewidths=3,
        zorder=6,
    )


def plot_frame(
    match: Match,
    tracking: pd.DataFrame,
    events: pd.DataFrame,
    frame: int,
    ax: Axes | None = None,
) -> Axes:
    """Draw players and ball at one frame, with teams, score and clock as the title.

    Args:
        match: Metadata of the match the tracking belongs to.
        tracking: Positions as returned by `load_tracking`.
        events: Events of the match as returned by `load_events`, for the score.
        frame: Frame to draw.
        ax: Axes to draw on. A new figure is created if omitted.

    Returns:
        The axes, so callers can add to the drawing.

    Raises:
        FrameNotLoadedError: If `frame` is not in `tracking`.
        KeyError: If a tracked player is not in the match squad.
    """
    rows = tracking[tracking["frame"] == frame]
    if rows.empty:  # every loaded frame has at least a ball row
        raise FrameNotLoadedError(frame)
    ax = draw_pitch(match, ax)
    FrameArtists(ax, match, events).show(rows)
    return ax
