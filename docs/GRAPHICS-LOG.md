# Graphics log (daily graphics engineer, newest first)

## 2026-12-27 Broadcast lower third + trimmed photo bars (FOKUS)
- Safety check: the 26 Dec fokus-prime run is red only because X/Twitter is disconnected in Buffer; the render itself was fine.
- Research: Google AutoFlip (subject must stay visible in a vertical reframe), research.google/blog/autoflip-an-open-source-framework-for-intelligent-video-reframing/
- Weakness (seen in the published 26 Dec video): big red words lay across the middle of the photo - hard to read on brick, and they covered
  the subject; the ORF share picture brought its own flat blue bar, visible as an empty band at the bottom.
- Change: `big` + `label` are now a two-part lower third (white on red, white on dark) that opens from the left and ends above the captions,
  the photo stays free; `trim_bars` cuts flat bars built into a picture. Plan format unchanged.
- Files: eilblick/render.py, docs/EDITOR_GUIDE.md (big must be a spoken word), state/growth/experiments.md
- Test: py_compile, demo video, a full FOKUS render of the 26 Dec plan before/after (31 s -> 29 s), long words, umlauts, 8 normal photos untouched.
- Result: kept. Revert commit: none.
- Next idea: face-aware crop (faces far left/right are cut in the 9:16 crop; needs opencv-python-headless <5 in requirements.txt).
