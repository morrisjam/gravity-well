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
  /** Main effect colour (sparks, trails, fields); defaults to `trim`. */
  effect?: string;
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

// Duelist, the Hollow (art/reference/duelist/README.md): bone armour, rust iron and
// sinew, with an ember that never passes through Vanguard's gold. House palettes follow
// the concept document's Great Houses. Roles: armor bone, armorDark rust, undersuit
// sinew and membranes, steel claw tips, steelDark blackened iron, trim crest paint,
// glow cracks, eye socket pinpoints, energy and halo the ember core.
export const DUELIST_PALETTES: readonly FighterPalette[] = [
  {
    id: 'hollow',
    label: 'Hollow',
    armor: '#cbb894', armorDark: '#7a3418', undersuit: '#2e110d', steel: '#e2d8c2', steelDark: '#2a2220',
    trim: '#8a7a66', glow: '#ff4a1c', eye: '#ff6b2e', energy: '#ff5a24', halo: '#c41e0a', effect: '#ff4a1c',
  },
  {
    id: 'drakos',
    label: 'Drakos',
    armor: '#8c8378', armorDark: '#2a2624', undersuit: '#3d0d12', steel: '#b8aea2', steelDark: '#1a1716',
    trim: '#c4202e', glow: '#ff2a3a', eye: '#ff4a55', energy: '#ff2a3a', halo: '#8a0a1e', effect: '#ff2a3a',
  },
  {
    id: 'asterion',
    label: 'Asterion',
    armor: '#9fb0a4', armorDark: '#1f3a30', undersuit: '#1a0f2a', steel: '#c7d2ca', steelDark: '#141a18',
    trim: '#8a4dff', glow: '#b06bff', eye: '#c890ff', energy: '#b06bff', halo: '#5a1fd0', effect: '#b06bff',
  },
  {
    id: 'solmir',
    label: 'Solmir',
    armor: '#ece6d8', armorDark: '#7d828c', undersuit: '#26262c', steel: '#f4f0e8', steelDark: '#30323a',
    trim: '#f6f2ea', glow: '#fff1e6', eye: '#ffd9c8', energy: '#fff4ec', halo: '#ff3a20', effect: '#ff5a3a',
  },
  {
    id: 'valenholm',
    label: 'Valenholm',
    armor: '#b8b2a2', armorDark: '#3f6b5a', undersuit: '#10201b', steel: '#d0ccbe', steelDark: '#1c2420',
    trim: '#4fa38a', glow: '#a8ff3a', eye: '#c8ff6a', energy: '#a8ff3a', halo: '#3fa010', effect: '#a8ff3a',
  },
  {
    id: 'void_cold',
    label: 'Void Cold',
    armor: '#d8e6f0', armorDark: '#2c3a52', undersuit: '#0e1420', steel: '#eef4f8', steelDark: '#1a2230',
    trim: '#6a7a90', glow: '#6fe8ff', eye: '#a8f4ff', energy: '#6fe8ff', halo: '#2a7bff', effect: '#6fe8ff',
  },
];

/** Palettes for each character with a rigged model; all have the same count. */
export const FIGHTER_PALETTES: Readonly<Record<string, readonly FighterPalette[]>> = {
  vanguard: VANGUARD_PALETTES,
  duelist: DUELIST_PALETTES,
};

export function resolveFighterPalette(characterId: string, index: number): FighterPalette {
  const palettes = FIGHTER_PALETTES[characterId] ?? VANGUARD_PALETTES;
  const count = palettes.length;
  return palettes[((Math.trunc(index) % count) + count) % count];
}
