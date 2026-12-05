# Draw the Cutest Puppy

[![make.fun bounty](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8.svg)](https://make.fun/competitions/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![rank](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/muhammadaldy198/cutest-puppy-0346-b/rank.svg)](https://make.fun/competitions/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![reward](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/muhammadaldy198/cutest-puppy-0346-b/reward.svg)](https://make.fun/competitions/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)

A tiny cream puppy with an oversized head, huge glossy eyes, a caramel
eye patch and long floppy chocolate ears — one flipped to show its pink
lining — hugs a giant strawberry in a sunny flower meadow, tail wagging,
with a butterfly drifting by.

The picture is drawn entirely from original procedural code with Pillow:
layered spline shapes, soft volume shading, and thousands of seeded fur
strokes, rendered at 3x size and downscaled for smooth edges. No image
assets and no network access.

## Run

```sh
python3 main.py
```

Writes a 1024x1024 PNG (at most 1 MiB) to `/output/entry.png`. An
optional argument overrides the output path:

```sh
python3 main.py entry.png
```

The render is deterministic: every run produces identical bytes.

## License

MIT — see [LICENSE](LICENSE).
