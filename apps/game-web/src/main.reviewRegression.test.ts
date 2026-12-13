import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import ts from 'typescript';
import { afterEach, describe, expect, test, vi } from 'vitest';
import { createPlatformServices, PLATFORM_PERSISTENCE_KEYS } from './platform';
import {
  areArcadeRunHistoriesEqual, createEmptyArcadeRunHistory, mergeArcadeRunHistories,
  sanitiseArcadeRunHistory, type ArcadeRunHistory,
} from './sim/arcadeHistory';

const source = readFileSync(new URL('./main.ts', import.meta.url), 'utf8');
const parsed = ts.createSourceFile('main.ts', source, ts.ScriptTarget.Latest, true);

// Execute the real composition-root functions with fake platform boundaries, not a renderer/DOM.
function loadFunctions(names: string[], globals: Record<string, any>) {
  const declarations = parsed.statements.filter((node) => ts.isFunctionDeclaration(node) && names.includes(node.name?.text ?? ''));
  expect(declarations).toHaveLength(names.length);
  const code = ts.transpileModule(declarations.map((node) => node.getText(parsed)).join('\n'), {
    compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.None },
  }).outputText;
  runInNewContext(code, globals);
  return globals;
}

function history(id: string): ArcadeRunHistory {
  return sanitiseArcadeRunHistory({ entries: [{
    id, completedAt: '2026-09-05T00:00:00Z', playerCharacterId: 'vanguard', aiDifficulty: 'cadet',
    outcome: 'completed', completionSeconds: 100, stagesCleared: 4, totalStages: 4, continuesUsed: 0, retriesUsed: 0,
  }] });
}

function persistenceFixture() {
  const stored = new Map<string, ArcadeRunHistory>([['A', history('run-A')], ['B', history('run-B')]]);
  const globals: Record<string, any> = {
    scopedPersistenceUserId: 'local:web', scopedPersistenceGeneration: 0, scopedPersistenceReady: false,
    sessionAccountId: null, arcadeHistory: history('guest-run'), profileSettingsCache: {},
    setupRevision: 0, appPhase: 'home',
    scopedSettingsWriteQueue: Promise.resolve(), scopedArcadeHistoryWriteQueue: Promise.resolve(),
    scopedSettingsRevisions: new Map(), scopedArcadeHistoryRevisions: new Map(),
    PLATFORM_PERSISTENCE_KEYS: { settings: 'settings', arcadeHistory: 'history' },
    SETTINGS_STORAGE_KEY: 'legacy-settings', ARCADE_HISTORY_STORAGE_KEY: 'legacy-history',
    MAX_ARCADE_HISTORY_ENTRIES: 100,
    createEmptyArcadeRunHistory, sanitiseArcadeRunHistory, mergeArcadeRunHistories, areArcadeRunHistoriesEqual,
    coerceStoredSettings: (value: unknown) => value, createDefaultSettings: () => ({ mode: 'endless' }),
    applyLoadedProfileSettings: vi.fn(), applyArcadeHistoryView: vi.fn(),
    asRecord: (value: unknown) => value,
    buildHistorySyncProfileSettingsPayload: (settings: object, arcadeHistory: ArcadeRunHistory) => ({ ...settings, arcadeHistory }),
    runtimeConfig: { features: { debugToolsEnabled: false } },
    platform: {
      kind: 'web', lifecycleHooks: { userChanged: vi.fn() },
      persistence: {
        read: vi.fn(async (key: string, { userId }: { userId: string }) => (
          key === 'history' && stored.has(userId)
            ? { ok: true, value: stored.get(userId), metadata: { revision: userId } }
            : { ok: false }
        )),
        write: vi.fn(async (key: string, value: ArcadeRunHistory, { userId }: { userId: string }) => {
          if (key === 'history') stored.set(userId, value);
          return { ok: true, metadata: { revision: `${userId}-saved` } };
        }),
        writeJson: vi.fn(() => ({ ok: true })),
      },
      profile: { saveProfile: vi.fn(async (accountId: string, profile: object) => ({ accountId, ...profile })) },
    },
  };
  loadFunctions([
    'resolveScopedPersistenceUserId', 'hydrateScopedPersistence', 'persistArcadeHistory',
    'queueScopedArcadeHistoryWrite', 'ensureScopedRevision', 'writeScopedValue', 'syncArcadeHistoryWithProfile',
  ], globals);
  const switchTo = async (account: string | null) => {
    globals.sessionAccountId = account;
    await globals.hydrateScopedPersistence(account);
    await globals.scopedArcadeHistoryWriteQueue;
  };
  return { globals, stored, switchTo };
}

describe('account-scoped arcade history integration', () => {
  test('switches A to B to A without guest or cross-account history migration', async () => {
    const { globals: g, stored, switchTo } = persistenceFixture();
    for (const account of ['A', 'B', 'A']) {
      await switchTo(account);
      expect(g.arcadeHistory.entries.map((entry) => entry.id)).toEqual([`run-${account}`]);
    }
    expect(stored.get('B')?.entries.map((entry) => entry.id)).toEqual(['run-B']);
    expect(g.platform.persistence.writeJson).not.toHaveBeenCalled();
    for (const [, options] of g.platform.persistence.read.mock.calls) expect(options.legacySources).toEqual([]);
  });

  test('a missing destination starts empty and settings reset before asynchronous reads', async () => {
    const { globals: g, switchTo } = persistenceFixture();
    await switchTo('A');
    g.profileSettingsCache = { arcadeHistory: history('run-A') };
    const switching = switchTo('new-account');
    expect(g.arcadeHistory.entries).toEqual([]);
    expect(g.profileSettingsCache).toEqual({});
    // The reset is applied without saving: saving it would overwrite the destination's stored
    // settings before they are read back, as it did for every guest on reload.
    expect(g.applyLoadedProfileSettings).toHaveBeenLastCalledWith({ mode: 'endless' }, false);
    await switching;
    expect(g.arcadeHistory.entries).toEqual([]);
  });

  test('late account reads cannot overwrite the destination account', async () => {
    const { globals: g, switchTo } = persistenceFixture();
    const read = g.platform.persistence.read.getMockImplementation();
    let finishA!: () => void;
    const wait = new Promise<void>((resolve) => { finishA = resolve; });
    g.platform.persistence.read.mockImplementation(async (key, options) => {
      if (options.userId === 'A') await wait;
      return read(key, options);
    });
    const switchingA = switchTo('A');
    await vi.waitFor(() => expect(g.platform.persistence.read).toHaveBeenCalled());
    await switchTo('B');
    finishA();
    await switchingA;
    expect(g.arcadeHistory.entries.map((entry) => entry.id)).toEqual(['run-B']);
  });

  test('pending writes stay with the originating account and finish before rehydration', async () => {
    const { globals: g, stored, switchTo } = persistenceFixture();
    await switchTo('A');
    g.arcadeHistory = history('new-A');
    g.persistArcadeHistory();
    await switchTo('B');
    expect(stored.get('A')?.entries.map((entry) => entry.id)).toEqual(['new-A']);
    expect(g.arcadeHistory.entries.map((entry) => entry.id)).toEqual(['run-B']);
    await switchTo('A');
    expect(g.arcadeHistory.entries.map((entry) => entry.id)).toEqual(['new-A']);
  });

  test('same-account hydration preserves unsynced progress and guest legacy reads stay guest-only', async () => {
    const { globals: g, switchTo } = persistenceFixture();
    await switchTo('A');
    g.arcadeHistory = history('unsynced-A');
    await switchTo('A');
    expect(new Set(g.arcadeHistory.entries.map((entry) => entry.id))).toEqual(new Set(['unsynced-A', 'run-A']));
    await switchTo(null);
    expect(g.platform.persistence.read).toHaveBeenLastCalledWith('history', {
      userId: 'local:web', legacySources: [{ key: 'legacy-history' }],
    });
    expect(g.arcadeHistory.entries).toEqual([]);
  });

  test('web sign-out restores the guest and ignores a delayed startup session', async () => {
    const { globals: g, switchTo, stored } = persistenceFixture();
    stored.set('guest', history('guest-only'));
    let finishStartup!: (session: unknown) => void;
    g.platform.auth = {
      getSession: () => new Promise(resolve => { finishStartup = resolve; }),
      signIn: vi.fn(), signUp: vi.fn(),
      signOut: async () => ({ accountId: 'guest', isAuthenticated: false, displayName: 'Guest' }),
    };
    g.platform.profile.getProfile = vi.fn(async () => ({
      accountId: 'guest', source: 'remote', settings: { mode: 'training', arcadeHistory: history('guest-only') },
    }));
    g.rankedQueueClient = { cancel: vi.fn() };
    g.startMenu = { setAccountSummary: vi.fn(), setAuthState: vi.fn() };
    g.refreshEntitlementGate = vi.fn();
    loadFunctions(['bootstrapPlatformProfile', 'openWebAuthFlow', 'restoreSessionProfile', 'formatAccountSummary'], g);
    await switchTo('A');
    const startup = g.bootstrapPlatformProfile();
    await g.openWebAuthFlow('signout');
    finishStartup({ accountId: 'A', isAuthenticated: true });
    await startup;
    expect(g.sessionAccountId).toBe('guest');
    expect(g.startMenu.setAuthState).toHaveBeenLastCalledWith(false);
    expect(g.arcadeHistory.entries.map(entry => entry.id)).toEqual(['guest-only']);
    expect(g.applyLoadedProfileSettings).toHaveBeenLastCalledWith(expect.objectContaining({ mode: 'training' }));
    expect(g.platform.profile.getProfile).toHaveBeenCalledOnce();
  });

  test('a suspend flush without edits still allows a delayed first profile to load', async () => {
    const { globals: g, switchTo } = persistenceFixture();
    await switchTo('first-login');
    let finish!: (value: unknown) => void;
    g.platform.profile.getProfile = () => new Promise(resolve => { finish = resolve; });
    Object.assign(g, {
      lesson: null, selectedMode: 'endless', selectedLoadout: {}, selectedAiDifficulty: 'cadet',
      selectedMenuThemeId: 'default', selectedStageAtmosphereId: 'default', selectedArcadeSettings: {},
      audioSettings: {}, STAGE_DEFAULT_REVISION: 1, queueScopedSettingsWrite: vi.fn(),
    });
    loadFunctions(['restoreSessionProfile', 'persistSettings'], g);
    const pending = g.restoreSessionProfile({ accountId: 'first-login' }, g.scopedPersistenceGeneration, false, g.setupRevision);
    g.persistSettings();
    finish({ accountId: 'first-login', source: 'remote', settings: { mode: 'arcade' } });
    await pending;
    expect(g.applyLoadedProfileSettings).toHaveBeenLastCalledWith({ mode: 'arcade' });
  });

  test.each(['playing', 'picker', 'returned home'])('a late profile cannot replace Arcade setup while %s', async (phase) => {
    const { globals: g, switchTo } = persistenceFixture();
    await switchTo('A');
    g.applyLoadedProfileSettings.mockClear();
    let finish!: (value: unknown) => void;
    g.platform.profile.getProfile = () => new Promise(resolve => { finish = resolve; });
    g.buildFullProfileSettingsPayload = (base, arcadeHistory) => ({ ...base, mode: 'arcade', arcadeHistory });
    loadFunctions(['restoreSessionProfile'], g);
    const pending = g.restoreSessionProfile({ accountId: 'A' }, g.scopedPersistenceGeneration, true, g.setupRevision);
    if (phase === 'playing') g.appPhase = 'playing';
    else g.setupRevision++;
    finish({ accountId: 'A', source: 'remote', settings: { mode: 'endless', arcadeHistory: history('server') } });
    await pending;
    expect(g.applyLoadedProfileSettings).not.toHaveBeenCalled();
    expect(g.arcadeHistory.entries.map(entry => entry.id).sort()).toEqual(['run-A', 'server']);
    expect(g.platform.profile.saveProfile).toHaveBeenCalledWith('A', {
      settings: expect.objectContaining({ mode: 'arcade' }),
    });
  });

  test('late profile saves cannot restore old account history or settings', async () => {
    const { globals: g, switchTo } = persistenceFixture();
    await switchTo('A');
    let finishSave!: (value: unknown) => void;
    g.platform.profile.saveProfile.mockReturnValueOnce(new Promise((resolve) => { finishSave = resolve; }));
    const saving = g.syncArcadeHistoryWithProfile('A', {});
    await switchTo('B');
    finishSave({ accountId: 'A', settings: { arcadeHistory: history('server-A') } });
    await saving;
    await g.syncArcadeHistoryWithProfile('A', { arcadeHistory: history('stale-A') });
    expect(g.arcadeHistory.entries.map((entry) => entry.id)).toEqual(['run-B']);
    expect(g.profileSettingsCache).toEqual({});
  });
});

describe('Steam renderer saves through the composition root', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  function renderer() {
    const disk = new Map<string, string>();
    const storage = {
      get length() { return disk.size; },
      key: (index: number) => [...disk.keys()][index] ?? null,
      getItem: (key: string) => disk.get(key) ?? null,
      setItem: (key: string, value: string) => { disk.set(key, value); },
      removeItem: (key: string) => { disk.delete(key); },
    };
    vi.stubEnv('VITE_PLATFORM', 'steam');
    vi.stubGlobal('window', Object.assign(new EventTarget(), { localStorage: storage }));
    return storage;
  }

  async function launch(accountId: string | null) {
    const platform = createPlatformServices();
    expect(platform.kind).toBe('steam');
    // Inject the session boundary only. No bridge requests, accounts or network calls.
    platform.auth.getSession = async () => ({ accountId, isAuthenticated: !!accountId, displayName: null });
    const { globals: g } = persistenceFixture();
    Object.assign(g, {
      platform, PLATFORM_PERSISTENCE_KEYS, scopedPersistenceUserId: 'local:steam',
      arcadeHistory: createEmptyArcadeRunHistory(),
      startMenu: { setAuthState: vi.fn(), setAccountSummary: vi.fn() },
      refreshEntitlementGate: vi.fn(), lesson: null, selectedMode: 'endless',
      selectedLoadout: {}, selectedAiDifficulty: 'cadet', selectedMenuThemeId: 'default',
      selectedStageAtmosphereId: 'default', selectedArcadeSettings: {}, audioSettings: {},
      STAGE_DEFAULT_REVISION: 1,
      coerceStoredSettings: (settings) => settings?.mode ? settings : null,
      applyLoadedProfileSettings: (settings, persist = true) => {
        g.selectedMode = settings.mode;
        g.audioSettings = settings.audio ?? {};
        if (persist) g.persistSettings();
      },
    });
    loadFunctions([
      'bootstrapPlatformProfile', 'restoreSessionProfile', 'formatAccountSummary',
      'persistSettings', 'queueScopedSettingsWrite',
    ], g);
    await g.bootstrapPlatformProfile();
    await Promise.all([g.scopedSettingsWriteQueue, g.scopedArcadeHistoryWriteQueue]);
    return g;
  }

  test('relaunch restores newer scoped volume and Arcade runs only for their owner', async () => {
    renderer();
    const a = await launch('A');
    await a.platform.profile.saveProfile('A', {
      displayName: 'Pilot', settings: { mode: 'training', audio: { masterVolume: 0.9 }, arcadeHistory: history('old') },
    });
    a.audioSettings = { masterVolume: 0.2 };
    a.persistSettings();
    a.arcadeHistory = history('recent');
    a.persistArcadeHistory();
    await Promise.all([a.scopedSettingsWriteQueue, a.scopedArcadeHistoryWriteQueue]);
    a.platform.dispose();

    for (const id of ['B', null]) {
      const other = await launch(id);
      expect(other.audioSettings).toEqual({});
      expect(other.arcadeHistory.entries).toEqual([]);
      other.audioSettings = { masterVolume: 0.6 };
      other.persistSettings();
      other.arcadeHistory = history('other');
      other.persistArcadeHistory();
      await Promise.all([other.scopedSettingsWriteQueue, other.scopedArcadeHistoryWriteQueue]);
      other.platform.dispose();
    }

    const restored = await launch('A');
    expect(restored.startMenu.setAccountSummary).toHaveBeenLastCalledWith('Signed in: Pilot');
    expect(restored.audioSettings).toEqual({ masterVolume: 0.2 });
    expect(restored.selectedMode).toBe('endless');
    expect(restored.arcadeHistory.entries.map(entry => entry.id).sort()).toEqual(['old', 'recent']);
    restored.platform.dispose();

    const afterSync = await launch('A');
    expect(afterSync.startMenu.setAccountSummary).toHaveBeenLastCalledWith('Signed in: Pilot');
    expect(afterSync.audioSettings).toEqual({ masterVolume: 0.2 });
    afterSync.platform.dispose();
  });

  test('denied storage leaves startup usable and reports checked save failures', async () => {
    renderer();
    Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('blocked', 'SecurityError'); } });
    const g = await launch('A');
    expect(g.scopedPersistenceReady).toBe(false);
    expect(g.startMenu.setAuthState).toHaveBeenCalledWith(true);
    expect(g.arcadeHistory.entries).toEqual([]);
    await expect(g.platform.persistence.write('settings', {}, { userId: 'A' })).resolves.toMatchObject({
      ok: false, error: { code: 'storage_unavailable' },
    });
    await expect(g.platform.profile.saveProfile('A', { settings: {} })).rejects.toThrow();
    g.platform.dispose();
  });

  test('quota failure preserves the last complete save on restart', async () => {
    const storage = renderer();
    const g = await launch('A');
    const options = { userId: 'A' };
    const saved = await g.platform.persistence.write('settings', { mode: 'training' }, options);
    expect(saved.ok).toBe(true);
    storage.setItem = () => { throw new DOMException('full', 'QuotaExceededError'); };
    await expect(g.platform.persistence.write('settings', { mode: 'arcade' }, options)).resolves.toMatchObject({
      ok: false, status: 'quota_exceeded',
    });
    g.platform.dispose();
    const restored = await launch('A');
    expect(restored.selectedMode).toBe('training');
    restored.platform.dispose();
  });
});

describe('composition-root lifecycle wiring', () => {
  test('queue implementation and online status formatters have no static main import', () => {
    const staticImports = parsed.statements.filter(ts.isImportDeclaration)
      .map((node) => (node.moduleSpecifier as ts.StringLiteral).text);
    expect(staticImports).not.toContain('./net/rankedQueueClient');
    expect(staticImports).not.toContain('./net/onlineMenuState');
    expect(staticImports).toContain('./net/lazyRankedQueueClient');
  });

  test('explicit deferred chunks take precedence over the broad initial net chunk', () => {
    const config = ts.createSourceFile('vite.config.ts', readFileSync(new URL('../vite.config.ts', import.meta.url), 'utf8'), ts.ScriptTarget.Latest, true);
    let chunkMethod: ts.MethodDeclaration | undefined;
    function visit(node: ts.Node): void {
      if (ts.isMethodDeclaration(node) && node.name.getText(config) === 'manualChunks') chunkMethod = node;
      ts.forEachChild(node, visit);
    }
    visit(config);
    expect(chunkMethod).toBeDefined();
    const code = ts.transpileModule(`function ${chunkMethod!.getText(config)}`, {
      compilerOptions: { target: ts.ScriptTarget.ES2020 },
    }).outputText;
    const g: Record<string, any> = {};
    runInNewContext(code, g);
    expect(g.manualChunks('C:\\project\\src\\net\\rankedQueueClient.ts')).toBe('rankedQueueClient');
    expect(g.manualChunks('/project/src/net/onlineMenuState.ts')).toBe('onlineMenuState');
    expect(g.manualChunks('/project/src/net/lazyRankedQueueClient.ts')).toBe('onlineRuntime');
    expect(g.manualChunks('/project/src/net/onlineInputPump.ts')).toBe('onlineRuntime');
  });

  test.each(['endless', 'training', 'arcade'])('starting %s leaves the home queue before switching modes', (mode) => {
    const calls: string[] = [];
    const g = loadFunctions(['beginUserInitiatedMode', 'leaveActiveOnlineSessionBeforeTeardown'], {
      startupMenuGuardArmed: true, onlineMatchContext: null,
      rankedQueueClient: { cancel: vi.fn(async () => { calls.push('cancel'); }) },
      clearOnlineBootstrapState: vi.fn(), clearOnlineMatchContext: vi.fn(),
      beginMode: vi.fn(() => { calls.push('begin'); }), console,
    });
    g.beginUserInitiatedMode(mode);
    expect(calls).toEqual(['cancel', 'begin']);
    expect(g.rankedQueueClient.cancel).toHaveBeenCalledWith(true);
  });

  test('menu exit preserves completed match settlement but cancels unfinished sessions', () => {
    const cancel = vi.fn(async () => {});
    const g = loadFunctions(['leaveActiveOnlineSessionBeforeTeardown'], {
      onlineMatchContext: { finalOutcome: 'win', sessionCompletionStatus: 'completing' },
      rankedQueueClient: { cancel }, console,
    });
    g.leaveActiveOnlineSessionBeforeTeardown();
    expect(cancel).toHaveBeenLastCalledWith(false);
    g.onlineMatchContext = { finalOutcome: null, sessionCompletionStatus: 'pending' };
    g.leaveActiveOnlineSessionBeforeTeardown();
    expect(cancel).toHaveBeenLastCalledWith(true);
  });

  test('HUD callback resolves current overrides and pause callback returns home', () => {
    const callbacks: Record<string, any> = {};
    const callbackDeclarations: string[] = [];
    for (const node of parsed.statements) {
      if (!ts.isVariableStatement(node)) continue;
      for (const declaration of node.declarationList.declarations) {
        if (!['hud', 'pauseMenu'].includes(declaration.name.getText(parsed))) continue;
        const call = declaration.initializer as ts.CallExpression;
        const options = call.arguments[0] as ts.ObjectLiteralExpression;
        const callbackName = declaration.name.getText(parsed) === 'hud'
          ? 'getActiveCharacterBalanceOverrides' : 'onReturnToMenu';
        const properties = options.properties.filter((property) => (
          property.name?.getText(parsed) === callbackName
        ));
        expect(properties).toHaveLength(1);
        callbackDeclarations.push(`${call.expression.getText(parsed)}({${properties[0].getText(parsed)}});`);
      }
    }
    expect(callbackDeclarations).toHaveLength(2);
    const code = ts.transpileModule(callbackDeclarations.join('\n'), {
      compilerOptions: { target: ts.ScriptTarget.ES2020, module: ts.ModuleKind.None },
    }).outputText;
    const g = {
      state: { characterBalanceOverrides: { vanguard: { launch: { startupFrames: 60 } } } },
      createHud: (options) => { callbacks.hud = options; },
      createLazyPauseMenu: (options) => { callbacks.pause = options; },
      returnToHome: vi.fn(),
    };
    runInNewContext(code, g);
    expect(callbacks.hud.getActiveCharacterBalanceOverrides()).toBe(g.state.characterBalanceOverrides);
    g.state.characterBalanceOverrides = { vanguard: { launch: { startupFrames: 7 } } };
    expect(callbacks.hud.getActiveCharacterBalanceOverrides()).toBe(g.state.characterBalanceOverrides);
    callbacks.pause.onReturnToMenu();
    expect(g.returnToHome).toHaveBeenCalledTimes(1);
  });
});
