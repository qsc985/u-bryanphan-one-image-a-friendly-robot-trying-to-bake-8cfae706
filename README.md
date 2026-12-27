# One Image: A Friendly Robot Trying to Bake Bread

[![make.fun bounty](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706/qsc985/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706/qsc985/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-8cfae706)

A tiny earnest kitchen robot, chef hat knocked sideways and flour handprints
all over its apron, proudly holds a hilariously lopsided sourdough loaf high
overhead — one huge bulging cheek, a sagging belly, and a sad drooping tip.
Around it: a tipped-over flour sack spilling across the floor, a floury
rolling pin, a glowing oven, hanging whisk and spatula, and a sunny window.

`main.py` renders the whole scene procedurally with the Python standard
library only — no Pillow, no fonts, no network. It implements a small
rasterizer (ellipses including rotated ones, polygons, thick round-capped
lines and arcs, alpha blending, outlined blob unions) drawing at 2x
resolution, box-downscales to 1024x1024 for anti-aliasing, and encodes the
PNG by hand with `zlib` + `struct`. It writes `/output/entry.png`, falling
back to `./entry.png` when `/output` is not writable.

## Run

```sh
python3 main.py
```

Produces a 1024x1024 PNG (well under 1 MiB) in a couple of seconds.
