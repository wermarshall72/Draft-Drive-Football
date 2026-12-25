# The approved arcade look

Approved 2026-12-25 after five rounds of test pictures. `approved-offense.png` and
`approved-defense.png` show all 20 perk heads on every body on their side. **They are the target:
the game's players should look like these.**

- `look.py` draws them: `.venv/bin/python docs/art-sources/arcade-look/look.py FOLDER` (about 45 seconds).
- `uniforms.py` and `bodies/` are frozen copies of what it reads, so rebuilding the game's art never
  changes the reference. It also reads the heads in `docs/art-sources/perk-heads/`.

Nothing in the game imports this folder. It is a working sketch, so copy its results, not its style.

What was decided:

- Smooth outlines and rounded shading, no visible square pixels on heads or bodies.
- Standing poses: the neck is short, starts between the shoulders, and tucks under the skull in a curve.
- Both line poses: no visible neck. The head sits low between the shoulders, a little forward, long hair
  or short. The back is flat from the hips to the shoulders, with no hump behind the head.
- Brick Wall keeps the flat top, and the back of the head curves into the neck.

Known specks to clean up in the game's version: small dark dots on some jerseys, a dark dot on the
defensive lineman's forearm, a green edge on Iron Man's bun, and a sliver of skin under Last Stand's beard.
