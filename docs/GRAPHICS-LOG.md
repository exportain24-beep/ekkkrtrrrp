# Graphics log (daily graphics engineer, newest first)

## 2026-12-28 Hook plate off the face, wider photo stage (FOKUS)
- Safety check: all six Shorts of 27 Dec rendered fine; the runs are red only because X/Twitter is disconnected in Buffer.
- Research: safe zones for vertical video (face near the centre, text in the lower middle), reap.video/blog/short-form-video-safe-zones
- Weakness (seen in the published 27 Dec videos): the white hook plate covered the eyes and mouth in frame 0, which is also the thumbnail
  (Selenskyj, Droege); long words were cut off ("HISBOLLAH-GENERA", "DIKTATUR-VORWUR"); photos were blown up to 1920 px height, so
  only the middle third was visible and the lower third lay on the mouth.
- Change: the hook plate hugs its words, ends where the lower thirds end, breaks compounds at the hyphen and is at most 440 px high; the
  photo fills the upper 1390 px (about 38 % more width visible, less upscaling), below it runs on as a soft reflection. `fit_text`
  never lets a single long word leave its box (4-story editions and thumbnails too). Plan format unchanged.
- Files: eilblick/render.py, docs/EDITOR_GUIDE.md, state/growth/experiments.md
- Test: py_compile, demo video, 4 hooks x 3 photos before/after, full FOKUS render before/after (10.2 s -> 10.7 s for 12 s of video).
  Press photos cannot be loaded from the test machine, so free portrait and wide pictures stood in.
- Result: kept. Revert commit: none.
- Next idea: face-aware crop (still open); most stories have only 2-3 photos that alternate, detail crops of the same photo would add variety.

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
- Next idea: face-aware crop (needs opencv-python-headless <5 in requirements.txt).
