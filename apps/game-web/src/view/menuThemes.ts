import {
  MENU_THEME_DEFINITIONS,
  type MenuThemeDefinition,
  type MenuThemeTokenOverrides,
} from '../../content/themes/menuThemes';

export interface MenuThemeTokens {
  bg: string;
  panel: string;
  text: string;
  mutedText: string;
  p1: string;
  p2: string;
  warn: string;
  fontFamily: string;
  menuBackdropStart: string;
  menuBackdropEnd: string;
  panelBorder: string;
  buttonBg: string;
  buttonBorder: string;
  buttonActiveBg: string;
  buttonActiveBorder: string;
  rowBg: string;
  rowBorder: string;
  rowFocusBorder: string;
  rowFocusGlow: string;
  successText: string;
  dangerText: string;
  hudPanelBorder: string;
  hudLabelText: string;
  hudMetaText: string;
  hudTrackBg: string;
  hudP1FillStart: string;
  hudP2FillStart: string;
  hudStatusBorder: string;
  hudFrameText: string;
  hudFrameHintText: string;
  hudSubtitleBg: string;
  hudSubtitleBorder: string;
  hudSubtitleText: string;
}

export interface MenuTheme {
  id: string;
  label: string;
  description: string;
  tokens: MenuThemeTokens;
}

export interface MenuThemeOption {
  id: string;
  label: string;
  description: string;
}

export type CssVarTarget = Pick<CSSStyleDeclaration, 'setProperty'>;

export const DEFAULT_MENU_THEME_ID = 'default';

// Direction "Event Horizon" (2026-12-08): the void, violet, orchid and core pink of the
// well, Barlow Condensed for text and numbers (Syncopate labels are set in styles.css).
const DEFAULT_MENU_THEME_TOKENS: MenuThemeTokens = {
  bg: '#07020f',
  panel: 'rgba(16, 6, 32, 0.78)',
  text: '#f3e8ff',
  mutedText: '#cdb8ee',
  p1: '#8db4ff',
  p2: '#ff9ad5',
  warn: '#ffcb61',
  fontFamily: '"Barlow Condensed", "Segoe UI", system-ui, -apple-system, Roboto, sans-serif',
  menuBackdropStart: 'rgba(7, 2, 15, 0.15)',
  menuBackdropEnd: 'rgba(7, 2, 15, 0.72)',
  panelBorder: 'rgba(217, 140, 255, 0.3)',
  buttonBg: 'rgba(22, 8, 42, 0.62)',
  buttonBorder: 'rgba(217, 140, 255, 0.32)',
  buttonActiveBg: 'rgba(72, 26, 112, 0.72)',
  buttonActiveBorder: 'rgba(255, 184, 236, 0.85)',
  rowBg: 'rgba(16, 6, 32, 0.5)',
  rowBorder: 'rgba(217, 140, 255, 0.2)',
  rowFocusBorder: '#ffb8ec',
  rowFocusGlow: 'rgba(255, 184, 236, 0.45)',
  successText: '#8ef0c4',
  dangerText: '#ffa3b8',
  hudPanelBorder: 'rgba(217, 140, 255, 0.24)',
  hudLabelText: '#f3e8ff',
  hudMetaText: '#cdb8ee',
  hudTrackBg: 'rgba(255, 255, 255, 0.12)',
  hudP1FillStart: '#5f8fff',
  hudP2FillStart: '#ff5fb4',
  hudStatusBorder: 'rgba(217, 140, 255, 0.24)',
  hudFrameText: '#e6d6ff',
  hudFrameHintText: '#bfa8e4',
  hudSubtitleBg: 'rgba(12, 4, 24, 0.88)',
  hudSubtitleBorder: 'rgba(217, 140, 255, 0.3)',
  hudSubtitleText: '#f3e8ff',
};

const MENU_THEME_CSS_VAR_MAP: Record<keyof MenuThemeTokens, string> = {
  bg: '--bg',
  panel: '--panel',
  text: '--text',
  mutedText: '--ui-muted-text',
  p1: '--p1',
  p2: '--p2',
  warn: '--warn',
  fontFamily: '--ui-font-family',
  menuBackdropStart: '--ui-menu-backdrop-start',
  menuBackdropEnd: '--ui-menu-backdrop-end',
  panelBorder: '--ui-panel-border',
  buttonBg: '--ui-button-bg',
  buttonBorder: '--ui-button-border',
  buttonActiveBg: '--ui-button-active-bg',
  buttonActiveBorder: '--ui-button-active-border',
  rowBg: '--ui-row-bg',
  rowBorder: '--ui-row-border',
  rowFocusBorder: '--ui-row-focus-border',
  rowFocusGlow: '--ui-row-focus-glow',
  successText: '--ui-success-text',
  dangerText: '--ui-danger-text',
  hudPanelBorder: '--ui-hud-panel-border',
  hudLabelText: '--ui-hud-label-text',
  hudMetaText: '--ui-hud-meta-text',
  hudTrackBg: '--ui-hud-track-bg',
  hudP1FillStart: '--ui-hud-p1-fill-start',
  hudP2FillStart: '--ui-hud-p2-fill-start',
  hudStatusBorder: '--ui-hud-status-border',
  hudFrameText: '--ui-hud-frame-text',
  hudFrameHintText: '--ui-hud-frame-hint-text',
  hudSubtitleBg: '--ui-hud-subtitle-bg',
  hudSubtitleBorder: '--ui-hud-subtitle-border',
  hudSubtitleText: '--ui-hud-subtitle-text',
};

function mergeTokens(overrides: MenuThemeTokenOverrides): MenuThemeTokens {
  return {
    ...DEFAULT_MENU_THEME_TOKENS,
    ...overrides,
  };
}

function toTheme(definition: MenuThemeDefinition): MenuTheme {
  return {
    id: definition.id,
    label: definition.label,
    description: definition.description,
    tokens: mergeTokens(definition.tokens),
  };
}

function buildMenuThemes(): MenuTheme[] {
  const themes: MenuTheme[] = [{
    id: DEFAULT_MENU_THEME_ID,
    label: 'Event Horizon',
    description: 'The Gravity Well look: glass over the well, violet and core pink.',
    tokens: { ...DEFAULT_MENU_THEME_TOKENS },
  }];
  for (const definition of MENU_THEME_DEFINITIONS) {
    themes.push(toTheme(definition));
  }
  return themes;
}

export const MENU_THEMES: MenuTheme[] = buildMenuThemes();
export const MENU_THEME_IDS: string[] = MENU_THEMES.map((theme) => theme.id);
export const MENU_THEME_BY_ID: Record<string, MenuTheme> = Object.fromEntries(
  MENU_THEMES.map((theme) => [theme.id, theme]),
);
export const MENU_THEME_OPTIONS: MenuThemeOption[] = MENU_THEMES.map((theme) => ({
  id: theme.id,
  label: theme.label,
  description: theme.description,
}));

export function resolveMenuTheme(themeId: string | undefined | null): MenuTheme {
  if (!themeId) {
    return MENU_THEME_BY_ID[DEFAULT_MENU_THEME_ID];
  }
  const trimmed = themeId.trim();
  if (!trimmed) {
    return MENU_THEME_BY_ID[DEFAULT_MENU_THEME_ID];
  }
  return MENU_THEME_BY_ID[trimmed] ?? MENU_THEME_BY_ID[DEFAULT_MENU_THEME_ID];
}

export function applyMenuTheme(theme: MenuTheme, target: CssVarTarget): void {
  for (const [key, value] of Object.entries(theme.tokens) as Array<[keyof MenuThemeTokens, string]>) {
    const cssVar = MENU_THEME_CSS_VAR_MAP[key];
    target.setProperty(cssVar, value);
  }
}
