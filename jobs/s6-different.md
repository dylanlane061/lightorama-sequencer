# Job: s6-different (it looked different in S6)

The user played the show in Light-O-Rama S6 and something didn't match the preview. Steps:
What you saw → Fix in the next version.

1. **What you saw.** `job.json` "asks" says around when ("when") and what S6 did ("what").
   Inspect that moment: `lor_helper.py inspect show.loredit --summary`, the effects on the props
   involved, and the viewer's side panel for how close the preview is for each effect (exact,
   close or a lookalike: `references/fidelity.md`). Explain in plain words which part of the
   preview is a lookalike and what S6 does.
2. **Fix in the next version.** If something in the sequence is wrong (a direction word, a
   colour, a row), fix it in a copy named as `job.json` "out" says (`references/editing.md`),
   validate, put it in `out/` and `pack`. If it's the preview that's off and S6 is right, say
   so and change nothing. A picture that doesn't show in S6: `references/fidelity.md`
   (learn-template).
