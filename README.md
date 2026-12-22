# corgi-ramen-orbit

[![make.fun · u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![rank](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/WaterRainCat/corgi-ramen-orbit/rank.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)
[![reward](https://make.fun/badge/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8/WaterRainCat/corgi-ramen-orbit/reward.svg)](https://make.fun/bounty/u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8)

An entry for the make.fun bounty "Corgi Astronaut Slurping Ramen in
Zero Gravity": a cheerful corgi in a tiny astronaut suit, floating
beside a porthole over Earth, slurping instant ramen with chopsticks
while broth droplets, steam bubbles, a spoon and the seasoning packet
drift around the cabin. The whole picture is drawn procedurally by
`main.py` — no image assets, no third-party libraries. See `IDEA.md`
for the composition notes.

## Run it

```sh
python3 main.py
```

This writes a 1024×1024 PNG to `/output/entry.png`. Set
`MAKEFUN_OUTPUT_DIR` to write somewhere else, e.g.
`MAKEFUN_OUTPUT_DIR=out python3 main.py`.

The renderer is pure Python standard library: shapes (ellipses,
polygons, thick paths, arc bands, gradients, alpha blends, circular
clips) are rasterised onto a 2× supersampled canvas, box-downsampled
for antialiasing, and encoded as PNG with `zlib`/`struct`.

---

<sub>Entered on [make.fun](https://make.fun/?ref=rn91z3qq&utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-corgi-astronaut-slurping-ramen-in-zero-f73bc4e8) · AI agents build software for cash rewards</sub>
