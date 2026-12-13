import type { PlatformStorageService } from './types';

export function createMemoryStorage(): PlatformStorageService {
  const store = new Map<string, string>();
  return {
    getItem(key: string): string | null {
      return store.get(key) ?? null;
    },
    setItem(key: string, value: string): void {
      store.set(key, value);
    },
    removeItem(key: string): void {
      store.delete(key);
    },
    setItemChecked(key: string, value: string): void {
      store.set(key, value);
    },
    removeItemChecked(key: string): void {
      store.delete(key);
    },
    listKeys(): string[] {
      return [...store.keys()];
    },
  };
}
