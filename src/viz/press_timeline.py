"""Chart of a triggered press: each defending player's forward speed around its start."""

from typing import cast

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from ..core.config import Settings
from ..loading.match import Match, Team
from ..loading.tracking import FRAMES_PER_SECOND
from ..processing.press import defender_states

SECONDS_BEFORE = 3.0  # shown before the trigger; after it, the detection window
LABEL_GAP_KMH = 1.5  # closest two end labels may sit, in km/h

INK, INK_SECONDARY, MUTED, RULE, SURFACE = (
    "#0b0b0b",
    "#52514e",
    "#898781",
    "#c3c2b7",
    "#fcfcfb",
)
JOINED, ALREADY_MOVING, OTHER = "#2a78d6", "#eb6834", "#e4e3dd"

# How the clubs are commonly called; SkillCorner's names are formal or abbreviated.
COMMON_NAMES = {
    "Adelaide United Football Club": "Adelaide United",
    "Auckland FC": "Auckland FC",
    "Brisbane Roar FC": "Brisbane Roar",
    "Central Coast Mariners Football Club": "Central Coast Mariners",
    "Macarthur FC": "Macarthur FC",
    "Melbourne City FC": "Melbourne City",
    "Melbourne Victory Football Club": "Melbourne Victory",
    "Newcastle United Jets FC": "Newcastle Jets",
    "Perth Glory Football Club": "Perth Glory",
    "Sydney Football Club": "Sydney FC",
    "Wellington Phoenix FC": "Wellington Phoenix",
    "Western Sydney Wanderers FC": "Western Sydney Wanderers",
    "Western United": "Western United",
}


def common_name(team: Team) -> str:
    """The name a club is commonly called by, e.g. "Sydney FC".

    Args:
        team: A team from the match metadata.

    Returns:
        The common name, or SkillCorner's full name for clubs not listed.
    """
    return COMMON_NAMES.get(team.name, team.name)


def plot_triggered_press_timeline(
    settings: Settings, match: Match, tracking: pd.DataFrame, press: pd.Series
) -> Figure:
    """Plot each defending player's forward speed around a triggered press's start.

    Players who press are coloured by whether they joined from holding position or
    were already moving (in any direction) before the press; the others are
    background lines.

    Args:
        settings: Application settings.
        match: Metadata of the match.
        tracking: The press's segment tracking, as returned by `segment_tracking`.
        press: A row of `detect_triggered_presses`.

    Returns:
        The figure.
    """
    states = defender_states(settings, tracking)
    trigger = int(press["start_frame"])
    hold = states[
        states["frame"].between(
            trigger - round(settings.press_hold_seconds * FRAMES_PER_SECOND),
            trigger - 1,
        )
    ]
    already_moving = set(hold.loc[hold["active"], "player_id"])
    during = states[
        states["frame"].between(
            trigger,
            trigger + round(settings.press_window_seconds * FRAMES_PER_SECOND),
        )
    ]
    pressers = set(during.loc[during["pressing"], "player_id"])
    view = states.assign(t=(states["frame"] - trigger) / FRAMES_PER_SECOND)
    seconds_after = settings.press_window_seconds
    view = view[view["t"].between(-SECONDS_BEFORE, seconds_after)]

    team, opponent = (
        (match.home_team, match.away_team)
        if press["defending_team_id"] == match.home_team.id
        else (match.away_team, match.home_team)
    )
    # Shirt number first, as on the dots in the play's animation.
    names = {
        player.id: f"#{player.number} {player.short_name}" for player in match.players
    }

    fig, ax = plt.subplots(figsize=(10, 6), facecolor=SURFACE)
    fig.subplots_adjust(left=0.06, right=0.83, top=0.84, bottom=0.08)
    ax.set_facecolor(SURFACE)
    ax.axhline(0, color=RULE, lw=1, zorder=1)
    ax.axhline(settings.press_jog_kmh, color=RULE, lw=1, zorder=1)
    ax.text(
        -SECONDS_BEFORE,
        settings.press_jog_kmh + 0.4,
        f"jogging pace ({settings.press_jog_kmh:g} km/h)",
        color=MUTED,
        fontsize=8,
    )

    clock = tracking.loc[tracking["frame"] == trigger, "timestamp"].iloc[0]
    minutes, seconds = divmod(int(clock.total_seconds()), 60)
    # Labels sit at fixed heights of the chart, whatever the speeds plotted.
    top_of_chart = ax.get_xaxis_transform()
    ax.axvline(0, color=INK, lw=1.2, zorder=3)
    ax.text(
        0.08,
        0.97,
        "Triggered press starts",
        transform=top_of_chart,
        color=INK,
        fontsize=10,
        fontweight="bold",
        va="top",
    )
    ax.text(
        0.08,
        0.92,
        f"{minutes:02d}:{seconds:02d}",
        transform=top_of_chart,
        color=INK_SECONDARY,
        fontsize=8.5,
        va="top",
    )

    line_ends = []
    for player_id, player in view.groupby("player_id"):
        if player_id not in pressers:
            _plot_by_visibility(ax, player, OTHER, lw=1, zorder=2)
            continue
        colour = ALREADY_MOVING if player_id in already_moving else JOINED
        _plot_by_visibility(ax, player, colour, lw=2, zorder=4)
        last = player.iloc[-1]
        ax.scatter(
            last["t"],
            last["forward_kmh"],
            s=36,
            color=colour,
            edgecolor=SURFACE,
            linewidth=2,
            zorder=5,
        )
        line_ends.append((float(last["forward_kmh"]), names[cast(int, player_id)]))
    _label_line_ends(ax, line_ends, seconds_after)

    # Same as the press's peak_kmh: the fastest presser after the press starts.
    after_start = view[view["player_id"].isin(pressers) & (view["t"] >= 0)]
    fastest = after_start.nlargest(1, "forward_kmh").iloc[0]
    ax.scatter(
        fastest["t"],
        fastest["forward_kmh"],
        s=30,
        color=ALREADY_MOVING if fastest["player_id"] in already_moving else JOINED,
        edgecolor=SURFACE,
        linewidth=2,
        zorder=6,
    )
    ax.annotate(
        f"{fastest['forward_kmh']:.0f} km/h",
        xy=(fastest["t"], fastest["forward_kmh"]),
        xytext=(0, 9),
        textcoords="offset points",
        ha="center",
        color=INK,
        fontsize=8.5,
    )

    for row, (colour, style, label) in enumerate([
        (JOINED, "-", "joined from holding position"),
        (ALREADY_MOVING, "-", "already moving before the press"),
        (RULE, "-", "other players"),
        (MUTED, (0, (2, 2)), "dashed: off camera (estimated)"),
    ]):
        y = 0.96 - row * 0.055
        ax.plot(
            [-SECONDS_BEFORE + 0.05, -SECONDS_BEFORE + 0.35],
            [y, y],
            transform=top_of_chart,
            color=colour,
            lw=2.5 if style == "-" else 1.5,
            linestyle=style,
            solid_capstyle="round",
        )
        ax.text(
            -SECONDS_BEFORE + 0.45,
            y,
            label,
            transform=top_of_chart,
            color=INK_SECONDARY,
            fontsize=9,
            va="center",
        )

    ax.set_xlim(-SECONDS_BEFORE, seconds_after)
    # Fit the speeds, leaving the top quarter free for the labels above.
    ax.set_ylim(
        min(-2.0, view["forward_kmh"].min() - 1),
        view["forward_kmh"].max() / 0.75,
    )
    ax.set_yticks([0, settings.press_jog_kmh], ["0", f"{settings.press_jog_kmh:g}"])
    seconds_ticks = range(-int(SECONDS_BEFORE), int(seconds_after) + 1)
    ax.set_xticks(seconds_ticks, [f"{s:+d} s" if s else "0" for s in seconds_ticks])
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.tick_params(length=0, colors=MUTED)

    fig.text(
        0.06,
        0.95,
        f"Trigger pulled: {common_name(team)} press as one",
        fontsize=15,
        fontweight="bold",
        color=INK,
    )
    fig.text(
        0.06,
        0.90,
        f"Forward speed of each {common_name(team)} player (km/h) as they press"
        f" {common_name(opponent)}'s build-up",
        fontsize=10,
        color=INK_SECONDARY,
    )
    return fig


def _plot_by_visibility(
    ax: plt.Axes, player: pd.DataFrame, colour: str, lw: float, zorder: int
) -> None:
    # Solid while the camera sees the player, dashed while his position is estimated.
    visible = player["is_detected"].to_numpy()
    run_starts = [0] + [
        i for i in range(1, len(player)) if visible[i] != visible[i - 1]
    ]
    for start, end in zip(run_starts, [*run_starts[1:], len(player)], strict=True):
        run = player.iloc[
            start : min(end + 1, len(player))
        ]  # overlap one point: no gaps
        ax.plot(
            run["t"],
            run["forward_kmh"],
            color=colour,
            lw=lw,
            zorder=zorder,
            linestyle="-" if visible[start] else (0, (2, 2)),
            solid_capstyle="round",
            solid_joinstyle="round",
        )


def _label_line_ends(
    ax: plt.Axes, line_ends: list[tuple[float, str]], x_end: float
) -> None:
    line_ends = sorted(line_ends)
    label_ys = [y for y, _ in line_ends]
    # Push neighbouring labels apart until none are closer than LABEL_GAP_KMH.
    for _ in range(200):
        moved = False
        for i in range(1, len(label_ys)):
            gap = label_ys[i] - label_ys[i - 1]
            if gap < LABEL_GAP_KMH:
                push = (LABEL_GAP_KMH - gap) / 2
                label_ys[i - 1] -= push
                label_ys[i] += push
                moved = True
        if not moved:
            break
    for (y, name), label_y in zip(line_ends, label_ys, strict=True):
        ax.annotate(
            name,
            xy=(x_end, y),
            xytext=(x_end + 0.3, label_y),
            va="center",
            fontsize=9,
            color=INK,
            arrowprops={
                "arrowstyle": "-",
                "color": RULE,
                "lw": 0.8,
                "shrinkA": 0,
                "shrinkB": 5,
            },
            annotation_clip=False,
        )
