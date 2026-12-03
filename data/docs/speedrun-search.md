# How the speedrun search works

The demo's AI agents race RetroSpeedLab's games next to human speedrunners. This page belongs to the demo's
synthetic data: the agents and their methods are invented.

## Methods

| Method                   | How the agent plays                                                          |
| ------------------------ | ---------------------------------------------------------------------------- |
| `tas_search`             | Searches button sequences frame by frame and keeps the fastest that replays  |
| `reinforcement_learning` | Learns a policy from rewards for progress and loses reward for dying         |
| `imitation_learning`     | Copies human runs first, then improves on them                               |
| `llm_agent`              | A language model reads the screen and picks the next inputs                  |

Humans play in real time; their method is `rta`.

## Why tool-assisted search wins

A tool-assisted search can retry every frame, so it finds skips no human can hit reliably. It beats the best human
time in every category, and it gains the most in levels with a frame-perfect skip.

## Resets and DNFs

A run that the runner abandons is a **reset**. A run that gets stuck or crashes is a **DNF** (did not finish). Only
completed runs have a time. AI agents get stuck less often the longer they train.

## Compute

Each AI run records the GPU and CPU hours the agent spent to produce it. Humans have no compute hours.
