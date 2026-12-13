# Gravity Well on Steam

13 December 2026 · Public baseline `52be9ad` · Private Windows x64 candidate `7cc461e`

**Next, complete an Arcade run on the private Windows build with a controller.** Reopen the game and check the result, last replay and remap. The portable build already started twice from a clean directory with spaces in its path, entered Arcade stage one, decoded samples from all five endings and retained the music setting after restart. Both launches used a hidden, muted window and software rendering. Steamworks access, client launch, entitlement and partner configuration remain unverified.

## What can ship through each path

| Path | Evidence in this checkout | Intended use |
| --- | --- | --- |
| `playtest:win` in `apps/steam-shell` | [Build and restart check](../apps/steam-shell/README.md#private-windows-x64-playtest) for a sandboxed local guest. | Private offline evaluation. Unsigned, with no Steam API or public services. |
| `npm run steam:web-artifact:ci` | [Development profile](../.env.steam) and a static HTTP smoke test. Online features are off. | Inspect assets. It has no native Steam ticket provider. |
| `npm run steam:native:ci` | [Windows CI](../.github/workflows/ci.yml) builds Electron, runs bridge tests and checks the packaged files and release manifest. [Earlier evidence](ONLINE_ALPHA_READINESS.md) records a local package check. | Controlled online alpha only. [Build validation](../apps/game-web/src/build/steamAlphaReleaseAttestation.ts) requires authentication, online play, ranked and the live match runtime. |
| Retail | The [shell configuration](../apps/steam-shell/package.json) and [smoke test](../apps/steam-shell/scripts/smoke-win.cjs) both expect the alpha profile. | Define and test a separate retail profile before review. |

**Online release blocker.** The [game entry point](../apps/game-web/src/main.ts) only enables the public online menu and online match runtime on web. An attestation that reports the three flags as enabled cannot prove a Steam player can enter matchmaking. Before calling any Steam build online, verify the installed route, including the origin the [API accepts](../apps/api/src/ops/runtimeSecurityPosture.ts), sign-in, lobby, two clients, a completed set and exactly one result.

**Recommended scope.** Let a licensed player use training, local AI, Arcade and local replays when the game service is down. Require a fresh Gravity Well session for accounts and matchmaking. James should confirm offline access, whether ranked ships at launch and what progress carries over from testing. If online readiness slips, build a separately validated local playtest profile. Keep the online alpha checks intact.

## Engineering order

1. **Prove the package can boot.** [Electron loads a file URL](../apps/steam-shell/main.cjs). [Vite](../apps/game-web/vite.config.ts) has no packaged asset base, [portraits](../apps/game-web/src/view/matchPresentation.ts) and [audio](../apps/game-web/src/view/audio/soundLibrary.ts) use root paths, and the shell limits fetches to HTTPS and WSS. A valid directory can still give a blank window or missing fighters. Test a new Windows install in a path containing spaces. If resolution fails, serve bundled files under one restricted local origin, align navigation, IPC sender checks and asset loading, and retain sandboxing. Exercise non-auth network calls from that origin too.
2. **Make progress durable.** The public baseline used an in-memory map. The candidate [Steam adapter](../apps/game-web/src/platform/steam.ts) now uses account-scoped renderer storage. Run the [account checks](ACCOUNT_RELEASE_CHECKS.md) on the final packaged origin and verify recovery from interrupted writes. Test a remap, audio setting, Arcade result and saved replay across quit, restart, switching users, an update and downgrade. Keep tokens and tickets out of saves. Defer [Steam Cloud](https://partner.steamgames.com/doc/features/cloud) until two-machine conflict handling is tested.
3. **Separate identity, access and ownership.** The [current entitlement check](../apps/game-web/src/platform/entitlement.ts) tests for an account ID. Specify how the licensed app is verified, including offline, expired and shared access, using [Valve's ownership guidance](https://partner.steamgames.com/doc/features/auth). The [API](../apps/api/src/server.ts) configures one verifier AppID. Give Playtest an isolated matching verifier and staging endpoint before admitting testers. The shell and smoke currently target the public API. Bind endpoint, AppID, identity, ruleset, balance profile and commit to each supported package and reject mismatches.
4. **Test recovery before invitations.** Rehearse first and returning sign-in, service unavailable at boot, retry with a fresh ticket, expiry during a match, and account switch. Check retry specifically because `authAttempted` persists after initial failure. Follow the [explicit-link policy](STEAM_IDENTITY_LINK_MERGE_POLICY.md). A conflicting link must leave both accounts intact. Test an old replay with its original checksum, an incompatible replay with an explanation, and a second account without access to the first player's private data.

## Reusable checks

Run from a clean, disposable checkout on the Windows build machine with Node 22. These commands replace generated output. The native job needs the public build variables from the `steam-package` job in [CI](../.github/workflows/ci.yml). The ignored `.env.steam-alpha` is absent from a fresh checkout. Use the CI job as the reference, with no publisher key or development ticket in the client environment.

```powershell
git status --porcelain
git rev-parse HEAD
npm ci
npm run replay:check
npm run rollback:soak
$env:STEAM_REQUIRE_CLEAN_RELEASE = "true"
npm run steam:native:ci
```

Stop on failure or a dirty checkout. Keep the manifest in `resources/app/web/steam-alpha-release.json`, exact Git SHA, executable hash, build log and test results together. The [native package policy](STEAM_BUILD_PROFILE.md) calls for signing and verifying the Windows client before distribution. Inspect the signed directory under `apps/steam-shell/release/GravityWell-win32-x64/` for the executable, binding, DLL, licensed files and notices. Exclude `steam_appid.txt`, development tickets, test tools and credentials.

## Installed playtest checklist

- [ ] **Partner setup.** Confirm Steamworks access and the game's AppID. Create a separate [Steam Playtest](https://partner.steamgames.com/doc/features/playtest) child AppID with its own library assets, depot and launch option for `GravityWell.exe`. Prepare [SteamPipe](https://partner.steamgames.com/doc/sdk/uploading) app and depot definitions for the signed directory. Set a [private branch password before publishing a build](https://partner.steamgames.com/doc/store/application/builds). Record the BuildID and depot manifests. Complete Playtest's simplified store and build reviews before external access.
- [ ] **Native launch.** Install through the Steam client on a clean PC. Check the idle film, fonts, five rigs, voices, fighter select, tutorial, full ladder, all five victory scenes, skip, final dunk, replay review and exit. Repeat after an update. Save a short capture and redacted load failures.
- [ ] **Controllers.** Finish the route with an Xbox pad and a PlayStation pad under Steam Input. Test reconnect, overlay focus, no double input and text entry. Replace mixed keyboard and pad prompts in [training](../apps/game-web/src/view/firstFlight.ts) and [skip](../apps/game-web/src/view/finalDunk.ts). On real Deck hardware via Proton, check suspend, resume, frame pacing and legibility at 1280×800. Aim for 12-pixel glyph height and check the 9-pixel minimum. [Valve's hardware review](https://partner.steamgames.com/doc/steamhardware/compat) is separate from launch approval.
- [ ] **Online cohort.** With two authorised accounts on separate networks, prove direct and forced-relay sessions, reconnect, interruption, one settlement and matching replay checksums. Record latency, rollback depth, build and ruleset. Use the [online readiness gates](ONLINE_ALPHA_READINESS.md) before widening access. A local two-client test cannot establish this.

## Store and release

Start the owner work alongside engineering. Verify onboarding, tax and bank status, fee date and the earliest release date shown in Steamworks. Valve's [onboarding guide](https://partner.steamgames.com/doc/gettingstarted/onboarding) lists a **21-day wait** from fee payment for the first few titles. A public Coming Soon page must run **at least two weeks**. Track both deadlines independently.

Prepare actual gameplay screenshots, trailer, capsules, pricing, supported languages, measured minimum specs, support contact and accurate online/account disclosures. Inventory generated content, including [portraits](../art/reference/portraits/generated/PROVENANCE.md) and [recorded voices](../art/review/match_voices/PROVENANCE.md), retain permission and licence evidence, and complete the [content survey](https://partner.steamgames.com/doc/gettingstarted/contentsurvey). Distinguish assets created during development from any generation at runtime.

Submit store presence before the near-final default-branch build. Budget at least seven business days for each review and allow for revisions. Give reviewers a short route to all advertised modes. Check the [review criteria](https://partner.steamgames.com/doc/store/review_process) and [release sequence](https://partner.steamgames.com/doc/store/releasing). James approves the candidate, balance, pricing and launch timing before an authorised partner releases it.

**Rollback drill.** Record the BuildID of the last working signed package and its compatible backend configuration. Rehearse reverting a private [branch](https://partner.steamgames.com/doc/store/application/branches) and reopening saves before promotion. If players cannot launch, lose progress or get duplicate results, stop invitations or affected queues, restore the compatible build through Steamworks and verify login, save and replay on a fresh install. For a first release with no known good predecessor, protect player data, publish a status update and validate a corrected build. Never overwrite a newer save during rollback.
