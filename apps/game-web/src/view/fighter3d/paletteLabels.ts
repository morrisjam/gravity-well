// Palette names for menus, kept apart from the colour data in palettes.ts so the start
// menu doesn't pull the full palette table into the initial bundle. palettes.test.ts
// checks the two lists stay in step.
export const FIGHTER_PALETTE_LABELS: readonly string[] = ['Vanguard', 'Ivory Sentinel', 'Crimson Oath', 'Obsidian', 'Verdant', 'Frost'];

export const FIGHTER_PALETTE_COUNT = FIGHTER_PALETTE_LABELS.length;

export function fighterPaletteLabel(index: number): string {
  const count = FIGHTER_PALETTE_LABELS.length;
  return FIGHTER_PALETTE_LABELS[((Math.trunc(index) % count) + count) % count];
}
