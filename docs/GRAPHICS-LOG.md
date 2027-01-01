# Graphics log (daily graphics engineer, newest first)

## 2027-01-02 The camera finds the subject without a face, no photo shown twice (FOKUS)
- Safety check: all six Shorts of 1 Jan rendered and posted; the runs are red only because X/Twitter is disconnected in Buffer. Yesterday's `duo` worked, but in
  fokus-prime it showed two crops of one and the same photo: fixed below.
- Research: automatic cropping by what stands out (rare colour, compact, not at the edge) when there is no face, general saliency knowledge; the
  web search gave papers and patents only, none read in full
- Weakness (seen in the published fokus-prime of 1 Jan): frame 0 = thumbnail showed the gravel beside the ski jumper, he was cut off at the edge in 3 of 11 shots and at the end of 2 more (no
  face under the helmet, so the camera went where the most detail was); travels started on a blurred crowd; `same_photo` missed copies that only share a part.
- Change: 1) `subject()` finds the thing with rare, compact colours; main shot, travel and detail stay on it, a travel has its subject in the picture from its first frame.
  Order: face, tilted head, subject, detail. 2) `overlaps()` recognises two partly overlapping crops of one photo; the copy with the better placed subject stays, in the place
  of the first one. Plan format unchanged.
- Files: eilblick/shots.py, eilblick/render.py, docs/EDITOR_GUIDE.md, state/growth/experiments.md
- Test: py_compile, demo video, 10 photos x 4 shots before/after (rocket, cup, cat, jumper better; faces and unclear photos unchanged), full FOKUS render of the real plan with
  its photos taken from the published video, 82 s -> 82 s. No pair of different photos was called a copy.
- Result: kept. Watch: does the camera ever prefer a colourful advert to the person? Revert commit: none.
- Next idea: photo of the person who is named at that moment (needs captions); a trained detector was not tried (download not allowed in the daily run).

## 2027-01-01 Two pictures for the closing question, no blurred strips beside a photo (FOKUS)
- Safety check: all six Shorts of 31 Dec rendered and posted; the runs are red only because X/Twitter is disconnected in Buffer. `map` was used twice (Belarus, Havanna),
  both at the right word. `chart` is still not used.
- Research: vertical news: fill the frame, show more than one view, cnnnewsource.com vertical video guide 2026
- Weakness (seen in the published 31 Dec videos): the prisoner video opened (frame 0 = thumbnail) on a tagesschau video still with a blurred strip over 20 % of the width;
  every video ended on one picture above a black field, because the closing question has no lower third.
- Change: 1) `trim_blurred_sides()` cuts soft filler beside an upright phone video, only at one straight line over the full height. 2) shot kind `duo`: the last shot of
  the loop line shows two photos of the story, the hook photo on top; both credits. Plan format unchanged; one photo = as before.
- Files: eilblick/render.py, eilblick/shots.py, docs/EDITOR_GUIDE.md, state/growth/experiments.md
- Test: py_compile, demo video, full FOKUS renders before/after with 1, 2 and 3 photos (stand-ins: frames of published videos), 38 s -> 38 s; strips: 17 pictures, only
  the 2 with a strip were cut (a portrait before a soft wall first was too, now not), 3 of 4 built ones found.
- Result: kept. Watch: do the two pictures of a duo fit together? Revert commit: none.
- Next idea: photo of the person who is named at that moment (needs captions); JSON-LD `@graph` images for more than 3 photos per story.

## 2026-12-31 Map shot: the camera flies to the place the voice names (FOKUS)
- Safety check: all six Shorts of 30 Dec rendered and posted, heads are whole now; the runs are red only because X/Twitter is disconnected in Buffer. No plan had a
  comparison number, so `chart` is not used yet.
- Research: newsroom map tools animate a location map with zoom-and-fly moves to the marker, everviz.com/blog/animated-location-maps-now-available/; data: @cublya/world-atlas (Natural Earth 5.1.2, public domain, UN view), GeoNames (CC BY 4.0, credited on the map)
- Weakness (seen in the published 30 Dec videos): 2-3 photos alternated for 35 s; at "Havanna", "Kiew" and "Ramstein" the picture was one more portrait or meeting table.
- Change: optional beat field `map` (1-3 places): dark news map, country in red, flight from the continent to the place in 1.9 s, name plate on the spoken word, German names of
  neighbours and cities, then the photos come back on the next cut. validate-plan checks spelling, country and coordinates. Old plans render as before.
- Files: eilblick/maps.py (new), assets/map/*.json.gz (new, 1.5 MB), tools/build_map_data.py (new, not used by the runs), render.py, main.py, editor.py, docs/EDITOR_GUIDE.md,
  state/growth/experiments.md
- Test: py_compile, demo video, 16 maps on two sheets, three full FOKUS renders with stand-in photos; same plan without `map` = same picture; 38 s of video 42 s -> 44 s with a map.
- Result: kept. Watch: does the desk use `map` once where it helps, and never for a government city? Revert commit: none.
- Next idea: show the photo of the person who is named at that moment (needs photo captions); more than 3 photos per story.

## 2026-12-30 Whole heads under the logo bar, data shot for numbers (FOKUS)
- Safety check: all videos of 29 Dec rendered and posted; the runs are red only because X/Twitter is disconnected in Buffer. The 29 Dec shots.py cut heads
  (Merz at 11 s and 20 s, Kujat, Kretschmer behind the logo): fixed below. Not graphics: fokus-frueh of 29 Dec was built by two overlapping runs
  (52442867819, 52445462917) and uploaded twice to YouTube, Facebook and TikTok - reported to the owner.
- Research: charts in video - few values, one strong colour, rest grey, reveal in step with the voice,
  onlinejournalismblog.com/2026/06/23/showing-charts-on-video-here-are-two-essential-techniques-to-make-them-effective
- Weakness: numbers that only mean something in comparison (186 seats, 176 needed; 310 votes, 316 needed) were a word over one more portrait.
- Change: 1) `framed()` keeps hair and forehead below the logo bar; a photo cut tight above the hair stands lower, its background runs on softly above;
  `head_hint()` also finds tilted heads. 2) optional beat field `chart` (bar, share, seats), checked by validate-plan. Old plans render as before.
- Files: eilblick/shots.py, eilblick/charts.py (new), render.py, main.py, editor.py, docs/EDITOR_GUIDE.md, state/growth/experiments.md
- Test: py_compile, demo video, 8 photos x 4 shots and two full FOKUS renders before/after (stand-ins: frames of published videos); 101 s -> 107 s for 40 s of
  video, with three charts 73 s.
- Result: kept. Watch: does the desk use `chart` only with sourced numbers? Revert commit: none.
- Next idea: map as an own shot for places; the photo of the person who is named at that moment.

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
