"""SkillCorner phases of play: build-up, create, finish, transition and so on."""

import pandas as pd

from ..core.config import Settings


def load_phases(settings: Settings, match_id: int) -> pd.DataFrame:
    """Load the phases of play of a match.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.

    Returns:
        One row per phase, ordered by `frame_start`.

    Raises:
        FileNotFoundError: If the match is not in the data directory.
    """
    path = (
        settings.data_dir / "matches" / str(match_id) / f"{match_id}_phases_of_play.csv"
    )
    phases = pd.read_csv(path)
    return phases.sort_values("frame_start", kind="stable", ignore_index=True)
