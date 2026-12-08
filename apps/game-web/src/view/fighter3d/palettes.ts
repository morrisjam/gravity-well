// Colourways for rigged 3D fighters. Each palette assigns every material role in the
// exported rig (VG_<role> in art/source/blender/vanguard_model_v2.py), plus the effect
// colours used for shields, trails and sparks. All values are sRGB hex.

export interface FighterPalette {
  id: string;
  label: string;
  armor: string;
  armorDark: string;
  undersuit: string;
  steel: string;
  steelDark: string;
  /** Wing trim. */
  trim: string;
  /** Seam slits on the chest and thighs. */
  glow: string;
  eye: string;
  /** Lance blade core. */
  energy: string;
  /** Lance blade halo, and the ember end of effect colour ramps. */
  halo: string;
}

export const VANGUARD_PALETTES: readonly FighterPalette[] = [
  {
    id: 'vanguard',
    label: 'Vanguard',
    armor: '#2c4276', armorDark: '#1c294d', undersuit: '#0e1324', steel: '#aeb6c4', steelDark: '#3a4150',
    trim: '#ffb020', glow: '#ffc23a', eye: '#ffb51f', energy: '#ffb02e', halo: '#ff9a1a',
  },
  {
    id: 'ivory_sentinel',
    label: 'Ivory Sentinel',
    armor: '#d6d0c2', armorDark: '#8d877c', undersuit: '#22252c', steel: '#c9d2dc', steelDark: '#3d4450',
    trim: '#2fc4c4', glow: '#5ef0e8', eye: '#63fff2', energy: '#59e6ff', halo: '#2fb8ff',
  },
  {
    id: 'crimson_oath',
    label: 'Crimson Oath',
    armor: '#7a1f2b', armorDark: '#45111a', undersuit: '#140a0d', steel: '#b8b0a8', steelDark: '#3f3434',
    trim: '#ffcf4a', glow: '#ffd866', eye: '#ffe07a', energy: '#ffcf4a', halo: '#ff8a1a',
  },
  {
    id: 'obsidian',
    label: 'Obsidian',
    armor: '#2a2d35', armorDark: '#17191e', undersuit: '#0a0b0e', steel: '#9aa0ab', steelDark: '#30343c',
    trim: '#b06cff', glow: '#c890ff', eye: '#d4a8ff', energy: '#c07cff', halo: '#8a4dff',
  },
  {
    id: 'verdant',
    label: 'Verdant',
    armor: '#2f5a3f', armorDark: '#1b3526', undersuit: '#0b140f', steel: '#b4c2b0', steelDark: '#354034',
    trim: '#d4ff5a', glow: '#e2ff7a', eye: '#e8ff8a', energy: '#c8ff4a', halo: '#7aff6a',
  },
  {
    id: 'frost',
    label: 'Frost',
    armor: '#8fb4d9', armorDark: '#4d6f94', undersuit: '#142030', steel: '#e2e8ef', steelDark: '#46505e',
    trim: '#9ff3ff', glow: '#c4fbff', eye: '#d6fdff', energy: '#a8f0ff', halo: '#59c8ff',
  },
];

export function resolveFighterPalette(index: number): FighterPalette {
  const count = VANGUARD_PALETTES.length;
  return VANGUARD_PALETTES[((Math.trunc(index) % count) + count) % count];
}
