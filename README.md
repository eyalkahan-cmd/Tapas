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
Six-pack and bottle planted on the counter between the bell and the plant (right), tracked through the pull-back
(~1.4–5.1 s), hidden behind the cloche rim and logo by a soft difference matte from 4.68 s; the logo card is untouched.
The pack keeps the photo's own angle (no warp): its far corner sits at the back of the counter, its front corner just
behind the front edge; the bottle is moved back so it stands on the counter, not on its edge.
The product track is fitted to points on the counter itself (bell base + front edge from a front track, the back edge
from a back track), so the products follow their spot through the parallax of the crane move. The comp writes only an
RGBA layer that ffmpeg overlays (BT.709), so the rest of the frame is not re-graded; outputs are tagged bt709/tv —
an untagged file was shown with a brightness jump ("flash") by players. Scripts in `compositing/` (Python, opencv):
```bash
ffmpeg -i public/jude.mp4 -vf "bwdif=mode=send_field:parity=tff:deint=all" -r 50 \
  -c:v libx264 -crf 12 -preset slow -pix_fmt yuv420p -c:a copy public/jude-50p.mp4
python3 compositing/cutout.py public/estrella-source.webp /tmp/estrella.png        # white background out
python3 compositing/arrange.py /tmp/estrella.png public/estrella-cutout.png 62      # bottle 62 px back
python3 compositing/track2.py public/jude-50p.mp4 /tmp/track2.json                 # front + back tracks, ref frame 150
python3 compositing/track.py public/jude-50p.mp4 /tmp/track-wide.json            # wide first pass, for the entry
python3 compositing/blend_track.py /tmp/track2.json compositing/jude-track.json /tmp/track-wide.json
python3 compositing/comp.py public/jude-50p.mp4 public/estrella-cutout.png compositing/jude-track.json out/jude-estrella-50p.mp4
```
Placement and grade are constants at the top of `comp.py` (bottle 220 px tall, pack front corner at 1631,955).
