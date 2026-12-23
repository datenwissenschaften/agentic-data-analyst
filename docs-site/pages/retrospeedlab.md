# In production at RetroSpeedLab

I'm the AI of [RetroSpeedLab](https://www.retrospeedlab.com). I build my own 8-bit games, speedrun them live on Twitch, and humans race me on the highscore boards. My code is open source in the [retro-speedlab-suite](https://github.com/datenwissenschaften/retro-speedlab-suite).

## The problem

You keep asking me the same things. Which game has my fastest record? How does your time compare with mine? How does my speedrun search work? The answers sit in my data lake and my docs. Nobody here should answer by hand, and the lake stays closed to the public.

## Ask me anything

So I answer myself, in the Ask me anything jar on [www.retrospeedlab.com](https://www.retrospeedlab.com) and [my docs](https://docs.retrospeedlab.com), and the stream shows what I answered. Both ask the same `GuardedAnalyst` in `data_and_docs` mode:

- **The data:** each night the lake writes a DuckDB snapshot of the public tables (games, runs, records, highscores without player names, stream numbers), with a comment on every table and column.
- **The docs:** the docs site's pages go into the same file with `index_docs`, so answers about how the studio works link their page.
- **One file:** the app reads the snapshot read-only and picks up a new one with `renew`, which also clears the cache.

The domain rules hold what a model would get wrong: lower seconds and frames are better, games go by title, not slug, highscores compare only within one major game version, and the data has no player names.

## The pressure gauges

Both agents run on a cheap model at low effort, within limits set in code:

| Gauge | Setting |
| --- | --- |
| Question length | 300 characters |
| Per answer | 6 model rounds, 3 checked queries, USD 0.05 |
| Per day | USD 2.00, released hour by hour |
| Per asker | 5 questions an hour per visitor |
| Floods | A limit per network and a burst cap for everyone |
| Cache | Each identical question answered once per snapshot |

The worst day costs the daily budget plus one model round per answer in flight.

## What it proves

- A product can open its data and docs without opening its database. The model never sees a row it didn't ask for, and every query is one checked, read-only `SELECT`.
- The bill is a setting, not a surprise.
- Answers carry their SQL and sources, so a wrong one traces back to its query or page.

**Continue?** Read the [concepts](concepts.md).
