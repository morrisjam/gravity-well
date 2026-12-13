# Account and progress release checks

Use approved test identities on a disposable browser profile or Steam installation. Record the build, platform, test alias, observed settings and run counts only. Keep credentials, tickets, account IDs and personal data out of evidence.

## What the client restores

- `src/platform/index.ts` in `apps/game-web` selects the platform. In `src/main.ts`, startup and web account changes wait for pending saves, clear the previous identity's state, then load settings and Arcade history from its local slot. Only the shared device slot reads unscoped legacy saves. A cached profile supplies missing settings. A remote web profile takes precedence until the player edits setup, changes settings or starts playing. A late response can still merge history within the active account.
- Steam uses the account ID returned by ticket exchange. Profiles, settings and history use the renderer's local storage under `gravity_well.steam.persistence.v2`. Ticket and session material stay out of these saves. There is no Steam Cloud sync. Without an account ID, `local:steam` is a shared device slot. It cannot distinguish offline players. The old process-only store has no recoverable data after exit.
- Web sign-up and sign-in retire the guest ID, token and expiry only when the authenticated response adopts that guest ID. The account keeps its scoped saves. Sign-out then resolves a fresh guest. Signing into a different account preserves the original guest. Sign-out and session expiry also handle older installs with the same ID in both slots.
- Web guest creation allows four seconds for the request and response body together. On failure the client keeps an existing guest scope or generates a local one. Late responses cannot replace it. A new server ID after token expiry or an offline start keeps a known guest's local save key for settings, Arcade history and the last replay. Network requests use the current server ID. Upgrading requires the displayed guest and a usable guest token.
- Expired guest IDs from old versions without a recorded save key have ambiguous ownership. Their data stays on disk and is not automatically assigned to a new account. A still-valid guest session can establish the key before expiry.

## Manual release checks

For renewal checks, use short-lived test sessions. Reload after guest expiry and again after an offline start followed by a connected launch. Verify the original settings, run history and last local replay remain available. Let a token expire during signup and check that upgrading prompts for a reload. Delay the profile response until after entering Arcade and confirm the match, selected fighters and ladder progression are unchanged. On a new device, repeat the delay while switching tabs or simply opening Local. The remote preferences should still load before the first edit.

1. **Web guest** — From Title → Login, continue as guest. Change volume and theme, finish an Arcade run, reload and check Settings and Local → Arcade History. Check recent runs and best clears.
2. **Web account switch** — From Settings → Manage Account, sign in to a separate test account A. Check Login, Main and Settings agree. Change settings, record a different run and sign out. Confirm the original guest returns. Repeat with B, then A. Check history, rankings, room and replay lists for stale data, including with slow profile responses.
3. **Guest upgrade** — With the default upgrade checkbox enabled, change guest settings and complete a run before an approved upgrade. Confirm the upgraded account keeps that progress. Sign out and check for a fresh guest without the upgraded settings or history, then reload and check again. Sign back in and verify the saved progress. Repeat sign-out with guest creation unavailable. Escalate any reuse before release.
4. **Packaged Steam** — Launch through Steam as A. After a match, change volume again without starting another match. Fully quit, relaunch, and verify the latest volume and runs. Repeat as B on the same machine, then return to A. Also test an in-place update. The shell loads a local file with Electron's default session. Actual storage continuity across launches and installation paths needs this rehearsal.
5. **Failures** — On a clean web profile, stall guest creation and confirm local play becomes available after the four-second deadline. Repeat with a delayed response body and verify the late response cannot switch profiles. Check unavailable exchange shows recovery text and no previous signed-in progress. Test restricted and full storage, suspend during startup and immediate exit after a save. Verify the last complete save after storage recovers. Writes are asynchronous. Failure reporting is currently diagnostic only.

## Other visible risks

- Steam Login hides web forms, but Settings still offers Manage Account and Sign Out. Without a web callback, Sign Out returns to Main and leaves Steam signed in. A missing display name can expose the raw account ID in the summary.
- Web settings-only profile saves can clear the display name. Check it after a match and history sync. On web, compare a menu-only change with the last remote profile after reload. Separate fighter presentation preferences and input bindings are outside the scoped settings checks.
- Older clients that already signed out and left only a guest slot cannot be distinguished locally from an ordinary guest. Server-side authorization and session invalidation remain separate release checks.

The focused tests use synthetic sessions, renderer storage and real composition-root functions. They do not validate live authentication, native storage lifetime or screen rendering.
