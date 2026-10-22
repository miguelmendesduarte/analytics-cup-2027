# Red Light, Green Light: Detecting Triggered Presses in the Opponent's Build-Up

Every coach drills **pressing triggers**: the backward pass, the pass to a full-back, a centre-back turning back towards his goalkeeper. The defence waits in shape, then jumps together on the cue. Analysts find these moments by scrolling through video.

This project finds them in tracking data. A triggered press is the moment a **defence holding its shape in the opponent's build-up suddenly jumps forward together**: red light, then green. It is defensive positioning turning into pressure. For each one it reports who pressed, how fast, and the pass before it: what makes a team press.

![Western United's triggered press at 87:16](docs/figures/triggered_press.gif)

*87:16, Melbourne Victory 3-2 Western United, who were chasing the game and won 4-3. As the ball goes back to goalkeeper Duncan, two holding players join the three already pressing: five at once. Each presser is ringed as he joins.*

**In short:** 53 triggered presses in 20 matches; SkillCorner's events confirm them but log 1 of 5 pressers, 1.1 s late.

## How it works

In each build-up (SkillCorner's phase label), from tracking at 10 frames per second:

1. **Red light, the hold:** for 1 s, at most 3 defending players move faster than 7 km/h, in any direction. 7 km/h rounds the walking/jogging boundary of Bradley et al. (2009), who start jogging at 7.2 km/h.
2. **Green light, the jump:** within 3 s of the hold breaking, at least 2 players who were holding position are jogging forward at the same moment: 7 km/h or more towards goal, kept up for 1 s.

The triggered press starts when the hold breaks, at least 3 s after a restart and 10 s after the team's previous one. Its **pressers** are every defender jogging forward for 1 s within those 3 s, holding or already moving. All values are settings in [`src/core/config.py`](src/core/config.py).

![Forward speed of each Western United player at 87:16](docs/figures/triggered_press_chart.png)

*The same play, each player's forward speed. Blue: holding position, joins when the hold breaks. Orange: already moving, in any direction, so it can start low. Dashed: off camera, estimated position.*

Across all 53, a median of 5 players press (2 to 7), the fastest at a median 19 km/h. The 104 already moving are mostly forwards and wingers (58) or midfielders (34). Of the 44 that followed a pass, 21 followed a sideways pass to a centre-back, 10 a backward pass to a centre-back, 10 a pass to the goalkeeper and 3 another pass; the other 9 came while a defender or goalkeeper carried the ball.

## Is it real, and is it new?

**SkillCorner's own events agree.** A defender engages the ball carrier within 3 s after 43 of 53 triggered presses (81%), against 55% of the 541 holds that break without one (Fisher p < 0.001). In 42, the engager is one of the pressers: 51 engagements, 45 of which SkillCorner labels `pressing`, its collective kind, not individual `pressure`. A blind check of 30 unlabelled clips (15 triggered presses, 15 not) agreed with the detector on 26 (Cohen's kappa 0.73).

**It shows what events cannot.** SkillCorner logs the players who engage the ball carrier: a median of **1 of the 5** pressers. The other four close passing lanes and mark receivers, pressing by positioning, away from the ball. And the triggered press starts a median of **1.1 s before** SkillCorner's first engagement: we see the jump, events see its arrival. 33 of SkillCorner's 510 build-up pressing chains belong to a triggered press; most of the rest (263 of the 377 inside our build-ups) start with the defence already moving, not holding its shape.

## What an analyst gets

A match report per team: each pass the opponent played while the defence was holding, by receiver and direction, and how many a triggered press followed. In Western Sydney 4-1 Wellington, Wellington made 6 triggered presses: after 4 of 13 sideways passes to a centre-back and the one backward pass to the goalkeeper. They never pressed the 6 backward passes to a centre-back, the trigger of 10 triggered presses by other teams: triggers differ by team. So few passes describe one match; notebook 04 shows the full report.

## Limits and next steps

- **Matches, not teams.** 20 matches, 1 to 7 per team, cannot profile a team; over a season, the same report adds up to each team's trigger profile.
- **Forward jumps only.** A press made by moving across, such as a touchline trap, is missed.
- **Off-camera players** are detected from SkillCorner's estimated positions.
- **The cue itself**, a body turning back, needs body orientation, published for two other matches only.
- **The blind check's judge** designed the detector.

On another SkillCorner match, call `match_triggered_presses(settings, match_id)` in `src/processing/report.py`; the CSV has one row per triggered press, with its team, clock, score, trigger, receiver and pressers. MIT licence.

## Run it

On macOS or Linux (Windows: WSL), with [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python itself, and [Git LFS](https://git-lfs.com).

**1. Get the code and its dependencies:**

```bash
git clone https://github.com/miguelmendesduarte/analytics-cup-2027.git
cd analytics-cup-2027
uv sync --extra notebooks
```

**2. Download SkillCorner's open data** (about 2 GB) into `data/`:

```bash
git lfs install
git clone --depth 1 https://github.com/SkillCorner/opendata.git
cp -r opendata/data/. data/ && rm -rf opendata
```

**3. Find every triggered press** (about 2 minutes), saved to `data/outputs/triggered_presses.csv`:

```bash
uv run -m src.main
```

**4. Print a team's match report:**

```bash
uv run -m src.main report --match 1927964 --team 867
```

**5. Open the notebooks** in VS Code (`.venv` kernel) or with `uv run --with jupyter jupyter lab`: `01` tracking on a pitch, `02` detection, `03` checks against SkillCorner, `04` the Wellington case study.

**6. Reproduce the blind check and the figures:**

```bash
uv run python scripts/blind_check.py score
uv run python scripts/readme_figures.py
```

## Reference

Bradley, P. S., Sheldon, W., Wooster, B., Olsen, P., Boanas, P., & Krustrup, P. (2009). High-intensity running in English FA Premier League soccer matches. *Journal of Sports Sciences*, 27(2), 159–168.
