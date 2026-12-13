# Gravity Well Steam Shell

This package is the native Steamworks host for the otherwise browser-based game client. It is intentionally outside the root npm workspaces so normal web/API installs do not download Electron or native Steam binaries.

The main process owns `steamworks.js`, waits for `getAuthTicketForWebApi(identity)`, retains each native ticket handle, and performs the Gravity Well API exchange. The context-isolated preload routes only the packaged Steam sign-in request over IPC, while ordinary web requests retain normal browser behavior. The main process accepts the configured HTTPS exchange endpoint only, refuses redirects, claims each ticket lease once, stops response streaming above 64 KiB before crossing IPC, and retains the native handle until the renderer's existing `finally` cancellation.

Local verification:

```bash
npm ci --prefix apps/steam-shell
npm test --prefix apps/steam-shell
npm run steam:alpha:build
npm run package:win --prefix apps/steam-shell
npm run smoke:win --prefix apps/steam-shell
```

`npm run steam:build` remains the offline development profile. Release packaging uses
`npm run steam:alpha:build`, which enables the allowlisted online, ranked, and live-match
runtime and emits `gw.steam-alpha-release.v1`. The native smoke requires that manifest's
API, Steam identity, ruleset, balance profile, and release profile to match this package's
own configuration. CI additionally rejects a dirty source tree or a release SHA that is not
the exact checked-out commit.

Set `STEAM_APP_ID` and `STEAM_INCLUDE_APP_ID_FILE=true` only for a local Spacewar or partner-AppID launch. A production depot must be launched through Steam and must not ship `steam_appid.txt`.

The packaged API base is `gravityWell.steamAuthApiBase` in `package.json` and must match the Steam Vite profile. Unpackaged local shell development may override it with `STEAM_AUTH_API_BASE`; only HTTPS or loopback HTTP is accepted, and packaged builds ignore that override.

## Private Windows x64 playtest

Extract the entire `GravityWellPlaytest-win32-x64.zip` into a user-writable folder.
Open `Gravity Well Private Playtest\GravityWellPlaytest.exe`. Choose **Enter → Continue
as Guest → Local → Mode: Arcade Ladder → Start Local Match**. The game keeps Arcade
progress, settings and replays in a local guest profile. Close
with Alt+F4. The profile stays under `%APPDATA%\Gravity Well Private Playtest` when
you move the unpacked game. Keep this unsigned prototype private.

Build on Windows x64 with Node 22.14+, Windows tar.exe and the cached Electron
43.1.0 Windows x64 archive. From a clean checkout at the intended commit, or a
scoped export with that commit's full SHA supplied by the exporter, run from the root.
The build replaces only `build-artifacts/windows-playtest`.

```powershell
$sha = git rev-parse HEAD
$zip = (Get-ChildItem "$env:LOCALAPPDATA/electron/Cache" -Recurse -Filter "electron-v43.1.0-win32-x64.zip" | Select-Object -First 1).FullName
npm ci --workspace @gravity-well/game-web --include-workspace-root --offline --ignore-scripts --no-audit --no-fund
npm test --prefix apps/steam-shell
npm run playtest:win --prefix apps/steam-shell -- "$zip" "$sha"
npm run playtest:check --prefix apps/steam-shell
```

The packager verifies the pinned runtime hash, preserves Electron's licences, builds
only the game entry and records the supplied SHA plus executable and ZIP hashes in
`build.json`. The SHA identifies the export by convention. This process does not
attest a clean release. The private Vite invocation ignores dotenv and inherited
VITE variables. Only this bundle sets open guest access. Its separate main process
has no Steam DLL, preload, authentication IPC, payment integration or HTTP server.
The sandboxed page at `gwplay://game/index.html` resolves root and relative URLs
from the packaged web directory. Only the entry and known asset types are served.
The renderer cannot navigate away, open windows or access remote services.

The check extracts the zip to a fresh path containing spaces and runs the packaged
executable twice, hidden and muted with software rendering. It uses a temporary
profile, changes Music from 70% to 80% through Settings, picks all five fighters,
checks the offline prompt, decodes a sample from each ending and reads the first Arcade stage HUD. Check `check.json` for both
runs. Only the diagnostics path runs the fixed UI checks. It accepts no scripts
or remote commands. The check leaves full ladder completion, manual input,
hardware graphics, audible playback and update recovery for an interactive pass.
