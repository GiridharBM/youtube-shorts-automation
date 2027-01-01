# Painted Story: a small original film in painted pictures, 9:16

Quiet, warm, a little eerie. Anime-film paintings, one slow camera move each, weather drifting in front, a calm voice.
Example: `example/` = **THE LIGHTHOUSE ANSWERED BACK** (10 lines, 8 pictures). Sheet: `style-sheet.png`.

You write `script.json`. The code does the rest: **do not edit `src/`**.

## 1. script.json
Top level: `voice` "af_heart", `speed` 0.98, `outro` 1.4, `gap` 0.34, `music` "tension" (or "bed" for a light story),
`sources` [] for pure fiction, and `hero`: the main character in one sentence, starting with a first name, then age,
hair, face and clothes, with ONE bold bright garment (red parka, yellow raincoat) so they stand out in every picture.
`look` is optional and usually set by the workflow; the choices are in `example/tools/looks.json`.

Each line has `text` and `caps` as in every style, plus:

| field | what it does |
|---|---|
| `art` | what the picture shows, 15-30 words. **Max 8 lines have it**; line 0 must. Leave it out to stay on the last picture |
| `move` | camera: `in` `out` `left` `right` `up` `down` |
| `fx` | in front of the picture: `dust` `rain` `snow` `embers` `none`. Match the weather in the picture |
| `sound` | optional, on the cut: `whoosh` `slide` `thud` `tock` `sparkle` `heartbeat` `inhale` |

## 2. Writing `art`
- The painter sees only this sentence. Name the subject, the action, the place and the light every time.
- Write the hero's first name when they appear; their full description and portrait are added for you. Describe every
  other person in full, the same way each time.
- One frozen moment, 20-35 words, written the way a novelist would. The hero or the danger must be in every picture,
  large and doing something. Show the hero's face in at least half of them, with the feeling
  written in (wide-eyed, jaw clenched). Nobody smiles until they are safe.
- At least three pictures show the danger at full size with the hero small inside it.
- Never an empty room, hallway or door, a close-up of hands, or an object alone. Nothing may hide a face or head.
- Name the place in full every time ("inside a steel elevator", never just "the car").
- Mix wide views, low angles, faces and views from above. At most two people in a picture.
- One person per picture paints best. For two, leave the hero's name out, describe both by position ("on the left ... on
  the right ...") and show them from behind.
- Only name what should be there. "No light" paints a light; write "a pitch-black sea" instead.
- Avoid what paints badly: hands doing fiddly work, crowds, mirrors, writing, screens, maps.
- No scars, cuts, bruises, blood, tattoos or jewellery on anyone: they are painted as fresh wounds that change every time.
- Never ask for text, a real person, a brand, or a known character.

## 2b. What the words switch on
The camera moves through every picture in 3D. Words in `art` add life: sea, river, lake, waves or flood move; a boat, ship or
raft rocks; fire, candle, lantern or lamp flickers. Name them only when they are really in the picture.

## 3. Writing the story
- 75-90 words. Line 1 names the danger in plain words, in the first two seconds. One hero, one want, one complication, one choice.
- The last line changes what the first line meant.
- Short sentences, plain words. Leave a pause before the turn.
- Change picture every 3-5 seconds, on the line where something new is seen.

## 4. Build
voice.py → words.py → `node tools/art.mjs` (must print ART OK) → `capture.mjs check` → `cues` → `mix.py` → sheet → video.

## 5. QA pitfalls
- Look at every picture full size: extra fingers or limbs, a hero whose clothes changed, stray lettering.
- Captions sit at y 1400. If a face is there, reword the picture: "head and shoulders in the upper half".
- Pictures are limited each day, so repaint at most 2.
