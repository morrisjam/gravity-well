# Gravity Well network checks · 13 December 2026

## Ranked matches in two browsers

The [previous CI run](https://github.com/morrisjam/gravity-well/actions/runs/49131871306/job/151136597765) failed while replacing a direct WebRTC connection. Both clients reached transport generation 2. The API received the first replacement signal 7.75 seconds after the first disconnect and the other client's first signal after 17.86 seconds. The first HTTP 409 followed at 21.53 seconds, past the 20-second reconnect window. This sequence is consistent with a slow setup. The logs do not establish the cause of the delay.

The [quarter-scale run](https://github.com/morrisjam/gravity-well/actions/runs/49165236940/job/151243119011) got further. Both browsers reached the reconnect endpoint, 19.51 and 20.07 seconds after the first disconnect. The second request missed the 20-second grace period and the match resolved as a forfeit.

The [next run](https://github.com/morrisjam/gravity-well/actions/runs/49166070080/job/151245786907) passed both paths with the same rendering settings. The direct and forced-relay steps took 164 and 145 seconds for 3,708 and 2,988 frames respectively. On a local two-core quota, one relay test also timed out during initial connection setup while both browsers were drawing the arena.

The [ranked browser test](../apps/game-web/scripts/ranked-root-browser-smoke.ts) runs two separate Chromium processes at a 1280 × 720 CSS viewport and quarter pixel density. During connection setup and accelerated play, the [game loop](../apps/game-web/src/main.ts) draws the arena on the first eligible tick and every 30 ticks thereafter. It holds the last arena image while recovery pauses the simulation. The HUD, input, networking, rollback and simulation keep their existing schedules. The 8× rate, connection deadlines, 180-second settlement limit, proof checks and replay checks are unchanged.

Sampling requires the instrumented build with `VITE_LOCAL_RANKED_ROOT_SMOKE=true` and a loopback root URL with `rankedRootSmoke=1`. The [visual test](../apps/game-web/scripts/visual-alpha-smoke.ts) uses normal rendering. A same-ID comparison of ordinary production builds before and after the change found identical output files.

On Homebox, two Chromium processes shared a two-core CPU quota against an isolated API, PostgreSQL 16 and local coturn. Times start at the first disconnect and include both clients. Both runs verified the persisted replay and accepted result with zero late or conflicting inputs.

| Route | Both reconnect requests received | Final report ready | Verified frames |
| --- | ---: | ---: | ---: |
| Direct | 0.55 s | 44.54 s | 2,914 |
| Forced relay | 0.73 s | 46.74 s | 3,680 |

**Still to playtest** — Check recovery at full rendering load on a slow device against a second machine. Watch the arena, HUD and controls as the connection returns. The ranked test verifies the protocol and the saved result. Its failure screenshot may show a held arena image behind a current HUD. The visual test does not exercise an online reconnect.

The earlier quarter-scale tests on Homebox used the `753dc0e` game with an isolated loopback API and PostgreSQL 16. With both browsers sharing a four-core CPU quota, the API received both reconnects within 10.92 seconds on the direct path and 13.00 seconds through a forced local coturn relay. Both timings start at the first disconnect. The relay match settled after 4,756 frames. Both participants read back the result and the persisted replay. These are individual runs with different match seeds. Real networks and suspend recovery still need testing.

To investigate another failure, compare the API timestamps for both disconnects, transport attempts, ICE requests, signals and reconnects. The browser log timestamps messages and records the reason code on a signaling conflict. It takes a copy of the console log before capturing failure screenshots, so screenshot-related WebGL warnings cannot be mistaken for earlier stalls.

## Earlier transport checks at `52be9ad`

The desktop runner used `52be9ade9653012205677ba5c3a01677422f7e95` for both tickets, plus the recovery test changes below. It built only the smoke pages, so the result does not attest a release bundle.

## What changed

The previous browser drill closed a fully drained channel. The new drill interrupts the forward path after one peer has stored epoch 1 frame 120 but before the sender's input pump can retire it. A smoke-page listener suppresses the application ACK and closes both real peers. The drill requires a closed-transport error and one queued frame. An ordinary ACK or a timeout fails the drill.

After authenticated reconnect and checkpoint agreement through 119, the replacement transport must expose the original receipt with no stale peer confirmation. The pump retries once while the opposite peer sends a fresh input. The receiver must still have one frame 120 with the original receipt timestamp, the upload queue must drain, and both sides must confirm 120. The runner requires `recovery.lostAckRetries === 1`. A linked-channel Vitest also consumes the first input before the cut, delivers the obsolete ACK after replacement and batches the retry with a new input. Only the new input may reach the pending map.

## Repeat locally

From `apps/game-web` with workspace dependencies installed, run the focused checks sequentially.

```sh
nice -n 15 ../../node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism --no-cache --configLoader runner src/net/webRtcFrameTransport.test.ts src/net/webRtcRecoveryCheckpoint.test.ts src/dev/webRtcRollbackScenario.test.ts src/net/rollbackNetworkSoak.test.ts
nice -n 15 ../../node_modules/.bin/tsx scripts/rollback-network-soak.ts
```

For Chrome, follow the [local browser setup](WEBRTC_TRANSPORT.md#local-browser-smoke) with an empty migrated loopback PostgreSQL database, disposable keys, guest matchmaking, and separate unused loopback ports. Set the API release SHA and allowed build to the same full SHA as both runner variables. Use empty STUN URLs and a dummy loopback TURN URL with a disposable shared secret so the API issues temporary credentials and the direct harness removes all TURN URLs. Leave forced relay off. Serve the updated smoke pages and run from the repo root with the local origins and SHA substituted.

```sh
WEBRTC_SMOKE_URL="$WEB_ORIGIN/webrtc-smoke.html" \
WEBRTC_BROWSER_SMOKE_API_BASE_URL="$API_ORIGIN" \
WEBRTC_BROWSER_SMOKE_BUILD_VERSION="$SHA" \
WEBRTC_BROWSER_SMOKE_EXPECT_RELEASE_SHA="$SHA" \
npm run webrtc:browser-soak -- --duration-seconds 60 --output build-artifacts/direct-60s.json
```

Stop the temporary services and remove the disposable database and profiles after saving sanitized diagnostics.

## Results

- All 40 tests in four focused files passed. TypeScript reported no diagnostics for the three changed TypeScript entry points and their imports.
- The default `local-alpha-adverse-v1` simulation ran 3,600 frames with seed 20260713, six frames of one-way base latency, four frames of jitter and 5% attempt loss. It dropped 58 and 62 packets by direction, drained in 13 frames and left zero pending or unrecovered inputs. Both clients matched canonical checksum `569464328`. P1 and P2 rollback depths were 17 and 18 frames at p95, with maxima of 30 and 27.
- The same-page Chrome phase used two real direct DataChannels in succession. Each side made 10 rollbacks with maximum depth 12 and confirmed frame 119 at canonical checksum `3007441247`. The server observed disconnect and reconnect, advanced generation 1 to 2 and rejected stale signaling with HTTP 409. Both sides agreed the checkpoint, the sender retried exactly once and both confirmed frame 120.
- Two Windows runs with Node 22.14.0, PostgreSQL 18 and local Chrome took 60.037 and 60.034 seconds for the isolated soak. Each ran 3,600 frames at 60 Hz in 12-frame windows. On each run both contexts used direct paths and acknowledged 3,601 frames each including preflight. Each side recorded 300 rollbacks, maximum depth 12, confirmation through 3,599 and canonical checksum `2647292601`. Neither soak recorded a submit, poll, confirmation or protocol failure or disconnect. The subsequent one-page script stalls lasted 760 and 765 ms. The other peer stayed connected, both confirmed epoch 2 frame 0 after resume and completion resolved.
- After tightening the reverse-direction frame and input assertions, the final short run passed the same recovery drill and a 60-frame isolated soak in 1.035 seconds. Both sides confirmed 59 with checksum `1113055265`. The initial harness prototype had let the normal listener retire the ACK first. Registering the interceptor before the transport fixed the test setup. No runtime change was needed.

The evidence folder contains `rollback.json`, `vitest.txt`, `typecheck.txt`, `direct-60s.json`, `direct-60s-repeat.json`, `direct-final-1s.json` and final TypeScript source hashes. Browser reports omit local paths, origins, console text and synthetic identifiers.

## Limits and next checks

The controlled interruption runs in the same page. Its checkpoint uses the already verified canonical checksum on both sides. Frame 120 exercises transport and a dedicated outgoing pump only. The separate timed soak runs paired rollback simulations in the runner and sends batches through two storage-isolated Chrome contexts. It introduces delayed application input on a reliable channel. Only the accelerated model injects packet loss and jitter. No WAN, real relay, OS sleep, full game UI or ranked settlement was tested here.

For a separately authorized staging run on the exact candidate build:

1. Use two physical devices on independent networks. Force short-lived TURN for 30 minutes and verify selected relay pairs before and after replacement. Repeat with normal ICE and record actual candidate paths.
2. Repeat the interruption with one-way delay, jitter and loss under controlled network shaping. Background one device and switch Wi-Fi during outstanding inputs. Within grace, require one generation advance, matching confirmed-prefix checksums, no duplicated or missing inputs, fresh two-way confirmations and matching final replay proofs. Beyond grace, verify the server's terminal outcome and reject late resume.
3. Restart the staging API with the data channel active. Check heartbeat recovery and settlement on both devices. Retain build, timing, ACK, rollback, disconnect and settlement diagnostics without tokens or candidate addresses.
