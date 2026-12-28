# Graphics log (daily graphics engineer, newest first)

## 2026-12-29 Picture direction: several shots per press photo, cut on the sentences (FOKUS)
- Safety check: all six Shorts of 28 Dec rendered and posted; the runs are red only because X/Twitter is disconnected in Buffer.
- Research: one still gives many shots - wide to detail, pan to the subject, the move serves the story,
  poynter.org/news/meaning-motion-ken-burns-and-his-effect
- Weakness (seen in the published 28 Dec videos): Kuba and Berlin showed one picture for 30 s, because two outlets used the same agency photo in another
  crop; cuts came every 2.8 s, in the middle of sentences; persons at the side of a photo stood half out of the frame; the night photo crawled with grain.
- Change: new `shots.py`: a cut with every beat (long beats two or three shots); each photo gives main shot on the face, travel, detail and whole scene;
  copies are dropped; grain removed before the grade. No close-up when the person is not alone in the photo. Plan format unchanged.
- Files: eilblick/shots.py (new), eilblick/render.py, requirements.txt (opencv-python-headless <5, optional: without it the video still renders),
  docs/EDITOR_GUIDE.md, state/growth/experiments.md
- Test: py_compile, demo video, FOKUS renders before/after with 1, 2 and 3 photos, faces, a noisy night photo and a double photo (63.5 s -> 65.2 s for 29 s
  of video). Press photos cannot be loaded from the test machine: free pictures and frames of published videos stood in.
- Result: kept. Watch: does the face shot pick the right person in group photos? Revert commit: none.
- Next idea: map or number card as an own shot when a story has only one photo; heads under the logo bar.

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
