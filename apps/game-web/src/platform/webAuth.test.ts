import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { createMemoryStorage } from './memoryStorage';

const guestId = '11111111-1111-4111-8111-111111111111';
const otherId = '22222222-2222-4222-8222-222222222222';
const credentials = { email: 'fixture@example.invalid', password: 'fixture' };
const api = 'https://fixture.invalid';
const guestKey = 'gravity_well.guest_account_id';
const tokenKey = 'gravity_well.guest_access_token';
const expiryKey = 'gravity_well.guest_access_token_expires_at';
const fetchMock = vi.fn<typeof fetch>();
let createWebPlatformServices: typeof import('./web').createWebPlatformServices;

function guest(id: string) {
  return { id, accessToken: 'anonymous', accessTokenExpiresAt: new Date(Date.now() + 60_000).toISOString() };
}

function signedIn(accountId: string) {
  return Response.json({
    accountId, isAuthenticated: true, accessToken: 'signed-in',
    accessTokenExpiresAt: new Date(Date.now() + 60_000).toISOString(),
  });
}

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubEnv('VITE_PROFILE_API_BASE', api);
  vi.stubGlobal('fetch', fetchMock.mockReset().mockRejectedValue(new Error('offline')));
  vi.stubGlobal('window', Object.assign(new EventTarget(), { localStorage: createMemoryStorage() }));
  ({ createWebPlatformServices } = await import('./web'));
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  vi.useRealTimers();
});

test.each(['signUp', 'signIn'] as const)('%s adopting a guest retires its session but keeps scoped data', async (action) => {
  const { auth, storage } = createWebPlatformServices();
  fetchMock.mockResolvedValueOnce(Response.json(guest(guestId))).mockResolvedValueOnce(signedIn(guestId));
  expect((await auth.getSession()).accountId).toBe(guestId);
  const profileKey = 'gravity_well.profile.' + guestId;
  storage.setItem(profileKey, 'saved');
  if (action === 'signUp') {
    await auth.signUp({ ...credentials, upgradeCurrentGuest: true });
    const [, request] = fetchMock.mock.calls[1];
    expect(request.headers).toMatchObject({ authorization: 'Bearer anonymous' });
    expect(JSON.parse(String(request.body)).upgradeAccountId).toBe(guestId);
  } else {
    await auth.signIn(credentials);
  }
  expect(auth.getAccessToken()).toBe('signed-in');
  for (const key of [guestKey, tokenKey, expiryKey]) expect(storage.getItem(key)).toBeNull();
  const fresh = await auth.signOut();
  expect(fresh).toMatchObject({ accountId: expect.stringMatching(/^guest_/), isAuthenticated: false });
  expect(auth.getAccessToken()).toBeNull();
  expect(await auth.getSession()).toEqual(fresh);
  expect(await createWebPlatformServices().auth.getSession()).toEqual(fresh);
  expect(storage.getItem(profileKey)).toBe('saved');
});

test('unrelated sign-in and rejected upgrade leave the original guest intact', async () => {
  const { auth } = createWebPlatformServices();
  fetchMock.mockResolvedValueOnce(Response.json(guest(guestId)))
    .mockResolvedValueOnce(Response.json({ error: 'rejected' }, { status: 403 }))
    .mockResolvedValueOnce(signedIn(otherId));
  const original = await auth.getSession();
  await expect(auth.signUp({ ...credentials, upgradeCurrentGuest: true })).rejects.toThrow('rejected');
  expect(auth.getAccessToken()).toBe('anonymous');
  await auth.signIn(credentials);
  expect(await auth.signOut()).toEqual(original);
  expect(auth.getAccessToken()).toBe('anonymous');
  expect(fetchMock).toHaveBeenCalledTimes(3);
});

test('legacy matching guest is retired when the signed-in session expires', async () => {
  const { auth, storage } = createWebPlatformServices();
  storage.setItem(guestKey, guestId);
  storage.setItem(tokenKey, 'anonymous');
  storage.setItem(expiryKey, guest(guestId).accessTokenExpiresAt);
  storage.setItem('gravity_well.auth_account_id', guestId);
  fetchMock.mockResolvedValueOnce(Response.json(guest(otherId)));
  expect(await auth.getSession()).toMatchObject({ accountId: otherId, isAuthenticated: false });
  expect(auth.getAccessToken()).toBe('anonymous');
});

test.each(['expired', 'offline'])('%s guest keeps local saves through renewal, adoption and reload', async (origin) => {
  const first = createWebPlatformServices();
  if (origin === 'expired') fetchMock.mockResolvedValueOnce(Response.json(guest(guestId)));
  const old = (await first.auth.getSession()).accountId!;
  const slot = first.auth.localSaveId!(old);
  await vi.advanceTimersByTimeAsync(65_000);
  fetchMock.mockResolvedValueOnce(Response.json(guest(otherId))).mockResolvedValueOnce(signedIn(otherId));
  const next = createWebPlatformServices();
  expect((await next.auth.getSession()).accountId).toBe(otherId);
  expect(next.auth.localSaveId!(otherId)).toBe(slot);
  expect(next.auth.getAccessToken()).toBe('anonymous');
  await next.auth.signUp({ ...credentials, upgradeCurrentGuest: true, expectedGuestId: otherId });
  const reloaded = createWebPlatformServices();
  expect(await reloaded.auth.getSession()).toMatchObject({ isAuthenticated: true, accountId: otherId });
  expect(reloaded.auth.localSaveId!(otherId)).toBe(slot);
  const fresh = await reloaded.auth.signOut();
  expect(reloaded.auth.localSaveId!(fresh.accountId!)).not.toBe(slot);
  fetchMock.mockResolvedValueOnce(signedIn(otherId));
  const back = await reloaded.auth.signIn(credentials);
  expect(reloaded.auth.localSaveId!(back.accountId!)).toBe(slot);
});

test('an unmarked stale guest from an older installation does not grant another account access to its saves', async () => {
  const { auth, storage } = createWebPlatformServices();
  storage.setItem(guestKey, guestId);
  fetchMock.mockResolvedValueOnce(Response.json(guest(otherId)));
  expect((await auth.getSession()).accountId).toBe(otherId);
  expect(auth.localSaveId!(otherId)).toBe(otherId);
});

test.each(['expired', 'offline', 'changed'])('an %s guest cannot silently upgrade a different account', async (origin) => {
  const { auth } = createWebPlatformServices();
  if (origin !== 'offline') fetchMock.mockResolvedValueOnce(Response.json(guest(guestId)));
  const displayed = (await auth.getSession()).accountId;
  if (origin === 'expired') await vi.advanceTimersByTimeAsync(65_000);
  await expect(auth.signUp({
    ...credentials, upgradeCurrentGuest: true, expectedGuestId: origin === 'changed' ? otherId : displayed,
  })).rejects.toThrow('Guest upgrade unavailable');
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

test.each(['fetch', 'body'])('bounds stalled guest %s and ignores late success', async (stage) => {
  const { auth, storage } = createWebPlatformServices();
  let finish: () => void;
  const stalled = new Promise<void>((resolve) => { finish = resolve; });
  fetchMock.mockImplementationOnce(async () => {
    if (stage === 'fetch') await stalled;
    return { ok: true, json: async () => { await stalled; return guest(otherId); } } as Response;
  });
  storage.setItem(guestKey, guestId);
  const first = auth.getSession();
  const second = auth.getSession();
  await vi.advanceTimersByTimeAsync(4_000);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(fetchMock.mock.calls[0][1]?.signal?.aborted).toBe(true);
  expect(await first).toMatchObject({ accountId: guestId, isAuthenticated: false });
  expect(await second).toEqual(await first);
  finish();
  await vi.advanceTimersByTimeAsync(0);
  expect(storage.getItem(guestKey)).toBe(guestId);
  expect(auth.getAccessToken()).toBeNull();
});

test('a first launch with no stored guest can play locally after the deadline', async () => {
  const { auth, storage } = createWebPlatformServices();
  fetchMock.mockReturnValueOnce(new Promise<Response>(() => {}));
  const session = auth.getSession();
  await vi.advanceTimersByTimeAsync(4_000);
  const local = await session;
  expect(local).toMatchObject({ accountId: expect.stringMatching(/^guest_/), isAuthenticated: false });
  expect(storage.getItem(guestKey)).toBe(local.accountId);
  expect(auth.getAccessToken()).toBeNull();
  expect(await auth.getSession()).toEqual(local);
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

test('a pending bootstrap cannot restore an adopted guest after sign-out', async () => {
  const { auth, storage } = createWebPlatformServices();
  storage.setItem(guestKey, guestId);
  let finish: (response: Response) => void;
  fetchMock.mockReturnValueOnce(new Promise<Response>((resolve) => { finish = resolve; }))
    .mockResolvedValueOnce(signedIn(guestId))
    .mockResolvedValueOnce(Response.json(guest(otherId)));
  const startup = auth.getSession();
  await auth.signIn(credentials);
  const fresh = await auth.signOut();
  expect(fresh).toMatchObject({ accountId: otherId, isAuthenticated: false });
  finish(Response.json({ ...guest(guestId), accessToken: 'stale' }));
  expect(await startup).toEqual(fresh);
  expect(storage.getItem(guestKey)).toBe(otherId);
  expect(auth.getAccessToken()).toBe('anonymous');
  expect(vi.getTimerCount()).toBe(0);
});

test('sign-up without upgrade sends no guest credentials and preserves guest continuity on reload', async () => {
  const { auth } = createWebPlatformServices();
  fetchMock.mockResolvedValueOnce(Response.json(guest(guestId))).mockResolvedValueOnce(signedIn(otherId));
  const original = await auth.getSession();
  await auth.signUp({ ...credentials, upgradeCurrentGuest: false });
  const [, request] = fetchMock.mock.calls[1];
  expect(JSON.parse(String(request.body)).upgradeAccountId).toBeNull();
  expect(request.headers).toEqual({ 'content-type': 'application/json' });
  const reloaded = createWebPlatformServices();
  expect(await reloaded.auth.signOut()).toEqual(original);
  expect(reloaded.auth.getAccessToken()).toBe('anonymous');
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

test('switching directly from a legacy upgraded account cannot expose it on sign-out', async () => {
  const { auth, storage } = createWebPlatformServices();
  const expiry = guest(guestId).accessTokenExpiresAt;
  storage.setItem(guestKey, guestId);
  storage.setItem(tokenKey, 'anonymous');
  storage.setItem(expiryKey, expiry);
  storage.setItem('gravity_well.auth_account_id', guestId);
  storage.setItem('gravity_well.auth_access_token', 'signed-in');
  storage.setItem('gravity_well.auth_access_token_expires_at', expiry);
  fetchMock.mockResolvedValueOnce(signedIn(otherId));
  await auth.signIn(credentials);
  expect(await auth.signOut()).toMatchObject({ accountId: expect.stringMatching(/^guest_/), isAuthenticated: false });
  expect(auth.getAccessToken()).toBeNull();
});
