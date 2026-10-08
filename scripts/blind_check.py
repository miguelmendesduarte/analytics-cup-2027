"""Blind check: does a person watching agree with the triggered-press detector?

Writes unlabelled 6 s clips of build-ups: detected triggered presses, near misses
(a hold breaks but only one player joins from holding position) and random
moments. The judge answers, for each clip, whether the defending team presses
together, without knowing which clips the detector flagged; then the answers are
scored.

    uv run python scripts/blind_check.py clips   # write the clips and an answer sheet
    uv run python scripts/blind_check.py score   # score the filled answer sheet
"""

import argparse
import math
import random
from pathlib import Path
from typing import cast

import matplotlib as mpl
import pandas as pd

from src.core.config import Settings, get_settings
from src.loading.events import load_events
from src.loading.match import load_match, match_ids
from src.loading.tracking import FRAMES_PER_SECOND, load_tracking
from src.processing.build_up import build_up_segments
from src.processing.direction import Direction, normalise_direction
from src.processing.press import detect_triggered_presses
from src.viz.animation import animate_play

OUT_DIR = Path(__file__).resolve().parents[1] / "docs" / "blind_check"
SEED = 2027
N_PRESSES, N_NEAR_MISSES, N_RANDOM = 15, 8, 7
HALF_CLIP = 3 * FRAMES_PER_SECOND  # frames either side of the clip's centre
APART = 10 * FRAMES_PER_SECOND  # near misses and random moments stay this far away

# Triggered presses the judge already watched while the detector was built:
# (match, start frame).
SEEN = {
    (1899585, 28578), (1899585, 40699), (1925299, 7475), (1925299, 25233),
    (1927964, 1448), (1927964, 23139), (1927964, 36346), (1953632, 3605),
    (1953632, 9896), (1953632, 13565), (1953632, 26286), (1953632, 51161),
    (1959846, 21434), (1959846, 53335), (1986691, 14525), (1986691, 53782),
    (1996435, 9112), (1996435, 14150), (2006229, 31954), (2006229, 34901),
    (2006363, 722), (2006363, 2726), (2006363, 50677), (2013725, 19903),
    (2013725, 41599), (2015213, 7861), (2016236, 46887),
}  # fmt: skip


class IncompleteAnswersError(ValueError):
    """A clip in the answer sheet has no 'yes' or 'no'."""

    def __init__(self) -> None:
        super().__init__("answers.csv: every clip needs 'yes' or 'no' in `press`")


def write_clips(settings: Settings) -> None:
    """Pick the clips, render them under shuffled numbers, and write the answer key.

    A blank answer sheet is written too, unless one already exists.

    Args:
        settings: Application settings.
    """
    # Picks clips reproducibly; nothing here needs a secure random generator.
    rng = random.Random(SEED)  # noqa: S311  # nosec B311
    presses, near_misses, segments = _candidates(settings)
    unseen = presses[
        [
            (m, f) not in SEEN
            for m, f in zip(presses["match_id"], presses["start_frame"], strict=True)
        ]
    ]
    taken = [
        (int(m), int(f))
        for df in (presses, near_misses)
        for m, f in zip(df["match_id"], df["start_frame"], strict=True)
    ]
    picks = [
        *(("press", row) for row in _sample(rng, unseen, N_PRESSES)),
        *(("near miss", row) for row in _sample(rng, near_misses, N_NEAR_MISSES)),
        *(("random", row) for row in _random_moments(rng, segments, taken)),
    ]
    rng.shuffle(picks)

    mpl.use("Agg")
    (OUT_DIR / "clips").mkdir(parents=True, exist_ok=True)
    key = []
    for number, (kind, row) in enumerate(picks, start=1):
        clip = f"clip_{number:02d}"
        match_id = int(row["match_id"])
        animate_play(
            load_match(settings, match_id),
            _clip_tracking(settings, row),
            load_events(settings, match_id),
        ).save(OUT_DIR / "clips" / f"{clip}.gif", dpi=60)
        key.append({
            "clip": clip,
            "kind": kind,
            "match_id": match_id,
            "phase_index": int(row["phase_index"]),
            "centre_frame": int(row["centre_frame"]),
        })
        print(f"{clip} written")
    pd.DataFrame(key).to_csv(OUT_DIR / "key.csv", index=False)
    # The judge's answers can't be rebuilt, so a rerun never overwrites them.
    answers = OUT_DIR / "answers.csv"
    if not answers.exists():
        pd.DataFrame({"clip": [k["clip"] for k in key], "press": ""}).to_csv(
            answers, index=False
        )


def score() -> None:
    """Compare the judge's answers with the detector, and print the agreement.

    Raises:
        IncompleteAnswersError: If a clip has no 'yes' or 'no' answer.
    """
    answers = pd.read_csv(OUT_DIR / "answers.csv")
    if not answers["press"].isin(["yes", "no"]).all():
        raise IncompleteAnswersError
    clips = answers.merge(pd.read_csv(OUT_DIR / "key.csv"), on="clip")
    judge = clips["press"] == "yes"
    detector = clips["kind"] == "press"
    agree = judge == detector
    low, high = _wilson(int(agree.sum()), len(clips))
    print(
        f"Agreement: {agree.sum()} of {len(clips)} ({agree.mean():.0%},"
        f" 95% interval {low:.0%} to {high:.0%})"
    )
    print(f"Cohen's kappa: {_kappa(judge, detector):.2f}")
    for kind, group in clips.groupby("kind"):
        yes = (group["press"] == "yes").sum()
        print(f"{kind}: judged a triggered press in {yes} of {len(group)}")


def _candidates(settings: Settings) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    # Near misses: what the detector would add if one joining player were enough.
    one_joins = settings.model_copy(update={"press_min_new": 1})
    presses, near_misses, segments = [], [], []
    for match_id in match_ids(settings):
        found = detect_triggered_presses(settings, match_id)
        loose = detect_triggered_presses(one_joins, match_id)
        presses.append(found)
        near_misses.append(loose[(loose["n_new"] == 1) & ~_close_to(loose, found)])
        segments.append(build_up_segments(settings, match_id))
    presses_df, near_df = pd.concat(presses), pd.concat(near_misses)
    return (
        presses_df.assign(centre_frame=presses_df["start_frame"]),
        near_df.assign(centre_frame=near_df["start_frame"]),
        pd.concat(segments),
    )


def _random_moments(
    rng: random.Random, segments: pd.DataFrame, taken: list[tuple[int, int]]
) -> list[pd.Series]:
    # Random moments in build-ups long enough for a whole clip, away from any other.
    long_enough = segments[
        segments["frame_end"] - segments["frame_start"] > 2 * HALF_CLIP
    ]
    moments: list[pd.Series] = []
    while len(moments) < N_RANDOM:
        segment = long_enough.iloc[rng.randrange(len(long_enough))]
        match_id = int(segment["match_id"])
        centre = rng.randint(
            int(segment["frame_start"]) + HALF_CLIP,
            int(segment["frame_end"]) - HALF_CLIP,
        )
        if all(m != match_id or abs(f - centre) > APART for m, f in taken):
            moments.append(
                pd.Series({
                    "match_id": match_id,
                    "phase_index": int(segment["phase_index"]),
                    "centre_frame": centre,
                })
            )
            taken.append((match_id, centre))
    return moments


def _clip_tracking(settings: Settings, row: pd.Series) -> pd.DataFrame:
    # Loaded directly, as a clip can start before its build-up does; turned so the
    # team in possession attacks left to right, as in every clip.
    match_id, centre = int(row["match_id"]), int(row["centre_frame"])
    segments = build_up_segments(settings, match_id).set_index("phase_index")
    direction = cast(
        Direction, segments.loc[int(row["phase_index"]), "attacking_direction"]
    )
    tracking = load_tracking(settings, match_id, centre - HALF_CLIP, centre + HALF_CLIP)
    return normalise_direction(tracking, direction)


def _sample(rng: random.Random, rows: pd.DataFrame, n: int) -> list[pd.Series]:
    return [rows.iloc[i] for i in rng.sample(range(len(rows)), n)]


def _close_to(presses: pd.DataFrame, others: pd.DataFrame) -> pd.Series:
    # Whether each press starts within APART of one of the others in the same match.
    return pd.Series(
        [
            (
                (others["match_id"] == m) & ((others["start_frame"] - f).abs() <= APART)
            ).any()
            for m, f in zip(presses["match_id"], presses["start_frame"], strict=True)
        ],
        index=presses.index,
    )


def _wilson(successes: int, n: int) -> tuple[float, float]:
    # 95% Wilson score interval: sound for small samples, unlike the normal one.
    z = 1.96
    centre = (successes + z**2 / 2) / (n + z**2)
    half = z * math.sqrt(successes * (n - successes) / n + z**2 / 4) / (n + z**2)
    return centre - half, centre + half


def _kappa(judge: pd.Series, detector: pd.Series) -> float:
    # Agreement beyond what two raters with these yes-rates would reach by chance.
    observed = (judge == detector).mean()
    chance = judge.mean() * detector.mean() + (1 - judge.mean()) * (1 - detector.mean())
    return float((observed - chance) / (1 - chance))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=["clips", "score"])
    if parser.parse_args().step == "clips":
        write_clips(get_settings())
    else:
        score()
