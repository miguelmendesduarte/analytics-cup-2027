"""Match metadata: teams, players, pitch size and playing direction."""

from typing import Any, Literal

from pydantic import BaseModel, model_validator

from ..core.config import Settings


class Kit(BaseModel):
    """The kit a team wore in the match, as hex colours."""

    jersey_color: str
    number_color: str


class Team(BaseModel):
    """A team as described in the match metadata."""

    id: int
    name: str
    short_name: str
    kit: Kit


class Player(BaseModel):
    """A squad player as described in the match metadata."""

    id: int
    team_id: int
    short_name: str
    number: int


class Match(BaseModel):
    """Match metadata from `{match_id}_match.json`."""

    id: int
    pitch_length: float
    pitch_width: float
    home_team: Team
    away_team: Team
    home_team_side: list[Literal["left_to_right", "right_to_left"]]  # one per period
    players: list[Player]

    @model_validator(mode="before")
    @classmethod
    def _nest_kits(cls, data: dict[str, Any]) -> dict[str, Any]:
        return {
            **data,
            "home_team": {**data["home_team"], "kit": data["home_team_kit"]},
            "away_team": {**data["away_team"], "kit": data["away_team_kit"]},
        }


def match_ids(settings: Settings) -> list[int]:
    """The ids of the matches in the data directory, in order.

    Args:
        settings: Application settings.

    Returns:
        SkillCorner match ids.
    """
    return sorted(int(path.name) for path in (settings.data_dir / "matches").iterdir())


def load_match(settings: Settings, match_id: int) -> Match:
    """Load the metadata of a match.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.

    Returns:
        The match metadata.

    Raises:
        FileNotFoundError: If the match is not in the data directory.
        pydantic.ValidationError: If the file does not match the expected schema.
    """
    path = settings.data_dir / "matches" / str(match_id) / f"{match_id}_match.json"
    return Match.model_validate_json(path.read_text(encoding="utf-8"))
