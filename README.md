# Tapas: opening titles, branded

Remotion project that layers minimal brand graphics (no text) over the "Tapas" opening titles,
using the language of the logo card (yellow `#FED100`, red `#ED2727`, white, ~15° leaning bands,
dashed stripe bars, stars, chili).

## Run
```bash
npm install
npx remotion studio            # preview
npx remotion render TapasBranded out/tapas-branded-50p.mp4
```

## Source and field order
`public/tapas.mp4` is flagged as 25p but is really interlaced, upper field first (combing on motion).
It was deinterlaced to 50p, and the composition renders from that file:
```bash
ffmpeg -i public/tapas.mp4 -vf "bwdif=mode=send_field:parity=tff:deint=all" -r 50 \
  -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p -c:a copy public/tapas-50p.mp4
```
Broadcast version (1080i50, upper field first) from the 50p render:
```bash
ffmpeg -i out/tapas-branded-50p.mp4 -vf "tinterlace=mode=interleave_top,setfield=tff" \
  -c:v libx264 -flags +ilme+ildct -x264opts tff=1 -crf 14 -pix_fmt yuv420p -c:a copy \
  out/tapas-branded-1080i50-TFF.mp4
```

## Code
- `src/brand.ts`: colours, lean angle, shot timings. Animation timing is written in a 25-unit
  timebase (`s()`, `useF()`), the composition runs at 50 fps.
- `src/elements.tsx`: reusable graphics (StripeDash, BandWipe, Star, Chili, CornerBrackets, Ring, Burst).
- `src/TapasBranded.tsx`: one layer per shot over the video.

## ZUK shot: one-shot transition instead of the dissolve
`ZukOneShot` (50 fps, 6.44 s) replaces the 2.8–3.44 s dissolve in `public/zuk.mp4` with one camera pull-back:
scene A (plate on the counter) is slowed ~1.9x with motion interpolation to keep the length, then cuts on the
plate to scene B, which starts scaled ~1.55x so its plate matches A's and keeps pulling back to full frame.
```bash
ffmpeg -i public/zuk.mp4 -vf "bwdif=mode=send_field:parity=tff:deint=all" -r 50 \
  -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p -c:a copy public/zuk-50p.mp4
ffmpeg -ss 2.0 -t 0.76 -i public/zuk-50p.mp4 -an \
  -vf "setpts=(1.44/0.76)*PTS,minterpolate=fps=50:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1" \
  -c:v libx264 -crf 12 -pix_fmt yuv420p public/zuk-a-slow.mp4
npx remotion render ZukOneShot out/zuk-oneshot-50p.mp4
```

## Vid edit: branded
`VidBranded` (50 fps, 7.8 s) adds the opening's graphics to `public/vid.mp4` (deinterlaced to `public/vid-50p.mp4`,
same bwdif command as above): rings on the croquetas (1.0–2.2 s), speed lines left of the plate from just before the push
(2.0–2.7 s), and a burst at the bell (5.24 s).
`public/graphics-ref.mp4` is the reference the owner supplied.
```bash
npx remotion render VidBranded out/vid-branded-50p.mp4
```

## JUDE shot: Estrella Damm product placement
Six-pack and bottle planted on the counter between the bell and the plant (right). The pack keeps the photo's own angle
(no warp): far corner at the back of the counter, front corner just behind the front edge; the bottle is moved back so
it stands on the counter. The logo card is untouched.

Tracking (`build_track.py`): the crane move has strong parallax, so the products follow their own spot on the counter:
horizontal from the bell (front) and back-counter tracks weighted to the pack's depth, height from the bell carried
over with a parallax term fitted on the counter's front edge (K = 62.3), scale/roll from the back track.
The source repeats each picture twice during the move; the track only steps on new pictures, like the background.

Cover (`comp.py`, from 4.68 s): the cloche's white plus its rim hide the products; the rim's thickness is measured
where it crosses bright background, so it also covers over the dark counter. Small changes (compression noise) are
ignored, so the products do not flicker as the cloche flies in. The comp is an RGBA layer overlaid by ffmpeg (BT.709);
outputs are tagged bt709/tv.
```bash
ffmpeg -i public/jude.mp4 -vf "bwdif=mode=send_field:parity=tff:deint=all" -r 50 \
  -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p -c:a copy public/jude-50p.mp4
python3 compositing/cutout.py public/estrella-source.webp /tmp/estrella.png
python3 compositing/arrange.py /tmp/estrella.png public/estrella-cutout.png 62
python3 compositing/track.py public/jude-50p.mp4 /tmp/track-wide.json
python3 compositing/track2.py public/jude-50p.mp4 /tmp/track2.json
python3 compositing/build_track.py public/jude-50p.mp4 /tmp/track2.json /tmp/track-wide.json compositing/jude-track.json 62.3
python3 compositing/comp.py public/jude-50p.mp4 public/estrella-cutout.png compositing/jude-track.json out/jude-estrella-50p.mp4
```
