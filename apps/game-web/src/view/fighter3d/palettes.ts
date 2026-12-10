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

// The Abyssal (art/reference/abyssal/README.md): gunmetal and blackened steel plate, dark
// segmented tentacle sleeves and a bioluminescent glow, kept clear of Vanguard's gold and
// the Hollow's ember by default. Deep-sea colourways, each glow bright enough to read
// against the purple well. Roles: armor the mantle plate, armorDark the blackened plate,
// undersuit the tentacle sleeves and soft core, steel the hooks and clubs, steelDark the
// collars, trim the etched crest, glow the seams, eye the lenses, energy and halo the jets.
export const ABYSSAL_PALETTES: readonly FighterPalette[] = [
  {
    id: 'abyssal',
    label: 'Abyssal',
    armor: '#59636e', armorDark: '#2c323a', undersuit: '#141b1f', steel: '#aab3bb', steelDark: '#383f48',
    trim: '#a3b8b6', glow: '#2cf0b0', eye: '#62ffc6', energy: '#3df5c0', halo: '#12b88e', effect: '#2cf0b0',
  },
  {
    id: 'leviathan',
    label: 'Leviathan',
    armor: '#6b5a45', armorDark: '#33291f', undersuit: '#1a130d', steel: '#c4b49a', steelDark: '#3d3226',
    trim: '#d9a441', glow: '#ffb347', eye: '#ffd27a', energy: '#ffc04d', halo: '#e07b12', effect: '#ffb347',
  },
  {
    id: 'kraken',
    label: 'Kraken',
    armor: '#6e2a2e', armorDark: '#3a1418', undersuit: '#1c0a0c', steel: '#c9b8a8', steelDark: '#3b2a2a',
    trim: '#e8c07a', glow: '#ff5a4a', eye: '#ff8a6a', energy: '#ff6a50', halo: '#c42a1a', effect: '#ff5a4a',
  },
  {
    id: 'trench',
    label: 'Trench',
    armor: '#3c4a5e', armorDark: '#1e2632', undersuit: '#0c1118', steel: '#9fb0c4', steelDark: '#2a3442',
    trim: '#7fa8d8', glow: '#4fb8ff', eye: '#9ad8ff', energy: '#5ac8ff', halo: '#1a6fe0', effect: '#4fb8ff',
  },
  {
    id: 'bone_reef',
    label: 'Bone Reef',
    armor: '#d4ccbc', armorDark: '#8a8274', undersuit: '#2a2420', steel: '#ece6da', steelDark: '#4a443c',
    trim: '#e88a8a', glow: '#ff7a9a', eye: '#ffb0c0', energy: '#ff8aa8', halo: '#e0406a', effect: '#ff7a9a',
  },
  {
    id: 'lure',
    label: 'Lure',
    armor: '#2e3238', armorDark: '#15181c', undersuit: '#08090b', steel: '#8e969e', steelDark: '#24282e',
    trim: '#c8d86a', glow: '#e4ff4a', eye: '#f0ff8a', energy: '#dcff3a', halo: '#8ac000', effect: '#e4ff4a',
  },
];

// The Void Seer (art/reference/void_seer/README.md): dark bottle-green armour with violet
// seams, eye and talon, from the model's own colours. The other names are working
// colour names, not houses. Roles: armor the plate, armorDark the cuirass and helm shadows,
// undersuit the body under the plate, steel the claws and toe caps, steelDark the joints,
// trim the engraved crests, glow the seams and vane veins, eye the great eye, energy the
// talon and halo its glow and the vanes' membranes.
export const VOID_SEER_PALETTES: readonly FighterPalette[] = [
  {
    id: 'void_seer',
    label: 'Void Seer',
    armor: '#2d4a3a', armorDark: '#18291f', undersuit: '#0d1411', steel: '#aeb8b2', steelDark: '#262d29',
    trim: '#97a89d', glow: '#9d4dff', eye: '#b066ff', energy: '#c8a0ff', halo: '#7a33ff', effect: '#9d4dff',
  },
  {
    id: 'pale',
    label: 'Pale',
    armor: '#cfd2c8', armorDark: '#7d8478', undersuit: '#1c1f24', steel: '#e6e8e2', steelDark: '#3a3e44',
    trim: '#8f9a92', glow: '#5ae0ff', eye: '#9af0ff', energy: '#8aeaff', halo: '#2a9cff', effect: '#5ae0ff',
  },
  {
    id: 'blood_moon',
    label: 'Blood Moon',
    armor: '#4a1c22', armorDark: '#2a0e12', undersuit: '#12080a', steel: '#b9aaa6', steelDark: '#3a2a2a',
    trim: '#a88a7a', glow: '#ff3a3a', eye: '#ff6a5a', energy: '#ff7a6a', halo: '#c01020', effect: '#ff3a3a',
  },
  {
    id: 'viper',
    label: 'Viper',
    armor: '#3a4a1c', armorDark: '#1f2a0e', undersuit: '#0e1208', steel: '#c0c8a8', steelDark: '#2e3424',
    trim: '#a8b878', glow: '#c8ff3a', eye: '#e0ff7a', energy: '#dcff7a', halo: '#78c010', effect: '#c8ff3a',
  },
  {
    id: 'gilded',
    label: 'Gilded',
    armor: '#1c1a24', armorDark: '#0e0d14', undersuit: '#08080c', steel: '#d8c8a0', steelDark: '#3a3428',
    trim: '#c8a050', glow: '#ffc040', eye: '#ffe08a', energy: '#ffd880', halo: '#e08a10', effect: '#ffc040',
  },
  {
    id: 'ashen',
    label: 'Ashen',
    armor: '#5a5c60', armorDark: '#2e3034', undersuit: '#141518', steel: '#c8cacc', steelDark: '#303236',
    trim: '#9a9ca0', glow: '#ff5ad8', eye: '#ff9ae8', energy: '#ff9ae8', halo: '#c02aa8', effect: '#ff5ad8',
  },
];

// The Bell (art/reference/bell/README.md): blackened iron plate, bronze bands and a pale
// white-gold accent kept clear of Vanguard's amber, from the model's own colours. The other
// five are placeholder colourways; their names and colours are James's call. Roles: armor
// the plate, lids and spires, armorDark the bronze bands, brow and gallery, undersuit the
// eyeball, the mouth's dark and the cables, steel the straps, chains and rims, steelDark the
// spine and frames, trim the crests, glow the mouth light, eye the iris ring, energy the iris
// core and shard cores, halo the shard shells and the censer flames.
export const BELL_PALETTES: readonly FighterPalette[] = [
  {
    id: 'bell',
    label: 'Carillon',
    armor: '#3d4049', armorDark: '#5f4b32', undersuit: '#121216', steel: '#8a8983', steelDark: '#2a2b31',
    trim: '#b09a66', glow: '#ffd98a', eye: '#ffe29a', energy: '#fff1c8', halo: '#ffd98a', effect: '#ffd98a',
  },
  {
    id: 'alt_2',
    label: 'Alt 2',
    armor: '#c9ccd2', armorDark: '#6f7680', undersuit: '#15181d', steel: '#e4e6ea', steelDark: '#383c44',
    trim: '#9aa6b4', glow: '#8ad8ff', eye: '#b8ecff', energy: '#e2f6ff', halo: '#5ab8ff', effect: '#8ad8ff',
  },
  {
    id: 'alt_3',
    label: 'Alt 3',
    armor: '#3a1e22', armorDark: '#6a2a24', undersuit: '#100809', steel: '#b8a8a2', steelDark: '#33262a',
    trim: '#b08060', glow: '#ff6a4a', eye: '#ff9a7a', energy: '#ffd0c0', halo: '#e03a2a', effect: '#ff6a4a',
  },
  {
    id: 'alt_4',
    label: 'Alt 4',
    armor: '#2f4a44', armorDark: '#4f7a68', undersuit: '#0c1412', steel: '#a8b8b0', steelDark: '#24302c',
    trim: '#8ab8a0', glow: '#7affc8', eye: '#aaffde', energy: '#e0fff2', halo: '#3ad8a0', effect: '#7affc8',
  },
  {
    id: 'alt_5',
    label: 'Alt 5',
    armor: '#d8d0c0', armorDark: '#8a7a5a', undersuit: '#1a1814', steel: '#f0ece2', steelDark: '#4a4438',
    trim: '#c8b080', glow: '#ffb84a', eye: '#ffd08a', energy: '#fff0d0', halo: '#e8901a', effect: '#ffb84a',
  },
  {
    id: 'alt_6',
    label: 'Alt 6',
    armor: '#1c1a24', armorDark: '#3a2a4a', undersuit: '#08080c', steel: '#a8a0b8', steelDark: '#26222e',
    trim: '#9080b0', glow: '#c08aff', eye: '#dab8ff', energy: '#f0e4ff', halo: '#8a4aff', effect: '#c08aff',
  },
];

/** Palettes for each character with a rigged model; all have the same count. */
export const FIGHTER_PALETTES: Readonly<Record<string, readonly FighterPalette[]>> = {
  vanguard: VANGUARD_PALETTES,
  duelist: DUELIST_PALETTES,
  abyssal: ABYSSAL_PALETTES,
  void_seer: VOID_SEER_PALETTES,
  bell: BELL_PALETTES,
};

export function resolveFighterPalette(characterId: string, index: number): FighterPalette {
  const palettes = FIGHTER_PALETTES[characterId] ?? VANGUARD_PALETTES;
  const count = palettes.length;
  return palettes[((Math.trunc(index) % count) + count) % count];
}
