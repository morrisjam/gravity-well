# Account and progress release checks

Use approved test identities on a disposable browser profile or Steam installation. Record the build, platform, test alias, observed settings and run counts only. Keep credentials, tickets, account IDs and personal data out of evidence.

## What the client restores

- `src/platform/index.ts` in `apps/game-web` selects the platform. In `src/main.ts`, startup and web account changes wait for pending saves, clear the previous identity's state, then load settings and Arcade history by account ID. Only the device slot reads unscoped legacy saves. A cached profile supplies missing settings. A remote web profile still takes precedence. History is merged within the active account.
- Steam uses the account ID returned by ticket exchange. Profiles, settings and history use the renderer's local storage under `gravity_well.steam.persistence.v2`. Ticket and session material stay out of these saves. There is no Steam Cloud sync. Without an account ID, `local:steam` is a shared device slot. It cannot distinguish offline players. The old process-only store has no recoverable data after exit.
- Web resolves a signed-in account or a guest ID. Sign-out clears the signed-in session and resolves the guest again. The existing web session storage and server authentication are unchanged. Guest expiry or cleared storage can yield a new ID.

## Manual release checks

1. **Web guest** — From Title → Login, continue as guest. Change volume and theme, finish an Arcade run, reload and check Settings and Local → Arcade History. Check recent runs and best clears.
2. **Web account switch** — From Settings → Manage Account, sign in to a separate test account A. Check Login, Main and Settings agree. Change settings, record a different run and sign out. Confirm the original guest returns. Repeat with B, then A. Check history, rankings, room and replay lists for stale data, including with slow profile responses.
3. **Guest upgrade** — Treat this as a separate release gate. The upgrade checkbox defaults on. The API can retain the guest ID and the web adapter retains the guest slot. After an approved upgrade, sign out and reload. Verify the guest cannot access the upgraded account's private state. Escalate any reuse before release. No linking or merge policy changed here.
4. **Packaged Steam** — Launch through Steam as A. After a match, change volume again without starting another match. Fully quit, relaunch, and verify the latest volume and runs. Repeat as B on the same machine, then return to A. Also test an in-place update. The shell loads a local file with Electron's default session. Actual storage continuity across launches and installation paths needs this rehearsal.
5. **Failures** — Check unavailable exchange shows recovery text and no previous signed-in progress. Test restricted and full storage, suspend during startup and immediate exit after a save. Verify the last complete save after storage recovers. Writes are asynchronous. Failure reporting is currently diagnostic only.

## Other visible risks

- Steam Login hides web forms, but Settings still offers Manage Account and Sign Out. Without a web callback, Sign Out returns to Main and leaves Steam signed in. A missing display name can expose the raw account ID in the summary.
- Web settings-only profile saves can clear the display name. Check it after a match and history sync. On web, compare a menu-only change with the last remote profile after reload. Separate fighter presentation preferences and input bindings are outside the scoped settings checks.

The focused tests use synthetic sessions, renderer storage and real composition-root functions. They do not validate live authentication, native storage lifetime or screen rendering.
