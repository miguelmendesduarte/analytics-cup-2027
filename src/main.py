"""Entry point: detect the triggered presses in every match, or report one match.

uv run -m src.main                                    # every match, as CSV
uv run -m src.main report --match 1927964 --team 867  # one team's match report
"""

import click
import pandas as pd
from loguru import logger

from .core.config import Settings, get_settings
from .core.logging import configure_logging
from .loading.match import load_match, match_ids
from .processing.report import match_report, match_triggered_presses


class UnknownTeamError(ValueError):
    """The team did not play in the match."""

    def __init__(self, team_id: int, match_id: int, teams: str) -> None:
        super().__init__(f"Team {team_id} did not play match {match_id}: {teams}")


def detect_all(settings: Settings) -> pd.DataFrame:
    """Detect the triggered presses in every match and save them as a CSV.

    Args:
        settings: Application settings.

    Returns:
        One row per triggered press, as returned by `match_triggered_presses`,
        also saved to `triggered_presses.csv` in `settings.outputs_dir`.
    """
    found = []
    for match_id in match_ids(settings):
        match = load_match(settings, match_id)
        presses = match_triggered_presses(settings, match_id)
        logger.info(
            f"{match.home_team.short_name} v {match.away_team.short_name}"
            f" ({match_id}): {len(presses)} triggered presses"
        )
        found.append(presses)
    presses = pd.concat(found, ignore_index=True)

    settings.outputs_dir.mkdir(parents=True, exist_ok=True)
    path = settings.outputs_dir / "triggered_presses.csv"
    presses.to_csv(path, index=False)
    logger.info(f"{len(presses)} triggered presses in {len(found)} matches: {path}")
    return presses


def print_report(settings: Settings, match_id: int, team_id: int) -> None:
    """Print a team's match report: what it pressed after, and each triggered press.

    Args:
        settings: Application settings.
        match_id: SkillCorner match id.
        team_id: The pressing team.

    Raises:
        UnknownTeamError: If the team did not play in the match.
    """
    match = load_match(settings, match_id)
    teams = {t.id: t.short_name for t in (match.home_team, match.away_team)}
    if team_id not in teams:
        listed = ", ".join(f"{tid} {name}" for tid, name in teams.items())
        raise UnknownTeamError(team_id, match_id, listed)
    report = match_report(settings, match_id, team_id)
    opponent = next(name for tid, name in teams.items() if tid != team_id)
    click.echo(f"\n{teams[team_id]}: triggered presses on {opponent}'s build-up\n")
    click.echo(report.presses.drop(columns="start_frame").to_string(index=False))
    click.echo("\nPasses pressed after, by situation\n")
    click.echo(report.situations.to_string(index=False))
    click.echo("\nPasses pressed after, by receiver\n")
    click.echo(report.receivers.to_string(index=False))


@click.group(invoke_without_command=True)
@click.pass_context
def cli(context: click.Context) -> None:
    """Detect the triggered presses in every match and save them as a CSV.

    Or, with the `report` command, print one team's match report.
    """
    settings = get_settings()
    configure_logging(settings)
    if context.invoked_subcommand is None:
        detect_all(settings)


@cli.command()
@click.option("--match", "match_id", type=int, required=True, help="Match id.")
@click.option("--team", "team_id", type=int, required=True, help="Pressing team id.")
def report(match_id: int, team_id: int) -> None:
    """Print one team's match report.

    The team's triggered presses on its opponent's build-up, and the passes it
    pressed after, by situation and by receiver.
    """
    try:
        print_report(get_settings(), match_id, team_id)
    except UnknownTeamError as error:
        raise click.BadParameter(str(error), param_hint="--team") from error


if __name__ == "__main__":
    cli(prog_name="uv run -m src.main")  # Click would say "python -m src.main"
