# Red Light, Green Light: Detecting Triggered Presses in the Opponent's Build-Up

Every coach drills **pressing triggers**: a backward pass, a pass to the full-back, a centre-back turning towards his goalkeeper. The defence waits in shape, then jumps together on the cue. Analysts find these moments by scrolling through video.

This project finds them in tracking data. A triggered press is a defence holding its shape (**red light**) that suddenly jumps forward together (**green light**). For each one, it reports who pressed, how fast, and which pass set it off.

![Western United's triggered press at 87:16](docs/figures/triggered_press.gif)

*87:16, Melbourne Victory 3-2 Western United, who were chasing the game and won 4-3. As the ball goes back to goalkeeper Duncan, two holding players join the three already pressing: five at once. Each presser is ringed as he joins.*

**53 triggered presses in 20 matches.** SkillCorner's events confirm them, but log only 1 of the 5 pressers, 1.1 s late.

## How it works

During the opponent's build-up (SkillCorner's phase label), with tracking at 10 frames per second:

1. **Red light, the hold:** for 1 s, no more than 3 defenders move faster than 7 km/h, just under the 7.2 km/h at which Bradley et al. (2009) start jogging.
2. **Green light, the jump:** within 3 s of the hold breaking, at least 2 of the holding players jog forward together, at 7 km/h or more for 1 s.

The **pressers** are every defender who jogs forward in those 3 s. Every threshold is a setting in [`src/core/config.py`](src/core/config.py).

![Forward speed of each Western United player at 87:16](docs/figures/triggered_press_chart.png)

*The same play, each player's forward speed. Blue: holding position, joins when the hold breaks. Orange: already moving, in any direction, so it can start low. Dashed: off camera, estimated position.*

## What it finds

A median of 5 players press, and the fastest reaches 19 km/h. Most presses follow a pass to a centre-back (21 sideways, 10 backward) or to the goalkeeper (10).

## Is it real?

- **SkillCorner's events agree.** A defender engages the ball carrier within 3 s of 81% of triggered presses, against 55% of holds that break without one (Fisher p < 0.001).
- **A blind check agrees.** On 30 unlabelled clips, half of them triggered presses, a judge matched the detector on 26 (Cohen's kappa 0.73).
- **It sees what events miss.** Events log the players who engage the ball carrier: a median of 1 of the 5 pressers. The other four close passing lanes and mark receivers. And the press starts a median 1.1 s before SkillCorner's first engagement: we see the jump, events see its arrival.

## What an analyst gets

A match report per team: every pass the opponent played while the defence was holding, and which ones it pressed. In Western Sydney 4-1 Wellington, Wellington pressed after 4 of 13 sideways passes to a centre-back, but after none of the 6 backward ones, a trigger other teams pressed 10 times. Triggers differ by team. Notebook 04 has the full report.

## Limits

- **20 matches, 1 to 7 per team:** enough to find triggers, not to profile a team. A season would.
- **Forward jumps only:** a press made by moving across, such as a touchline trap, is missed.
- **No body orientation:** the cue itself, a player turning back, needs it, and SkillCorner publishes it for two other matches only.
- **Off-camera players** come from SkillCorner's estimated positions.
- **The blind check's judge** designed the detector.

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

**3. Find every triggered press** (about 2 minutes), saved to `data/outputs/triggered_presses.csv`, one row per press with its team, clock, score, trigger, receiver and pressers:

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

MIT licence.

## Reference

Bradley, P. S., Sheldon, W., Wooster, B., Olsen, P., Boanas, P., & Krustrup, P. (2009). High-intensity running in English FA Premier League soccer matches. *Journal of Sports Sciences*, 27(2), 159–168.
