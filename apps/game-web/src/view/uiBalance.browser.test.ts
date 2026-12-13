import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test } from 'vitest';
import { chromium, type Browser, type Page } from 'playwright-core';
import { createServer, type ViteDevServer } from 'vite';
import type { CharacterBalanceOverrides } from '../sim/characterBalance';
import type { BalanceReplayComparison } from '../sim/balanceReplayComparison';
import type { PauseMenu } from './pauseMenu';
import type { HudController } from './hud';

declare global {
  interface Window {
    uiBalanceImport(path: string): Promise<any>;
    uiBalanceTest: {
      pause?: PauseMenu;
      hud?: HudController;
      returns: number;
      overrides: CharacterBalanceOverrides;
      gamepad?: Gamepad;
      localStarts?: { mode: string; loadout: { P1: string; P2: string } }[];
      localEdits?: number;
      actions?: string[];
      advanceSample?(): void;
      reviewed?: BalanceReplayComparison;
    };
  }
}

const executablePath = [
  process.env.PLAYWRIGHT_EXECUTABLE_PATH,
  chromium.executablePath(),
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/usr/bin/chromium',
  '/usr/bin/google-chrome',
].find((path) => path && existsSync(path));

// Real layout is needed for details visibility and controller focus traversal.
describe.skipIf(!executablePath)('UI balance browser regressions', () => {
  let server: ViteDevServer;
  let browser: Browser;
  let page: Page;
  let origin: string;
  let errors: string[];

  beforeAll(async () => {
    server = await createServer({
      configFile: false,
      root: fileURLToPath(new URL('../..', import.meta.url)),
      server: { host: '127.0.0.1', port: 0, hmr: false, watch: null },
    });
    await server.listen();
    origin = server.resolvedUrls!.local[0];
    browser = await chromium.launch({ executablePath, headless: true });
  }, 30000);

  afterAll(async () => {
    await browser?.close();
    await server?.close();
  });

  beforeEach(async () => {
    page = await browser.newPage({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
    errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.route('**/__ui_balance_test', (route) => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><html><head><link rel="stylesheet" href="/styles.css"></head><body></body></html>',
    }));
    await page.goto(`${origin}__ui_balance_test`);
    await page.evaluate(() => {
      window.uiBalanceTest = { returns: 0, overrides: {} };
      // Keep browser imports out of Vitest's server-side import transform.
      window.uiBalanceImport = new Function('path', 'return import(path)') as Window['uiBalanceImport'];
    });
  });

  afterEach(async () => {
    await page?.close();
    expect(errors).toEqual([]);
  });

  async function openPause(withReturn = true, heldConfirm = false): Promise<void> {
    await page.evaluate(async ({ withReturn, heldConfirm }) => {
      const pausePath = '/src/view/pauseMenu.ts';
      const tuningPath = '/src/sim/tuning.ts';
      const audioPath = '/src/view/audio/settings.ts';
      const { PauseMenu } = await window.uiBalanceImport(pausePath);
      const { createDefaultTuning } = await window.uiBalanceImport(tuningPath);
      const { DEFAULT_AUDIO_SETTINGS } = await window.uiBalanceImport(audioPath);
      const harness = window.uiBalanceTest;
      harness.gamepad = {
        id: 'Xbox Controller', connected: true, index: 0, axes: [0, 0],
        mapping: 'standard', timestamp: 0, vibrationActuator: null,
        buttons: Array.from({ length: 17 }, (_, index) => ({
          pressed: heldConfirm && index === 0, value: heldConfirm && index === 0 ? 1 : 0, touched: false,
        })),
      } as Gamepad;
      Object.defineProperty(navigator, 'getGamepads', { configurable: true, value: () => [harness.gamepad] });
      harness.pause = new PauseMenu({
        getTuning: createDefaultTuning,
        setTuning: () => {},
        getAudioSettings: () => ({ ...DEFAULT_AUDIO_SETTINGS }),
        setAudioSettings: () => {},
        ...(withReturn ? { onReturnToMenu: () => { harness.returns += 1; } } : {}),
      });
      harness.pause!.setPaused(true);
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
    }, { withReturn, heldConfirm });
  }

  async function pulse(button: number): Promise<void> {
    await page.evaluate(async (button) => {
      const pad = window.uiBalanceTest.gamepad!;
      const tick = () => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
      (pad.buttons as GamepadButton[])[button] = { pressed: true, value: 1, touched: true };
      await tick();
      (pad.buttons as GamepadButton[])[button] = { pressed: false, value: 0, touched: false };
      await tick();
    }, button);
  }

  test('requires confirmation, supports cancel/back, and calls the optional return hook once', async () => {
    await openPause();
    const confirmation = page.locator('.pause-return-menu');
    await page.getByText('Return to Menu', { exact: true }).click();
    expect(await page.evaluate(() => window.uiBalanceTest.returns)).toBe(0);
    await page.getByRole('button', { name: 'Keep Playing', exact: true }).click();
    expect(await confirmation.getAttribute('open')).toBeNull();
    expect(await page.evaluate(() => window.uiBalanceTest.pause!.isPaused())).toBe(true);
    await pulse(0);
    expect(await confirmation.getAttribute('open')).not.toBeNull();
    await pulse(1);
    expect(await confirmation.getAttribute('open')).toBeNull();
    await pulse(0);
    await pulse(13);
    expect(await page.locator(':focus').textContent()).toBe('Keep Playing');
    await pulse(13);
    expect(await page.locator(':focus').textContent()).toBe('Leave Match');
    await pulse(0);
    expect(await page.evaluate(() => window.uiBalanceTest.returns)).toBe(1);
    expect(await page.evaluate(() => window.uiBalanceTest.pause!.isPaused())).toBe(false);
    await page.evaluate(() => window.uiBalanceTest.pause!.setPaused(true));
    expect(await confirmation.getAttribute('open')).toBeNull();
  });

  test('ignores a held gameplay confirm and omits return when no callback is supplied', async () => {
    await openPause(false, true);
    expect(await page.evaluate(() => window.uiBalanceTest.pause!.isPaused())).toBe(true);
    expect(await page.locator('.pause-return-menu').isVisible()).toBe(false);
    await page.evaluate(async () => {
      (window.uiBalanceTest.gamepad!.buttons as GamepadButton[])[0] = { pressed: false, value: 0, touched: false };
      await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
    });
    await pulse(0);
    expect(await page.evaluate(() => window.uiBalanceTest.pause!.isPaused())).toBe(false);
  });

  test('keeps advanced rules closed and hides unavailable fighter/AI editors', async () => {
    await openPause();
    await page.locator('.pause-tabs').getByRole('button', { name: 'Balance Lab' }).click();
    const global = page.locator('.balance-advanced-section').filter({ hasText: 'Advanced global rules' });
    expect(await global.getAttribute('open')).toBeNull();
    expect(await global.locator('input').first().isVisible()).toBe(false);
    expect(await page.getByText('Advanced AI behavior', { exact: true }).isVisible()).toBe(false);
    expect(await page.getByText('Advanced fighter tuning', { exact: true }).isVisible()).toBe(false);
    await global.locator(':scope > summary').click();
    await global.locator('.balance-global-group > summary').first().click();
    expect(await global.locator('input').first().isVisible()).toBe(true);
  });

  test('refreshes HUD timing/fingerprint only from active overrides, including import and reset', async () => {
    const results = await page.evaluate(async () => {
      const hudPath = '/src/view/hud.ts';
      const balancePath = '/src/sim/characterBalance.ts';
      const simPath = '/src/sim/sim.ts';
      const { createHud } = await window.uiBalanceImport(hudPath);
      const { createCharacterBalanceConfig, sanitiseCharacterBalanceOverrides } = await window.uiBalanceImport(balancePath);
      const { createInitialState, getRenderSnapshot } = await window.uiBalanceImport(simPath);
      document.body.innerHTML = '<div id="hud">' + [
        'p1Fuel', 'p2Fuel', 'p1Breaks', 'p2Breaks', 'status', 'frameData', 'rollbackDiagnostics',
      ].map((id) => `<div id="${id}"></div>`).join('') + '</div>';
      const harness = window.uiBalanceTest;
      const hud = createHud({ getActiveCharacterBalanceOverrides: () => harness.overrides });
      const snapshot = getRenderSnapshot(createInitialState({ loadout: { P1: 'vanguard', P2: 'duelist' } }));
      hud.setTrainingFrameDataVisible(true);
      const render = () => { hud.update(snapshot); return document.querySelector('#frameData')!.textContent; };
      const original = render();
      const vanguard = createCharacterBalanceConfig('vanguard');
      vanguard.moves.launch.startupFrames = 60;
      const staged = render();
      harness.overrides = { vanguard };
      const applied = render();
      harness.overrides = sanitiseCharacterBalanceOverrides(JSON.parse(JSON.stringify(harness.overrides)));
      const imported = render();
      harness.overrides.vanguard!.moves.launch.startupFrames = 30;
      const mutated = render();
      hud.setTrainingFrameDataVisible(false);
      harness.overrides = {};
      hud.update(snapshot);
      hud.setTrainingFrameDataVisible(true);
      const reset = render();
      return { original, staged, applied, imported, mutated, reset };
    });
    expect(results.staged).toBe(results.original);
    expect(results.applied).toContain('60f startup');
    expect(results.applied).toContain('Active tuning:');
    expect(results.imported).toBe(results.applied);
    expect(results.mutated).toContain('30f startup');
    expect(results.reset).toBe(results.original);
  });

  test('captures an earlier-finishing candidate through the Balance Lab UI', async () => {
    await page.evaluate(async () => {
      const { PauseMenu } = await window.uiBalanceImport('/src/view/pauseMenu.ts');
      const { DEFAULT_AUDIO_SETTINGS } = await window.uiBalanceImport('/src/view/audio/settings.ts');
      const { createInitialState, step } = await window.uiBalanceImport('/src/sim/sim.ts');
      const { createCharacterBalanceConfig } = await window.uiBalanceImport('/src/sim/characterBalance.ts');
      const { applyBalanceScenario } = await window.uiBalanceImport('/src/sim/balanceScenarios.ts');
      const { createAiController } = await window.uiBalanceImport('/src/sim/ai.ts');
      const { tickAiControllerWithRole } = await window.uiBalanceImport('/src/sim/aiControllerRoles.ts');
      const { createMatchTelemetryTracker } = await window.uiBalanceImport('/src/sim/matchTelemetry.ts');
      const { LocalRoundReplayRecorder } = await window.uiBalanceImport('/src/sim/localRoundReplayRecorder.ts');
      const record = (startupFrames: number) => {
        const vanguard = createCharacterBalanceConfig('vanguard');
        vanguard.moves.dunk.startupFrames = startupFrames;
        const state = createInitialState({
          seed: 42, loadout: { P1: 'vanguard', P2: 'duelist' }, characterBalanceOverrides: { vanguard },
        });
        applyBalanceScenario(state, 'zero_fuel_chase');
        const recorder = new LocalRoundReplayRecorder({
          rulesetVersion: 'test-rules', simBuildHash: 'test-build', roundNumber: 1,
          seed: 42, loadout: state.loadout, fixedDt: 1 / 60,
          rules: state.rules, tuning: state.tuning, characterBalanceOverrides: state.characterBalanceOverrides,
          startingSituationId: 'zero_fuel_chase', sourceLabel: 'Finish reliability',
        });
        const telemetry = createMatchTelemetryTracker(state);
        let controller = createAiController({ seed: 42, profileId: 'veteran' });
        for (let frame = 0; frame < 1800 && !state.winner; frame += 1) {
          const tick = tickAiControllerWithRole(state, 'P1', controller, 'adaptive');
          controller = tick.next;
          const input = { p1: tick.input, p2: tickAiControllerWithRole(state, 'P2', controller, 'passive').input };
          step(state, input, 1 / 60);
          recorder.recordFrame(input, state);
          telemetry.recordFrame(input, state, 1 / 60);
        }
        return { state, replay: recorder.buildPayload(), telemetry: telemetry.toSummary() };
      };
      // Adaptive decisions can reverse which startup setting finishes first, and a slow dunk
      // can let the target recover and the round run out. This UI regression needs a terminal
      // baseline and a shorter terminal candidate, so take the longest and shortest finishes.
      const finished = [1, 24, 36, 60].map(record)
        .filter((sample) => sample.state.winner)
        .sort((a, b) => b.replay.inputTimeline.length - a.replay.inputTimeline.length);
      const samples = [finished[0], finished[finished.length - 1]];
      if (finished.length < 2
        || samples[0].replay.inputTimeline.length <= samples[1].replay.inputTimeline.length) {
        throw new Error('Expected two completed recordings with distinct lengths.');
      }
      let sampleIndex = 0;
      const harness = window.uiBalanceTest;
      harness.advanceSample = () => { sampleIndex += 1; };
      harness.pause = new PauseMenu({
        getTuning: () => samples[sampleIndex].state.tuning,
        setTuning: () => {},
        getAudioSettings: () => ({ ...DEFAULT_AUDIO_SETTINGS }),
        setAudioSettings: () => {},
        getCharacterBalanceOverrides: () => samples[sampleIndex].state.characterBalanceOverrides,
        getActiveCharacterBalanceOverrides: () => samples[sampleIndex].state.characterBalanceOverrides,
        getBalanceLoadout: () => samples[sampleIndex].state.loadout,
        setCharacterBalanceOverrides: () => {},
        getBalanceSampleSequence: () => sampleIndex,
        getBalanceTelemetry: () => samples[sampleIndex].telemetry,
        getAiRoundReplay: () => samples[sampleIndex].replay,
        onReviewAiReplayComparison: (comparison: BalanceReplayComparison) => { harness.reviewed = comparison; },
      });
      harness.pause!.openBalanceLab();
    });
    await page.getByRole('button', { name: 'Capture Run As Baseline', exact: true }).click();
    expect(await page.locator('[data-ai-behavior-key="finishPursuitReachScale"]').count()).toBe(0);
    expect(await page.locator('.balance-ai-editor').textContent()).toContain('preserved in imports but has no effect');
    await page.evaluate(() => {
      window.uiBalanceTest.advanceSample!();
      window.uiBalanceTest.pause!.openBalanceLab();
    });
    await page.getByRole('button', { name: 'Compare Incident A/B', exact: true }).click();
    const comparison = await page.evaluate(() => window.uiBalanceTest.reviewed);
    expect(comparison?.candidate).not.toBeNull();
    expect(comparison!.candidate!.payload.inputTimeline.length).toBeLessThan(comparison!.baseline.payload.inputTimeline.length);
    expect(await page.getByText(/Common interval: F0/).textContent()).toContain('Finish delta (candidate - baseline): -');
  }, 20000);

  test('the offline menu offers device replays without online actions', async () => {
    await page.evaluate(async () => {
      const { StartMenu } = await window.uiBalanceImport('/src/view/startMenu.ts');
      new StartMenu({
        onlineMenuEnabled: false, enabledModes: ['endless'], onStartMode() {}, onReturnHome() {}, onPlayAgain() {},
        onLocalRound: async () => ({ headline: 'No local round saved', detail: 'Play a round.' }),
      }).showHome();
    });
    const button = (name: string) => page.getByRole('button', { name, exact: true });
    await button('Enter').click();
    await button('Continue as Guest').click();
    expect(await button('Rankings').count()).toBe(0);
    await button('Replays').click();
    expect(await button('Refresh Online Archive').count()).toBe(0);
    expect(await button('Open Latest Online Replay').count()).toBe(0);
    expect(await button('Review Last Local Round').isVisible()).toBe(true);
    expect(await button('Sample Match · Vigil vs The Hollow').isVisible()).toBe(true);
  });

  test('replay controls ignore held confirm and expose details without covering the fight on entry', async () => {
    await page.evaluate(async () => {
      const { ReplayViewer } = await window.uiBalanceImport('/src/view/replayViewer.ts');
      const { reviewSample } = await window.uiBalanceImport('/src/view/localReplay.ts');
      const { ControllerNavigationRepeater, resolveControllerNavigationSample } =
        await window.uiBalanceImport('/src/view/controllerUi/navigation.ts');
      const repeater = new ControllerNavigationRepeater();
      const h = window.uiBalanceTest;
      h.gamepad = {
        id: 'Xbox Controller', connected: true, index: 0, axes: [0, 0], mapping: 'standard', timestamp: 0,
        vibrationActuator: null, buttons: Array.from({ length: 17 }, (_, i) => ({
          pressed: i === 0, value: i === 0 ? 1 : 0, touched: false,
        })),
      } as Gamepad;
      const actions: string[] = [];
      const viewer = new ReplayViewer({
        getGamepad: () => h.gamepad,
        readActions: (pad, now) => repeater.poll(resolveControllerNavigationSample(pad, 'xbox'), now),
        onTogglePause: () => actions.push('toggle'), onStep: (delta) => actions.push('step ' + delta),
        onAdjustSpeed: (delta) => actions.push('speed ' + delta),
        onExit: () => { actions.push('exit'); viewer.hide(); },
      });
      await reviewSample((data, label) => viewer.show(data, label));
      h.actions = actions;
    });
    await page.getByRole('button', { name: 'Details [↑]', exact: true }).waitFor();
    const body = page.locator('.replay-viewer-body');
    expect(await body.isVisible()).toBe(false);
    await pulse(0); // Release the button held on entry.
    await pulse(0);
    await pulse(15);
    await pulse(4);
    await pulse(12);
    expect(await body.isVisible()).toBe(true);
    await pulse(13);
    expect(await body.isVisible()).toBe(false);
    await pulse(1);
    expect(await page.evaluate(() => window.uiBalanceTest.actions)).toEqual(['toggle', 'step 1', 'speed -1', 'exit']);
    expect(await page.locator('.replay-viewer').isVisible()).toBe(false);
  }, 20000);

  test('Local portrait picks share the menu cursor and preserve sparring picks across Arcade', async () => {
    await page.evaluate(async () => {
      const { StartMenu } = await window.uiBalanceImport('/src/view/startMenu.ts');
      const harness = window.uiBalanceTest;
      harness.localStarts = [];
      harness.localEdits = 0;
      harness.gamepad = {
        id: 'Local pad', connected: true, index: 0, axes: [0, 0], mapping: 'standard', timestamp: 0, vibrationActuator: null,
        buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0, touched: false })),
      } as Gamepad;
      let held = false;
      const menu = new StartMenu({
        initialMode: 'endless', enabledModes: ['endless', 'arcade'],
        initialLoadout: { P1: 'vanguard', P2: 'duelist' },
        getMenuGamepad: () => harness.gamepad,
        getMenuGamepadActions: (pad: Gamepad) => {
          const pressed = pad.buttons[5].pressed;
          const actions = pressed && !held ? ['page_next'] : [];
          held = pressed;
          return actions;
        },
        onLocalSetupEdit: () => { harness.localEdits!++; },
        onStartMode: (mode: string, loadout: { P1: string; P2: string }) => harness.localStarts!.push({ mode, loadout }),
        onReturnHome: () => {}, onPlayAgain: () => {},
      });
      menu.setFighterPreferences('3d', 5);
      menu.showHome();
    });
    const button = (name: string) => page.getByRole('button', { name, exact: true });
    await button('Enter').click();
    await button('Continue as Guest').click();
    await button('Local').click();
    const bell = page.locator('.local-faces [data-fighter="bell"]');
    await bell.waitFor();
    expect(await page.evaluate(() => window.uiBalanceTest.localEdits)).toBe(0);
    await bell.click();
    await button('Choose fighter for P2').click();
    expect(await page.evaluate(() => window.uiBalanceTest.localEdits)).toBe(1);
    await bell.focus();
    await page.keyboard.press('Enter');
    expect(await bell.locator('b:visible').allTextContents()).toEqual(['P1', 'P2']);
    expect(await page.locator('.local-colours').textContent()).toMatch(/Mirror match.*P1 · Alt 6.*P2 · Carillon/);
    expect(await page.locator('.start-local-panel :focus').textContent()).toContain('P2: Carillon');
    await pulse(5);
    expect(await page.locator('.start-local-panel :focus').textContent()).toContain('P2: Vigil');
    await page.keyboard.press('ArrowLeft');
    expect(await bell.locator('b:visible').count()).toBe(2);

    const mode = page.getByRole('button', { name: /^Mode:/ });
    await mode.click();
    expect(await button('Choose fighter for P2').isDisabled()).toBe(true);
    expect(await button('P2: Ladder-controlled opponents').isDisabled()).toBe(true);
    expect(await bell.locator('b:visible').allTextContents()).toEqual(['P1']);
    await page.locator('.local-faces [data-fighter="void_seer"]').click();
    await page.keyboard.press('ArrowDown');
    expect(await page.locator('.start-local-panel :focus').textContent()).toBe('Start Local Match');
    await mode.click();
    expect(await bell.locator('b:visible').allTextContents()).toEqual(['P2']);
    await pulse(9);
    expect(await page.evaluate(() => window.uiBalanceTest.localStarts)).toEqual([
      { mode: 'endless', loadout: { P1: 'void_seer', P2: 'bell' } },
    ]);
    await page.keyboard.press('Escape');
    expect(await button('Local').isVisible()).toBe(true);
  }, 20000);

  test.each(['endless', 'best_of_3', 'training', 'balance_sparring', 'cpu_vs_cpu', 'arcade']) (
    'shows only relevant arcade controls in %s and keeps Start/Back on screen', async (mode) => {
      await page.evaluate(async (mode) => {
        const path = '/src/view/startMenu.ts';
        const { StartMenu } = await window.uiBalanceImport(path);
        const menu = new StartMenu({
          initialMode: mode, enabledModes: [mode], onStartMode: () => {}, onReturnHome: () => {}, onPlayAgain: () => {},
        });
        menu.showHome();
      }, mode);
      await page.getByRole('button', { name: 'Enter', exact: true }).click();
      await page.getByRole('button', { name: 'Continue as Guest', exact: true }).click();
      await page.getByRole('button', { name: 'Local', exact: true }).click();
      // Option lists stay hidden in every mode; the selectors show their value with chevrons.
      const arcadeControls = page.locator('[data-arcade-only]:not(.start-option-list)');
      expect(await arcadeControls.count()).toBe(4);
      for (const element of await arcadeControls.all()) {
        expect(await element.isVisible()).toBe(mode === 'arcade');
      }
      await page.keyboard.press('ArrowDown');
      await page.keyboard.press('ArrowDown');
      const selected = await page.locator('.start-local-panel .start-menu-row.active').textContent();
      expect(selected).toContain(mode === 'arcade' ? 'Continues' : 'P1');
      const faces = page.locator('.local-faces img');
      await faces.first().waitFor();
      expect(await faces.count()).toBe(5);
      await faces.evaluateAll((images) => Promise.all(images.map((image) => (image as HTMLImageElement).decode())));
      for (const viewport of [{ width: 1440, height: 900 }, { width: 1280, height: 720 }, { width: 390, height: 700 }]) {
        await page.setViewportSize(viewport);
        const strip = page.locator('.local-faces');
        expect(await strip.evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);
        for (const face of await faces.all()) {
          const box = await face.boundingBox();
          expect(box!.x).toBeGreaterThanOrEqual(0);
          expect(box!.x + box!.width).toBeLessThanOrEqual(viewport.width);
        }
        for (const action of await page.locator('.start-local-actions button').all()) {
          const box = await action.boundingBox();
          expect(box).not.toBeNull();
          expect(box!.y).toBeGreaterThanOrEqual(0);
          expect(box!.y + box!.height).toBeLessThanOrEqual(viewport.height);
        }
      }
    }, 20000,
  );
});
