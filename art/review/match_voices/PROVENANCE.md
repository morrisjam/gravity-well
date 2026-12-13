# Match voices · Second casting pass

Recorded 13 December 2026. The local game and this review set use the same clips. The [direction brief](../../../production/MATCH_VOICE_DIRECTION.md) covers the performances and placement.

- [Cast](Cast.mp3) runs 25 seconds. It closes with the two alternative outcomes of Vigil versus the Hollow.
- [Openings](Openings.mp3) plays ten distinct pairings, then four voiced mirrors. [Wins](Wins.mp3) plays the two possible outcomes for each pair, then one shared line per voiced mirror. [Reel offsets](reels.json) are in seconds.
- [Take sheet](direction.csv) contains dialogue, acting intent, actual synthesis input and file names. [Lines](lines.json) records the chosen take, history reference, trim or source offset and duration. Durations are measured before MP3 encoding.
- [Pairs](pairs.json) lists speakers in script order. If seats are reversed, keep this order. The first and second win entries correspond to the first and second listed fighters. Mirrors use each voice twice with separate reads. Pair 15 is intentionally silent.

## Session

Vigil and the Abyssal have eleven new lines each. The Hollow has eight new mixes. Carillon and Void Seer retain their 22 original files. No dialogue text changed. The first Vigil and Abyssal voices remain available under their original names and IDs `GpNYrbk2vab0BB4ydUzH` and `VqomVcNN56TQxyKDX3ya`.

This pass used 356 credits for three Voice Design requests, each with three choices, and 629 for 44 timed speech takes. Two new designs were saved privately, bringing the account to nine of ten slots. The Hollow uses the eight phrases in the second Undertow design recording. The final full sentence was left out. Usage rose from 67,890 to 68,875 of 90,000 credits. The first casting pass used 1,487 credits.

The design requests used [Voice Design](https://elevenlabs.io/docs/api-reference/text-to-voice/design) with `eleven_ttv_v3`, guidance 5, loudness 0.5 and prompt enhancement off. Each design used dialogue from the game. The chosen takes used [speech with timing](https://elevenlabs.io/docs/api-reference/text-to-speech/convert-with-timestamps), model `eleven_v4`, language `en`, default voice settings and mono MP3 at 44.1 kHz / 128 kbps. Several best takes use plain dialogue. The acting notes and audition choices are editorial direction. Only the exact speech inputs in the take sheet were sent for synthesis.

## Designs

### Gravity Well – Vigil · Oath

Preview 3 of 3 · Voice ID `8nIC8DC7eeaxCtsc632a`

British English, native northern England, distinct modern Yorkshire accent. Male, around thirty. A young knight with an athlete's lung support and a strong resonant baritone. Full-bodied chest register, bright ringing edge and decisive consonants. A clear commanding voice that carries across the room without shouting. Quick to challenge, earnest, utterly focused. A fighter looking his opponent squarely in the eye. Economical, grounded, naturalistic dramatic acting. Pristine close dry studio microphone.

> Nothing gets past me. I left you an opening. You picked the wrong one. That's my oath you're wearing. Tell me who you were.

### Gravity Well – The Abyssal · Salvage

Preview 2 of 3 · Voice ID `A0PLyn62NQYypl3dXWHN`

A native Glaswegian man, 55, speaking English with a very recognisable working-class west coast Scottish accent. Rhotic Rs, broad Scots vowels and a lilting Glasgow tune. Weather-beaten old salvage skipper with a big dark resonant baritone, attractive tobacco rasp and an irrepressible crooked grin. Relishes a good threat. A storyteller tossing a joke across the bar, a low catch of laughter, then a sudden cool change of pace as he lands the last word. Rich, lived-in, natural acting. Excellent dry studio dialogue.

> I wonder how a bell sounds underwater. Muffled, as it turns out. Whatever the Well drops, I keep. I do hate to share.

### Gravity Well – Carillon

Preview 1 of 3 · Voice ID `G4MpGubQ4kUYXMhmf1XD`

Adult woman in her mid twenties, soft natural Irish English with a light west of Ireland lilt. Bright, clear, lyrical upper middle speaking register. Pure open vowels, a little air at the ends of phrases. A compassionate human bell keeper, talking gently to someone who might be lost. She can make a warning sound like a private kindness. Unhurried but flowing, speech has an easy rising and settling cadence. Sincere, intimate, clearly voiced speech. Pristine natural dry close studio sound.

> I would rather not ring for you. Put your ear a little closer. You were supposed to stay quiet. Sleep now, and be still.

### Gravity Well – Void Seer

Preview 2 of 3 · Voice ID `mw7RsQUniW7eqOxaFsOl`

Adult woman around thirty, native neutral American English, low, cool alto with a fine smoky edge. Close and dry, forward, focused resonance. A disciplined, observant pilot with a razor dry sense of humour. Compact, precise statements, light consonant attacks and decisive downward endings. A quicker pace with a small considered beat before a correction. She speaks with unnerving certainty. Layered human screen acting with subtle shifts of breath, studio quality, isolated clean dialogue.

> I counted three. Your eye is slow to open. Eight arms, and all too slow. I can't see inside you. I only needed one.

### The Hollow · Undertow

Generated preview 2 of 3 · `mGkSCj4PIeBbOAO7Mmhv` · No private slot saved

English, male, mature. Extremely low true bass, a vast hollow chest cavity and a dry broken edge of subharmonic growl. A terrible ancient presence imitating human words for the first time. Almost unnaturally still, slow, pitch sinking at the end of each brief phrase. Each word is very clear, close and controlled, intimate, quietly predatory. An eerie rasp on each release. Separate each fragment with a quiet breath. Natural voice acting in isolation, clean dry studio sound, no background sounds.

> Who you were. Rest now. I keep. And stay. Stay quiet. Be still. Inside you. See you now. Whoever you were, rest now.

## Sound edit

The game and review copies are mono 44.1 kHz MP3 at 160 kbps. Durations in the take sheet are measured from the edited audio and checked against the decoded files. Active speech targets before encoding are −18.55 dBFS RMS for Vigil, −19 for the Abyssal, −19.05 for the Hollow and −19.3 for Carillon and Seer. Vigil gets a 2.2 dB presence lift at 2.25 kHz. The Abyssal gets 1.6 dB at 157 Hz.

For each Hollow line, `bassOffsetSec` and `bassLengthSec` select the lead phrase from Undertow. High-pass at 45 Hz, add 3.4 dB at 1.65 kHz, trim 1.5 dB at 230 Hz and apply gentle saturation. The `from`, `take` and `offsetSec` fields identify the original opponent recording and where to cut its ending before trimming quiet edges. Play that ending at 72% speed and 29.5% amplitude. Apply the pitch-preserving tempo factor `echoTempo` and offset `echoDelaySec` from each entry. The last audible word should trail the bass by about 120 ms. The offsets range from 80 to 270 ms, measured from the start of the trimmed bass clip. Add a short reverse swell and a 560 ms diffuse tail. Preserve the ellipsis in the captions. The Hollow mirror stays silent.

## Find a matchup

| Pair | Opening | Winner 1 | Winner 2 |
|---|---:|---:|---:|
| Vigil / The Abyssal | 0.14 s | 0.14 s | 2.32 s |
| Vigil / Carillon | 4.66 s | 4.84 s | 7.14 s |
| Vigil / Void Seer | 9.54 s | 9.23 s | 11.42 s |
| Vigil / The Hollow | 13.1 s | 13.7 s | 16.79 s |
| The Abyssal / Carillon | 17.46 s | 19.6 s | 22.61 s |
| The Abyssal / Void Seer | 23.26 s | 25.0 s | 28.02 s |
| The Abyssal / The Hollow | 29.14 s | 29.94 s | 32.89 s |
| Carillon / Void Seer | 34.8 s | 35.4 s | 37.57 s |
| Carillon / The Hollow | 41.15 s | 39.88 s | 42.75 s |
| Void Seer / The Hollow | 46.29 s | 45.28 s | 47.17 s |
| Vigil / Vigil | 51.14 s | 50.23 s | 50.23 s |
| The Abyssal / The Abyssal | 55.17 s | 52.66 s | 52.66 s |
| Carillon / Carillon | 60.78 s | 55.28 s | 55.28 s |
| Void Seer / Void Seer | 66.02 s | 58.21 s | 58.21 s |
