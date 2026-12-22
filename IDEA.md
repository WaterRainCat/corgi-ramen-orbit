# Idea — corgi-ramen-orbit

The joke has to read in one glance: a corgi, in a spacesuit, eating
ramen where ramen does not cooperate. So the composition is built
around one big diagonal of cause and effect — bowl at the bottom,
chopsticks lifting a noodle bundle, strands stretching up into an
open, delighted mouth — with the corgi's face as the largest, warmest
shape in the frame.

## Composition

- **Hero corgi, centre-right, oversized.** Big head inside a glass
  bubble helmet (wide, round-tipped ears just fitting inside is part
  of the charm), narrow cream blaze, cheek fluff, pale brow spots,
  blush, shiny eyes glancing down at the noodles, tongue out
  mid-slurp, a broth splat on one cheek — the noodle strands run
  unbroken from the chopstick bundle (gripped by finger wraps over
  both shafts), through a little "noodle port" hatch in the helmet
  neck ring, into the mouth. The bowl carries egg, chashu,
  narutomaki and seaweed. The round white
  suit, chest control unit, mission patch, life-support backpack
  with hose, and both boot soles turned to the viewer (paw pads
  showing, one peeking out from behind the bowl) sell
  "tiny astronaut" without clutter.
- **Porthole over Earth, left.** A bolted metal window frames stars,
  a small moon, and a big blue Earth — continents, cloud streaks,
  polar cap, atmosphere glow, city lights on the night side — so the
  setting reads instantly and balances the corgi's warm orange with
  cool blue.
- **Zero-gravity gags everywhere the eye lands.** Broth droplets
  escaping as spheres, steam balling into bubbles, a loose noodle
  curl drifting away, a floating spoon, a tumbling seasoning packet,
  spring-onion rings, sticky notes with paw doodles, and hazard
  stripes on the cabin floor.
- **Warm cabin light** from the upper right against the deep teal
  wall keeps the mood cosy rather than sci-fi cold; sparkles around
  the corgi underline pure joy.

## Technique

Pure standard library. A small rasteriser (scanline ellipses and
polygons, stamped thick paths for noodles/hoses, flat arc bands for
helmet glass and atmosphere, vertical gradients, alpha blending,
circular clip regions for the porthole and Earth) draws at 2× and
box-downsamples to 1024×1024 for clean antialiased edges, then writes
PNG via `zlib`/`struct`. Deterministic (seeded starfield), no assets,
no embedded image data.
