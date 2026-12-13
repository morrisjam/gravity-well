# Gravity Well release preparation

13 December 2026 · [Public web playtest](https://play.gravitywell.space/) · [Current release identity](https://play.gravitywell.space/release.json)

**Use guest play for this build.** The public game includes all five ink portrait sets, voiced Arcade endings and the updated replay menu. The live browser check at `753dc0e` went through Enter, Continue as Guest and Local into Vigil versus the Hollow. Both Pages hostnames served the same commit. All 43 SVGs and 15 Arcade voice files matched the release.

**Hosted online play remains unverified.** The public menu offers Online, but the API health endpoint returned HTTP 403 with Cloudflare error 1000 before and after deployment. Check the API route with the hosting owner before testing sign-in, matchmaking or cloud saves. The local network tests use a separate database and API.

**Separate builds.** The private offline Windows playtest remains at `7cc461e`. [Lacuna and Tripline](../production/SIXTH_FIGHTER_CANDIDATES.md) remain a separate gameplay prototype. Her visual design is on hold.

## What to play

1. Open **Local**. Pick a portrait, switch to P2 and pick the same fighter. Check both markers and colours. Switch to Arcade and confirm the opponent follows the ladder. Switch back and check the previous selection.
2. Finish **Arcade Ladder**. The normal victory pose leads into a skippable ending, the results card and Run Again. Hold confirm across the transition and try a disconnected or second controller. A slow or missing ending should still leave the run recorded and the illustrated result available.
3. Open **Replays**. Start with the Vigil versus Hollow sample. Press Space to play, D for analysis, and left or right to step. On a controller use confirm, up to show details, down to hide them, left or right to step, shoulders for speed and back to leave. Finish a local round, restart, then use **Review Last Local Round**. The device keeps one completed AI Sparring or Arcade round per save slot, up to three minutes.
4. Test after an offline start, after guest expiry and after signing out. Follow the [account checklist](ACCOUNT_RELEASE_CHECKS.md). Do not use a personal profile for the account switching or recovery checks.

## Arcade review

Run `npm run dev` in `apps/game-web` and open `/arcade-finale-preview.html` on that local server to rehearse the endings without clearing a ladder. This page is excluded from production. The [timings and dialogue](../apps/game-web/src/view/arcadeStories.ts) use original captions, approved pilot art and dedicated voice recordings. The [animated scenes](../apps/game-web/src/view/arcadeTableaux.ts) also support reduced motion.

| Pilot | Scene | Duration | What to listen for |
| --- | --- | ---: | --- |
| Vigil | The night watch | 13 s | Two taps, a pause and the reply |
| Carillon | The second toll | 13.8 s | The bell answers from under the pool |
| The Abyssal | The catch | 12.6 s | The gauntlet closes on his wrist |
| Void Seer | Tomorrow | 13 s | The hesitation before choosing left |
| The Hollow | An echo | 15 s | Vigil's recorded farewell returns as the exact echo |

Both browser playtests covered the five scenes. All 17 voice cues and 10 effects finished in the full run. A delayed first take can wait briefly while the player can still skip. A file that takes too long leaves the caption in place. The reduced-motion opening now shows all three of Seer's paths. Check the [recording notes](../production/MATCH_VOICE_DIRECTION.md#arcade-pickups--13-december-2026) and listen again on physical speakers after a real win.

## Release trailer

The [editable trailer](../production/trailer/README.md) cuts 22 shots to the battle theme. The 44.27-second export passed decode, caption placement and source checks. A replacement clip rendered successfully. A deliberately overlong trim failed validation.

Before publishing, capture The Hollow fighting at 1080p60 to replace one of the repeated Vigil and Void Seer shots. The first cut uses upscaled 720p footage. Listen through the voice exchange, music cuts and impact cues. Publish alongside or after the new fighter selector shown in the Arcade shot. Keep online and platform claims out until those modes ship.

## What the checks establish

The [web release CI run](https://github.com/morrisjam/gravity-well/actions/runs/49153309626) timed out twice while checking mirrored AI matches. The follow-up gives each of the 12 games its own 15-second limit. The same five rounds per game run in both seat orders, comparing frame counts and winners across all 120 simulations. All 1,456 web tests in 171 files and 366 API tests passed locally under Node 22. The earlier private Windows check passed 17 shell tests.

Chrome also logged WebGL context loss during the multi-page checks. One run logged resource deletion warnings on restoration. Reproduce this on a sustained single-page session and test device sleep before treating GPU recovery as verified.

| Area | Evidence | Remaining check |
| --- | --- | --- |
| Web | Production build, type check, asset checks and bundle budget. The release preflight measured 338,456 bytes of compressed initial JavaScript against 340,000. | Keep heavy screens lazy. Recheck the packaged build on lower-end devices. |
| UI | Desktop Chrome exercised selection, mirror and ladder states, held button handling, compact playback and expanded analysis. Layout checks cover portrait and landscape. | Physical controllers, safe areas and play at TV distance. |
| Arcade | All five endings rehearsed in isolation. Scripted final-stage victories with Vigil exercised pause review, skipping, normal finish and results. | A complete uninterrupted human run with each pilot, losses, continues, retries and audio mix. |
| Accounts | Chrome with a simulated API retained settings, a cleared run and its replay through offline boot, renewal, expiry and upgrade. The next guest was empty. Signing back in recovered the saves. | Live session invalidation, older unmarked guest IDs, installed Steam restart and account switch. |
| Replay | Node and Chrome agreed on all 3,151 checksums and raw states at four key transitions. Failed or abandoned sample loads left the player in control. | Independent runtime, old recordings and long-session memory use. |
| Network | [Local recovery tests](RELEASE_NETWORK_TESTS.md) covered an interrupted input acknowledgement and two Chromium clients recovering, settling and reading back the same replay on direct and forced TURN connections. | Repeat on two devices and networks. Check suspend, recovery and a long soak before opening online play. |

## Release order

1. **Web playtest.** Keep balance changes separate. Log matchups, difficulty and replay frame numbers. Prioritise reproducible readability, recovery or data-loss issues before tuning.
2. **Windows installation.** The [private Windows x64 prototype](../apps/steam-shell/README.md#private-windows-x64-playtest) launches offline from a portable zip. A fresh Windows profile reached the first Arcade fight with all five fighters available. Changing the music level survived a process restart. The checks used hidden windows, muted audio and software rendering. Follow the [Steam plan](STEAM_RELEASE_PLAN.md) for a signed installation, hardware playtest, updates, entitlement and account isolation.
3. **Hardware feasibility.** Use the [console plan](CONSOLE_RELEASE_PLAN.md) and the recorded match for an offline Series S proof. Check controller ownership, rendering budget, save ownership, packaging and suspend before promising platforms.
4. **Lacuna.** In the [Tripline rehearsal](../apps/game-web/src/dev/tripline/README.md), compare the catch and brake drills, then play local versus. Check whether both players can read the line over the bright centre and whether a defender can parry the follow-up. Keep the borrowed Vigil rig and the movement probe out of production.
