export const PILOT_EXPRESSIONS = [
  'focused', 'straining', 'fierce', 'hurt', 'desperate', 'shocked', 'triumphant', 'defeated',
] as const;

export type PilotExpression = typeof PILOT_EXPRESSIONS[number];

/** Keep the HUD, fighter picker and story scenes on the same artwork and cache keys. */
export function pilotPortraitUrl(fighter: string, expression: PilotExpression | 'standin'): string {
  return `./assets/pilots/${fighter}/${expression}.svg`;
}
