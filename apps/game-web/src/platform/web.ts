import { createMemoryStorage } from './memoryStorage';
import type {
  PlatformAuthSession,
  PlatformServices,
  PlatformStorageService,
  WebAuthSigninRequest,
  WebAuthSignupRequest,
} from './types';
import { createConfiguredEntitlementService, parseEntitlementMode } from './entitlement';
import { createBrowserPlatformLifecycleAdapter } from './lifecycle';
import { createLazyStorageBackedPersistenceService } from './lazyPersistence';
import { PLATFORM_PERSISTENCE_KEYS } from './persistenceKeys';

const GUEST_BOOTSTRAP_TIMEOUT_MS = 4_000;
const GUEST_ACCOUNT_KEY = 'gravity_well.guest_account_id';
const GUEST_ACCESS_TOKEN_KEY = 'gravity_well.guest_access_token';
const GUEST_ACCESS_TOKEN_EXPIRES_AT_KEY = 'gravity_well.guest_access_token_expires_at';
const AUTH_ACCOUNT_KEY = 'gravity_well.auth_account_id';
const AUTH_DISPLAY_NAME_KEY = 'gravity_well.auth_display_name';
const AUTH_ACCESS_TOKEN_KEY = 'gravity_well.auth_access_token';
const AUTH_ACCESS_TOKEN_EXPIRES_AT_KEY = 'gravity_well.auth_access_token_expires_at';
const PROFILE_CACHE_KEY_PREFIX = 'gravity_well.profile.';
const profileApiBase = (
  (import.meta.env.VITE_PROFILE_API_BASE as string | undefined)?.trim()
  || (import.meta.env.VITE_MATCHMAKING_API_BASE as string | undefined)?.trim()
);
const UUID_REGEX = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

interface StoredProfilePayload {
  accountId: string;
  displayName: string | null;
  settings: Record<string, unknown>;
  updatedAt: string | null;
}

function createBrowserStorage(): PlatformStorageService {
  let localStorage: Storage | null = null;
  try {
    localStorage = typeof window === 'undefined' ? null : window.localStorage;
  } catch {
    localStorage = null;
  }
  if (!localStorage) {
    return createMemoryStorage();
  }
  return {
    getItem(key: string): string | null {
      try {
        return localStorage.getItem(key);
      } catch {
        return null;
      }
    },
    setItem(key: string, value: string): void {
      try {
        localStorage.setItem(key, value);
      } catch {
        // Ignore storage write failures in restricted environments.
      }
    },
    removeItem(key: string): void {
      try {
        localStorage.removeItem(key);
      } catch {
        // Ignore storage removal failures in restricted environments.
      }
    },
    setItemChecked(key: string, value: string): void {
      localStorage.setItem(key, value);
    },
    removeItemChecked(key: string): void {
      localStorage.removeItem(key);
    },
    listKeys(): string[] {
      const keys: string[] = [];
      for (let index = 0; index < localStorage.length; index += 1) {
        const key = localStorage.key(index);
        if (key !== null) {
          keys.push(key);
        }
      }
      return keys;
    },
  };
}

async function estimateBrowserStorageQuota(): Promise<{ usedBytes?: number; limitBytes?: number }> {
  if (typeof navigator === 'undefined' || !navigator.storage?.estimate) {
    return {};
  }
  const estimate = await navigator.storage.estimate();
  return {
    usedBytes: estimate.usage,
    limitBytes: estimate.quota,
  };
}

function createGuestAccountId(): string {
  const timestamp = Date.now().toString(36);
  const random = Math.floor(Math.random() * 0xFFFFFF).toString(36);
  return `guest_${timestamp}_${random}`;
}

interface GuestAccountResponse {
  id?: string;
  accessToken?: string;
  accessTokenExpiresAt?: string;
}

async function requestGuestAccount(): Promise<GuestAccountResponse | null> {
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout>;
  const deadline = new Promise<null>((resolve) => {
    timer = setTimeout(() => {
      resolve(null);
      controller.abort();
    }, GUEST_BOOTSTRAP_TIMEOUT_MS);
  });
  try {
    // Include body parsing in the deadline. Only the winning result may change storage.
    const request = fetch(`${profileApiBase}/accounts`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ status: 'active' }),
      signal: controller.signal,
    }).then((response) => response.ok ? response.json() : null);
    return await Promise.race([request, deadline]);
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

function isUuid(value: string | null | undefined): boolean {
  if (!value) {
    return false;
  }
  return UUID_REGEX.test(value);
}

function profileCacheKey(accountId: string): string {
  return `${PROFILE_CACHE_KEY_PREFIX}${accountId}`;
}

function readProfileCache(storage: PlatformStorageService, accountId: string): StoredProfilePayload | null {
  const raw = storage.getItem(profileCacheKey(accountId));
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as StoredProfilePayload;
    if (!parsed || typeof parsed !== 'object') {
      return null;
    }
    return {
      accountId,
      displayName: parsed.displayName ?? null,
      settings: parsed.settings && typeof parsed.settings === 'object' ? parsed.settings : {},
      updatedAt: parsed.updatedAt ?? null,
    };
  } catch {
    return null;
  }
}

function writeProfileCache(storage: PlatformStorageService, payload: StoredProfilePayload): void {
  storage.setItem(profileCacheKey(payload.accountId), JSON.stringify(payload));
}

function defaultProfile(accountId: string): StoredProfilePayload {
  return {
    accountId,
    displayName: null,
    settings: {},
    updatedAt: null,
  };
}

function normaliseDisplayName(value: unknown): string | null {
  if (typeof value !== 'string') {
    return null;
  }
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function readUsableAccessToken(
  storage: PlatformStorageService,
  tokenKey: string,
  expiresAtKey: string,
): string | null {
  const token = storage.getItem(tokenKey)?.trim() ?? '';
  const expiresAt = Date.parse(storage.getItem(expiresAtKey) ?? '');
  if (!token || !Number.isFinite(expiresAt) || expiresAt <= Date.now() + 5_000) {
    return null;
  }
  return token;
}

function writeAccessToken(
  storage: PlatformStorageService,
  tokenKey: string,
  expiresAtKey: string,
  accessToken: string,
  accessTokenExpiresAt: string,
): void {
  storage.setItem(tokenKey, accessToken);
  storage.setItem(expiresAtKey, accessTokenExpiresAt);
}

async function parseApiError(response: Response): Promise<string> {
  try {
    const payload = await response.json() as {
      error?: string;
      message?: string;
      recovery?: string;
    };
    const message = payload.error ?? payload.message ?? `Request failed (${response.status})`;
    if (payload.recovery) {
      return `${message} ${payload.recovery}`;
    }
    return message;
  } catch {
    return `Request failed (${response.status})`;
  }
}

export function createWebPlatformServices(): PlatformServices {
  const storage = createBrowserStorage();
  const lifecycleAdapter = createBrowserPlatformLifecycleAdapter();
  const entitlementMode = parseEntitlementMode(import.meta.env.VITE_ENTITLEMENT_MODE as string | undefined, 'open');
  const entitlement = createConfiguredEntitlementService({
    mode: entitlementMode,
    platformLabel: 'web',
    deniedMessage: String(import.meta.env.VITE_ENTITLEMENT_DENY_MESSAGE ?? '').trim() || undefined,
    unavailableMessage: 'Entitlement service is unavailable. Please retry later or contact support.',
  });
  const persistence = createLazyStorageBackedPersistenceService(storage, {
    supportedScopes: ['local'],
    quotaProvider: estimateBrowserStorageQuota,
    legacySourceResolver(key, userId) {
      if (key === PLATFORM_PERSISTENCE_KEYS.settings) {
        return [{ key: 'gravity_well.settings.v1' }];
      }
      if (key === PLATFORM_PERSISTENCE_KEYS.profile) {
        return [{ key: profileCacheKey(userId) }];
      }
      return [];
    },
  });
  let presenceStatus: string | null = null;
  let guestRequest: Promise<GuestAccountResponse | null> | null = null;
  // Reuse a completed bootstrap while the guest slot is unchanged, even if writes were blocked.
  let resolvedGuest: { stored: string | null; id: string } | null = null;

  // A renewed guest has a new server identity. Keep the device slot across
  // renewals, including an offline start. An upgrade retains the same mapping
  // for the account, while sign-out removes the guest pointer to it.
  const saveKey = (id: string) => 'gravity_well.local_save.' + id;
  const localSaveId = (id: string) => storage.getItem(saveKey(id)) || id;

  function retireAdoptedGuest(accountId: string | null): void {
    if (!accountId) return;
    if (resolvedGuest?.id === accountId) resolvedGuest = null;
    if (storage.getItem(GUEST_ACCOUNT_KEY) !== accountId) return;
    guestRequest = null;
    storage.removeItem(GUEST_ACCOUNT_KEY);
    storage.removeItem(GUEST_ACCESS_TOKEN_KEY);
    storage.removeItem(GUEST_ACCESS_TOKEN_EXPIRES_AT_KEY);
  }

  function getAuthenticatedSession(): PlatformAuthSession | null {
    const accountId = storage.getItem(AUTH_ACCOUNT_KEY);
    const accessToken = readUsableAccessToken(
      storage,
      AUTH_ACCESS_TOKEN_KEY,
      AUTH_ACCESS_TOKEN_EXPIRES_AT_KEY,
    );
    if (!isUuid(accountId) || !accessToken) {
      if (accountId) {
        clearAuthenticatedSession();
      }
      return null;
    }
    return {
      accountId,
      displayName: normaliseDisplayName(storage.getItem(AUTH_DISPLAY_NAME_KEY)),
      isAuthenticated: true,
    };
  }

  function setAuthenticatedSession(
    accountId: string,
    displayName: string | null,
    accessToken: string,
    accessTokenExpiresAt: string,
  ): void {
    // An older client may still have both slots pointing to the previous account.
    retireAdoptedGuest(storage.getItem(AUTH_ACCOUNT_KEY));
    retireAdoptedGuest(accountId);
    storage.setItem(AUTH_ACCOUNT_KEY, accountId);
    writeAccessToken(
      storage,
      AUTH_ACCESS_TOKEN_KEY,
      AUTH_ACCESS_TOKEN_EXPIRES_AT_KEY,
      accessToken,
      accessTokenExpiresAt,
    );
    if (displayName) {
      storage.setItem(AUTH_DISPLAY_NAME_KEY, displayName);
    } else {
      storage.removeItem(AUTH_DISPLAY_NAME_KEY);
    }
  }

  function clearAuthenticatedSession(): void {
    // Older clients could persist the same ID in both slots until sign-out or expiry.
    retireAdoptedGuest(storage.getItem(AUTH_ACCOUNT_KEY));
    storage.removeItem(AUTH_ACCOUNT_KEY);
    storage.removeItem(AUTH_DISPLAY_NAME_KEY);
    storage.removeItem(AUTH_ACCESS_TOKEN_KEY);
    storage.removeItem(AUTH_ACCESS_TOKEN_EXPIRES_AT_KEY);
  }

  function getAccessTokenForAccount(accountId: string): string | null {
    if (storage.getItem(AUTH_ACCOUNT_KEY) === accountId) {
      return readUsableAccessToken(
        storage,
        AUTH_ACCESS_TOKEN_KEY,
        AUTH_ACCESS_TOKEN_EXPIRES_AT_KEY,
      );
    }
    if (storage.getItem(GUEST_ACCOUNT_KEY) === accountId) {
      return readUsableAccessToken(
        storage,
        GUEST_ACCESS_TOKEN_KEY,
        GUEST_ACCESS_TOKEN_EXPIRES_AT_KEY,
      );
    }
    return null;
  }

  function getAccessToken(): string | null {
    const authenticatedAccountId = storage.getItem(AUTH_ACCOUNT_KEY);
    if (isUuid(authenticatedAccountId)) {
      return getAccessTokenForAccount(authenticatedAccountId);
    }
    const guestAccountId = storage.getItem(GUEST_ACCOUNT_KEY);
    return isUuid(guestAccountId) ? getAccessTokenForAccount(guestAccountId) : null;
  }

  function authenticatedHeaders(accountId: string, includeJson = false): Record<string, string> {
    const headers: Record<string, string> = includeJson ? { 'content-type': 'application/json' } : {};
    const accessToken = getAccessTokenForAccount(accountId);
    if (accessToken) {
      headers.authorization = `Bearer ${accessToken}`;
    } else {
      headers['x-account-id'] = accountId;
    }
    return headers;
  }

  function guestSession(accountId: string): PlatformAuthSession {
    return { accountId, displayName: 'Guest', isAuthenticated: false };
  }

  async function resolveSession(): Promise<PlatformAuthSession> {
    const authenticated = getAuthenticatedSession();
    if (authenticated) return authenticated;

    const stored = storage.getItem(GUEST_ACCOUNT_KEY);
    const storedToken = readUsableAccessToken(storage, GUEST_ACCESS_TOKEN_KEY, GUEST_ACCESS_TOKEN_EXPIRES_AT_KEY);
    if (isUuid(stored) && storedToken) {
      if (!storage.getItem(saveKey(stored))) storage.setItem(saveKey(stored), stored);
      return guestSession(stored);
    }
    if (resolvedGuest?.stored === stored) return guestSession(resolvedGuest.id);

    let payload: GuestAccountResponse | null = null;
    if (profileApiBase) {
      guestRequest ??= requestGuestAccount();
      const pending = guestRequest;
      payload = await pending;
      // A concurrent caller may have completed this request or retired the guest during sign-in.
      if (guestRequest !== pending) return resolveSession();
      guestRequest = null;
      if (storage.getItem(GUEST_ACCOUNT_KEY) !== stored || getAuthenticatedSession()) return resolveSession();
    }

    const id = isUuid(payload?.id) ? payload.id : stored || createGuestAccountId();
    if (stored !== id) {
      // An expired, unmarked legacy UUID could have been upgraded by an old
      // client. Carry forward only a known guest or a local-only fallback.
      const previous = stored && (storage.getItem(saveKey(stored)) ?? (stored.startsWith('guest_') ? stored : null));
      storage.setItem(saveKey(id), previous || id);
      storage.setItem(GUEST_ACCOUNT_KEY, id);
      if (previous && storage.getItem(GUEST_ACCOUNT_KEY) === id && storage.getItem(saveKey(id)) === previous) {
        storage.removeItem(saveKey(stored));
      }
    }
    if (payload?.id === id && payload.accessToken && payload.accessTokenExpiresAt) {
      writeAccessToken(
        storage,
        GUEST_ACCESS_TOKEN_KEY,
        GUEST_ACCESS_TOKEN_EXPIRES_AT_KEY,
        payload.accessToken,
        payload.accessTokenExpiresAt,
      );
    }
    resolvedGuest = { stored: storage.getItem(GUEST_ACCOUNT_KEY), id };
    return guestSession(id);
  }

  return {
    kind: 'web',
    storage,
    entitlement,
    persistence,
    lifecycle: lifecycleAdapter.service,
    lifecycleHooks: lifecycleAdapter.hooks,
    auth: {
      localSaveId,
      async getSession() {
        return await resolveSession();
      },
      getAccessToken,
      async signUp(request: WebAuthSignupRequest) {
        if (!profileApiBase) {
          throw new Error('Web auth is unavailable until VITE_PROFILE_API_BASE is configured.');
        }
        const email = String(request.email ?? '').trim();
        const password = String(request.password ?? '');
        const displayName = normaliseDisplayName(request.displayName);
        if (!email) {
          throw new Error('Email is required.');
        }
        if (!password) {
          throw new Error('Password is required.');
        }

        // A refresh during signup could silently upgrade a different, empty guest.
        const upgradeAccountId = request.upgradeCurrentGuest ? storage.getItem(GUEST_ACCOUNT_KEY) : null;
        const headers: Record<string, string> = { 'content-type': 'application/json' };
        if (request.upgradeCurrentGuest) {
          const token = upgradeAccountId && getAccessTokenForAccount(upgradeAccountId);
          if (!isUuid(upgradeAccountId) || !token || getAuthenticatedSession()
            || (request.expectedGuestId !== undefined && request.expectedGuestId !== upgradeAccountId)) {
            throw new Error('Guest upgrade unavailable. Reconnect and reload, or uncheck the upgrade option to create a separate account.');
          }
          headers.authorization = `Bearer ${token}`;
        }
        const response = await fetch(`${profileApiBase}/auth/web/signup`, {
          method: 'POST',
          headers,
          body: JSON.stringify({
            email,
            password,
            displayName,
            upgradeAccountId,
          }),
        });
        if (!response.ok) {
          throw new Error(await parseApiError(response));
        }
        const payload = await response.json() as {
          accountId?: string;
          accessToken?: string;
          accessTokenExpiresAt?: string;
        };
        if (!isUuid(payload.accountId) || !payload.accessToken || !payload.accessTokenExpiresAt) {
          throw new Error('Web signup did not return a valid authenticated session.');
        }
        setAuthenticatedSession(
          payload.accountId,
          displayName,
          payload.accessToken,
          payload.accessTokenExpiresAt,
        );
        return {
          accountId: payload.accountId,
          displayName,
          isAuthenticated: true,
        };
      },
      async signIn(request: WebAuthSigninRequest) {
        if (!profileApiBase) {
          throw new Error('Web auth is unavailable until VITE_PROFILE_API_BASE is configured.');
        }
        const email = String(request.email ?? '').trim();
        const password = String(request.password ?? '');
        if (!email) {
          throw new Error('Email is required.');
        }
        if (!password) {
          throw new Error('Password is required.');
        }
        const response = await fetch(`${profileApiBase}/auth/web/signin`, {
          method: 'POST',
          headers: {
            'content-type': 'application/json',
          },
          body: JSON.stringify({
            email,
            password,
          }),
        });
        if (!response.ok) {
          throw new Error(await parseApiError(response));
        }
        const payload = await response.json() as {
          accountId?: string;
          displayName?: string | null;
          isAuthenticated?: boolean;
          accessToken?: string;
          accessTokenExpiresAt?: string;
        };
        if (
          !isUuid(payload.accountId)
          || !payload.isAuthenticated
          || !payload.accessToken
          || !payload.accessTokenExpiresAt
        ) {
          throw new Error('Web sign-in response was invalid.');
        }
        const displayName = normaliseDisplayName(payload.displayName);
        setAuthenticatedSession(
          payload.accountId,
          displayName,
          payload.accessToken,
          payload.accessTokenExpiresAt,
        );
        return {
          accountId: payload.accountId,
          displayName,
          isAuthenticated: true,
        };
      },
      async signOut() {
        clearAuthenticatedSession();
        return resolveSession();
      },
    },
    presence: {
      async setStatus(status: string) {
        presenceStatus = status;
      },
      getStatus() {
        return presenceStatus;
      },
    },
    profile: {
      async getProfile(accountId: string) {
        const cached = readProfileCache(storage, accountId);
        if (!profileApiBase) {
          if (cached) {
            return { ...cached, source: 'cache' as const };
          }
          return { ...defaultProfile(accountId), source: 'default' as const };
        }

        try {
          const response = await fetch(`${profileApiBase}/profile`, {
            method: 'GET',
            headers: authenticatedHeaders(accountId),
          });
          if (!response.ok) {
            throw new Error(`Profile fetch failed: ${response.status}`);
          }
          const payload = await response.json() as {
            account_id: string;
            display_name: string | null;
            settings_json: Record<string, unknown>;
            updated_at: string | null;
          };
          const normalised: StoredProfilePayload = {
            accountId: payload.account_id,
            displayName: payload.display_name ?? null,
            settings: payload.settings_json && typeof payload.settings_json === 'object'
              ? payload.settings_json
              : {},
            updatedAt: payload.updated_at ?? null,
          };
          writeProfileCache(storage, normalised);
          return { ...normalised, source: 'remote' as const };
        } catch {
          if (cached) {
            return { ...cached, source: 'cache' as const };
          }
          return { ...defaultProfile(accountId), source: 'default' as const };
        }
      },
      async saveProfile(accountId: string, payload: { displayName?: string | null; settings?: Record<string, unknown> }) {
        const localPayload: StoredProfilePayload = {
          accountId,
          displayName: payload.displayName ?? null,
          settings: payload.settings ?? {},
          updatedAt: new Date().toISOString(),
        };

        if (!profileApiBase) {
          writeProfileCache(storage, localPayload);
          return { ...localPayload, source: 'cache' as const };
        }

        try {
          const response = await fetch(`${profileApiBase}/profile`, {
            method: 'PUT',
            headers: authenticatedHeaders(accountId, true),
            body: JSON.stringify({
              displayName: payload.displayName ?? null,
              settings: payload.settings ?? {},
            }),
          });
          if (!response.ok) {
            throw new Error(`Profile save failed: ${response.status}`);
          }
          const saved = await response.json() as {
            account_id: string;
            display_name: string | null;
            settings_json: Record<string, unknown>;
            updated_at: string | null;
          };
          const normalised: StoredProfilePayload = {
            accountId: saved.account_id,
            displayName: saved.display_name ?? null,
            settings: saved.settings_json && typeof saved.settings_json === 'object'
              ? saved.settings_json
              : {},
            updatedAt: saved.updated_at ?? null,
          };
          writeProfileCache(storage, normalised);
          return { ...normalised, source: 'remote' as const };
        } catch {
          writeProfileCache(storage, localPayload);
          return { ...localPayload, source: 'cache' as const };
        }
      },
    },
    dispose() {
      lifecycleAdapter.dispose();
    },
  };
}
