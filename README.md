# Paddock

**A racing stack built in simulation (car simulator, expert driver, learned driver, safety layer, sandboxed scoring), and a study of how its learned driver fell short.**

![The optimiser's fastest planned lap at Silverstone](docs/figures/silverstone_plan.gif)

*The optimiser's fastest plan at Silverstone, coloured by speed. This is the lap-time benchmark, not the neural network.*

I wanted a neural network that could race on circuits it had never seen. I built everything it needed: a car simulator, an expert that computes near-optimal laps, a network that learns by copying the expert, a safety layer that can take the wheel, and a scoring system designed to be hard to fool.

The network did not reach the goal. On its own it finished none of the four test circuits. That looked like a failure to cope with new tracks, until it was run on the tracks it had trained on. It finished six of the eight circuits that together got half of the training, and fewer than half of the 234 extra tracks that shared the other half. The teacher, the expert it learned from, finished 223 of those 234.

> **Before you say a learned driver does not generalise, make it drive its own training tracks.**

![Share of tracks finished, by group: the network against the teacher](docs/figures/completion.png)

*Each blue dot is one of three training runs; the test group was scored with one run. The lower three groups are circuits the network never trained on. The validation group was also used to choose which saved network to keep, so its score is flattering. The teacher is shown only where it has a plan for every track in the group.*

**[Read the full story (about 8 minutes)](docs/case_study.md)**: what I built, what a failure looks like, which explanations I tested (none was confirmed), and what I would check first next time.

## Find your way around

| Folder | What it holds |
|---|---|
| [`docs/`](docs/case_study.md) | The case study, its figures, and [where each number comes from](docs/evidence.md). |
| [`code/`](code/README.md) | The simulator, the scoring system, the track data, the expert and the training code. |
| [`reports/`](reports/README.md) | The detailed reports behind the case study, by topic. Most are in Traditional Chinese. |

## Run it

One command checks that the simulator, rules and track data are the frozen versions. It needs only Python 3:

    python3 code/scripts/verify_ruler_public.py

The [quick start](code/README.md#quick-start) then does two things, each in about a minute:

- drive two laps of Silverstone with the cautious reference controller and get an official score;
- replay the trained network's two recorded failures and redraw their figures.

## Licence

Code: MIT. Documentation and reports: CC BY 4.0. Track data, and data computed from it: LGPL-3.0, from the TUMFTM racetrack-database. See `LICENSE`, `LICENSE-docs.md` and `THIRD_PARTY.md`.
