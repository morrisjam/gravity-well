# Tripline rehearsal

Run `npm run dev --workspace @gravity-well/game-web` from the repository root and open `/lacuna-preview.html` on the printed local origin. The first gameplay input starts the clock. Enter resets, Space pauses, and number keys 1–5 reset into a drill. A click or keypress enables the double click on arming.

1. Tap **R** (Xbox X, PlayStation Square) at spawn. Watch the brackets close. A white bar catches ordinary boost. Wait for **P2 · Caught**, then press **F + T** to launch. A launch before the catch counts as early.
2. Press **2**, tap **R** again and watch the pilot release boost, coast through and attempt a parry. Repeat both with **Empty P2**. The default kits allow ordinary boost on empty. The first drill gives you a predictable target for the follow-up. Both drills then hand off to Cadet AI. In a fight, the catch locks ordinary boost for 12 frames. The pilot can still attack and parry.
3. Press **3** for free sparring. Try The Hollow and Carillon. Track how often both pilots wait for expiry.
4. Press **4** for local play with a second pad or the displayed P2 keys. Select the same pilot for mirrors. P1 has cyan single notches, P2 pink double notches. Try super through the bar with **G + direction**.
5. Press **5**, hold **F** and immediately tap **Y** to intercept the empty, launched pilot. Special is locked during the chase.

The name lives in `lab.ts`. The prototype borrows Vigil’s rig, palette and base moves, with simple shoulder bars that follow the hover pose. The mirror bot plants periodically. It has no trap awareness. The preview uses the default 60 Hz sim and its own snapshot and hash for replaying frame inputs. Neither AI decisions nor UI state are part of those snapshots.

The movement probe relies on the current sim writing position x then y before boundary handling. It samples the sweep there and applies catches after the step, so a same-frame separation impulse can also be quartered. Revisit this with an explicit integration hook before any production work.

Run `npm test --workspace @gravity-well/game-web -- src/dev/tripline/lab.test.ts --maxWorkers=1` for the focused tests.
