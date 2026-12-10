// Palette names for menus, kept apart from the colour data in palettes.ts so the start
// menu doesn't pull the full palette table into the initial bundle. palettes.test.ts
// checks the lists stay in step. Every rigged character has the same number of palettes,
// so one index picks a colourway for whichever character a seat plays.
export const FIGHTER_PALETTE_LABELS: Readonly<Record<string, readonly string[]>> = {
  vanguard: ['Vanguard', 'Ivory Sentinel', 'Crimson Oath', 'Obsidian', 'Verdant', 'Frost'],
  duelist: ['Hollow', 'Drakos', 'Asterion', 'Solmir', 'Valenholm', 'Void Cold'],
  abyssal: ['Abyssal', 'Leviathan', 'Kraken', 'Trench', 'Bone Reef', 'Lure'],
  void_seer: ['Void Seer', 'Pale', 'Blood Moon', 'Viper', 'Gilded', 'Ashen'],
  // Placeholders: the Bell's colourway names are still to be chosen.
  bell: ['Carillon', 'Alt 2', 'Alt 3', 'Alt 4', 'Alt 5', 'Alt 6'],
};

export const FIGHTER_PALETTE_COUNT = FIGHTER_PALETTE_LABELS.vanguard.length;

function wrap(index: number): number {
  return ((Math.trunc(index) % FIGHTER_PALETTE_COUNT) + FIGHTER_PALETTE_COUNT) % FIGHTER_PALETTE_COUNT;
}

/** Menu label for a palette index: each rigged character's name for it. */
export function fighterPaletteLabel(index: number): string {
  return Object.values(FIGHTER_PALETTE_LABELS).map((labels) => labels[wrap(index)]).join(' / ');
}
