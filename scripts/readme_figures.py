"""Make the README's two figures from the 87:16 triggered press, Western United v
Melbourne Victory: the play, with each presser ringed as he joins, and its chart.

    uv run python scripts/readme_figures.py
"""

from pathlib import Path

import matplotlib as mpl

from src.core.config import Settings, get_settings
from src.loading.events import load_events
from src.loading.match import load_match
from src.loading.tracking import FRAMES_PER_SECOND
from src.processing.build_up import build_up_segments, segment_tracking
from src.processing.press import detect_triggered_presses, jog_starts
from src.viz.animation import animate_play
from src.viz.press_timeline import plot_triggered_press_timeline

OUT_DIR = Path(__file__).resolve().parents[1] / "docs" / "figures"
MATCH_ID, PHASE_INDEX = 1959846, 432  # Melbourne Victory v Western United, 87:16
SECONDS_AROUND = 3  # clip length either side of the start, as the chart shows


def make_figures(settings: Settings) -> None:
    """Save the play as a GIF and its chart as a PNG in `OUT_DIR`.

    Args:
        settings: Application settings.
    """
    mpl.use("Agg")
    match = load_match(settings, MATCH_ID)
    presses = detect_triggered_presses(settings, MATCH_ID)
    press = presses[presses["phase_index"] == PHASE_INDEX].iloc[0]
    segments = build_up_segments(settings, MATCH_ID)
    segment = segments[segments["phase_index"] == PHASE_INDEX].iloc[0]
    tracking = segment_tracking(settings, segment)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    plot_triggered_press_timeline(settings, match, tracking, press).savefig(
        OUT_DIR / "triggered_press_chart.png", dpi=150
    )

    start, around = int(press["start_frame"]), SECONDS_AROUND * FRAMES_PER_SECOND
    clip = tracking[tracking["frame"].between(start - around, start + around)]
    animate_play(
        match,
        clip,
        load_events(settings, MATCH_ID),
        jog_starts(settings, tracking, press),
    ).save(OUT_DIR / "triggered_press.gif", dpi=100)


if __name__ == "__main__":
    make_figures(get_settings())
