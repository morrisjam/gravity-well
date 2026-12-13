# Gravity Well console release plan

13 December 2026 · Source baseline `52be9ad` · Feasibility assessment

**Investigate Xbox Series X|S first. Keep the Steam and browser releases independent.** The first investment should be one playable offline round on Series S. It will tell us whether we can keep the TypeScript simulation, what the renderer will cost to port and whether we can sustain the fight at 60 Hz. Console access, a supported runtime and hardware performance are all unverified.

## What the Xbox changes make possible

| Route | Available now | What Gravity Well still needs |
| --- | --- | --- |
| ID@Xbox | Microsoft [removed the initial concept approval step on 2 December](https://news.xbox.com/en-us/2026/12/02/making-easier-build-and-ship-games-xbox/). Enrolled developers can activate eligible retail consoles for development. | Confirm the studio’s membership, identity checks, agreements and device eligibility. The [activation instructions](https://learn.microsoft.com/en-us/gaming/gdk/docs/gdk-dev/console-dev/dev-kits/setup/activate-retail-console-as-dev-kit?view=gdk-2610) require authorized program access. Keep those materials private. |
| Console build | The [public GDK targets Windows](https://docs.xbox.com/announcements/gdk/release-notes). GDK with Xbox Extensions (GDKX) also targets consoles. | Obtain authorized console tooling and confirm a supported host for the game. Produce an [installable console package](https://docs.xbox.com/build/core-features/common/packaging/overviews/packaging-getting-started-for-console) and test it on hardware. |
| Xbox CLI | The [public technical preview](https://github.com/xbox/cli) covers Partner Center workflows including games, sandboxes, test accounts and Playtest. | After authorized sign-in, start with read-only inventory. Pin a tested CLI version before automation. Keep publishing and account changes under owner control. The CLI provides no rendering runtime. |
| Private Playtest | Microsoft supports [up to 10,000 players per test](https://docs.xbox.com/publishing/game-publishing/concepts/playtest) without prior certification or a commercial Store page. | [Partner Center prerequisites](https://docs.xbox.com/publishing/game-publishing/concepts/playtest-preview) include an Xbox game, valid IARC ratings, eligible uploaded packages and a known-user audience. Console packages must have been uploaded after 20 October 2026. Start small and offline. |

**Use a development sandbox for debugging.** Playtest runs in RETAIL. Xbox sign-in or network features require the associated game's live services configuration, so presence and achievements can become visible outside the test. Keep early tests offline and validate commercial purchase, licensing and upgrade paths separately. [Microsoft’s retail testing guidance](https://learn.microsoft.com/en-us/xbox/game-publishing/publishing-processes/managed-creators/publishing-processes-recommendations-for-testing-in-retail) explains the distinction.

## Work the current release can reuse

Paths below are relative to [the game client](../apps/game-web/src/). These tickets can proceed while James playtests balance.

1. **Verify controller ownership.** [Match introductions](../apps/game-web/src/view/matchPresentation.ts) and the [final dunk](../apps/game-web/src/view/finalDunk.ts) in the release candidate use the [local pilot’s confirm input](../apps/game-web/src/view/controllerUi/presentationConfirm.ts). Repeat the automated held-button, spectator pad, disconnect, reassignment and resume tests on hardware. Navigate title, fighter select, Arcade, replay, rematch and account recovery with one pad and [TV safe areas](CONTROLLER_FIRST_FOUNDATIONS.md). Include platform text entry wherever typing remains necessary.
2. **Keep the simulation portable.** Package the five validated character definitions in a stable order. [Discovery currently relies on Vite or Node](../apps/game-web/src/content/characterPackageLoader.ts). Exercise the same `FrameInput` → `step` → `RenderSnapshot` path at 1/60 s outside the browser. Preserve fighter IDs, move data and replay format. Keep camera, subtitles, audio and slow motion off the simulation clock.
3. **Separate who is playing from who owns a save.** The [service factory](../apps/game-web/src/platform/index.ts) selects web or Steam. [Main](../apps/game-web/src/main.ts) already listens for suspend and resume, queues settings and Arcade history writes and refreshes controllers. This advances the [earlier audit](CONSOLE_COMPLIANCE_GAP_AUDIT_2026-02-15.md). Test interrupted writes and account changes with a fake device. A console adapter must finish durable writes within the platform lifecycle, isolate each user’s settings, runs and replays, recheck [entitlement](CONSOLE_ENTITLEMENT_GATEWAY.md), and handle [quota, corruption and conflicts](CONSOLE_PERSISTENCE_ABSTRACTION.md). Test sign-out mid-save and offline license expiry.
4. **Package the presentation locally.** The [Steam shell](../apps/steam-shell/README.md) hosts a browser client with Electron. [Three.js and custom WebGL shaders](../apps/game-web/src/view/scene.ts), DOM menus, Web Audio and the [idle video element](../apps/game-web/src/view/homeOpening.ts) all need verified equivalents. Inventory GLBs with animation cues, stage textures, fonts, portraits, pilot audio and the opening film. Record platform rights, formats and hashes. Test decoding, missing media fallback, mute, subtitles, skip, suspend and cold launch without a CDN.

## First playable proof

**Desktop reference captured.** The [Vigil versus The Hollow sample](../apps/game-web/public/replays/vigil-hollow-2026.12.replay.json) records Veteran AI against Veteran AI with set seed 1, round index 0, rules, balance tuning and every frame checksum. At 60 Hz the round lasts 3,151 frames. Node and desktop Chrome matched every checksum, ending at `2236440847`. Both use V8. Neither proves parity with a console host.

Compare the raw player states, game time and RNG at zero-based frames 121 (P2 crosses the boundary after launch), 703 (P1 spends a break), 980 (Vigil guards) and 3,150 (P1 wins by dunk). The in-game viewer counts frames starting at one. Capture reference footage and repeat on a minimal second host before investing in menus or a full asset conversion. Keep the short [replay check](REPLAY_CHECKSUM_RUNNER.md) for fast diagnostics.

```sh
npm run replay:check
npm run replay:run --workspace @gravity-well/game-web -- --input public/replays/vigil-hollow-2026.12.replay.json --expect-inline
npm run replay:run --workspace @gravity-well/game-web -- --input replays/alpha-visual-2026.09.replay.json --expect-inline
npm run rollback:soak
```

Prefer a supported host that can run the same simulation code. If console runtime support is unavailable, prototype a native renderer in a console-supported engine or with a porting partner. Drive it first from recorded snapshots, then from live inputs. A snapshot viewer proves only the presentation. Price a simulation rewrite separately if the original game logic cannot run there.

| Gate | Proposed project acceptance evidence |
| --- | --- |
| Simulation | Replay the full round and one fixture for each remaining fighter on both runtimes. Require equal frame counts, every checksum and the winner. Compare raw positions, timers and RNG at transitions because [the hash quantizes numbers](../apps/game-web/src/sim/checksum.ts). Save the first divergent frame. |
| Device | Install from a clean package. Boot offline, use a physical pad, play the round, skip the final replay and rematch. Compare scale at the rim and centre, wing coverage, guard diamond, fighter facing after a wrap and HUD readability with the same reference frames. |
| Performance | On Series S, target 1080p output and a 16.7 ms 99th-percentile frame time during ten minutes of repeated combat. Record CPU, GPU, memory and missed simulation ticks. Require zero dropped simulation steps. Repeat on Series X before committing to both. |
| Recovery | Suspend during a save, the opening, a fight and the results screen. Resume without duplicating a result, swapping users or consuming a held button. Capture build ID, hardware, timings and redacted logs. |

These are engineering targets. Before submission, map each applicable [Xbox certification test](https://docs.xbox.com/publishing/certification/console-cert-tested-requirements) to evidence from the release candidate, including install/update, user changes, privileges, suspend and network loss.

## Online and other platforms

Keep online play behind a separate decision. The [current transport](WEBRTC_TRANSPORT.md) uses authenticated signaling, reliable ordered browser data channels and TURN. Prove a permitted console transport can preserve frame ordering, acknowledgements, reconnect and single settlement. Run the [rollback soak](ROLLBACK_NETWORK_SOAK.md), then two devices on different networks with direct and relay routes, disconnects and denied multiplayer permissions. Verify privacy, child accounts, blocking, invitations and cross-network choices before enabling matchmaking. Keep [diagnostics](RELEASE_CRASH_DIAGNOSTICS.md) redacted and disable unapproved telemetry and exports.

| Target | Next decision |
| --- | --- |
| PlayStation 5 | Prepare a short pitch, gameplay clip and performance evidence from the Xbox proof. [Sony requires partner registration approval and a signed agreement](https://sonyinteractive.com/en/news/blog/showing-your-game-to-playstation/) for tools and documentation. Budget separate user, save, controller and certification work. |
| Nintendo | [Switch access requires a request after registration](https://developer.nintendo.com/register). [Nintendo’s public Switch 2 notice](https://developer.nintendo.com/home/developing-for-switch2) currently says new access requests are closed. Recheck before scheduling. If pursuing Switch, test handheld text size, dock transitions, controller changes, memory and effect density early. |

Proceed to full production only after the hardware proof, a scoped port estimate and an owner decision on offline versus online launch. If deterministic parity fails, keep cross-platform matchmaking disabled and revisit the runtime before converting the full roster.
