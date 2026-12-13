import type { PlayerId, PlayerRenderSnapshot, RenderSnapshot } from '../sim/types';
import { CHARACTER_BY_ID } from '../sim/characters';
import { DUNK_RECOVERY_FUEL_FRACTION } from '../sim/constants';
import { detectOutcomes, type FighterOutcome, type OutcomeFrame } from './fighter3d/outcomes';
import type { RoundIntroCall } from './roundCeremony';

// The Event Horizon match HUD: each fighter's portrait in a bottom corner, ringed by its
// fuel and orbited by its launch breaks, the round count top centre, and a glowing callout
// when something big lands. Portraits play like live broadcasts (grain, scanlines, a
// rolling interference band, tearing on a hit) and change expression with the fight.

export type PilotExpression = 'focused' | 'straining' | 'fierce' | 'hurt' | 'desperate' | 'shocked' | 'triumphant' | 'defeated';

interface PilotProfile {
  /** Shown under the name: the pilot's house, or what the fighter is. */
  subtitle: string;
  /** Folder under /assets/pilots/, or null for a fighter with no pilot portraits yet. */
  folder: string | null;
  /** Expressions with their own drawn portrait; the rest treat the stand-in. */
  drawn: readonly PilotExpression[];
}

const ALL_EXPRESSIONS: readonly PilotExpression[] = ['focused', 'straining', 'fierce', 'hurt', 'desperate', 'shocked', 'triumphant', 'defeated'];

// Drawn sets: Shinkawa-style ink portraits generated with Seedream 5.5 (Higgsfield for
// Vanguard and the Hollow, ElevenLabs for the Abyssal's pilot), sources and provenance in
// art/reference/portraits/generated/.
const PILOTS: Readonly<Record<string, PilotProfile>> = {
  vanguard: { subtitle: 'Valenholm', folder: 'vanguard', drawn: ALL_EXPRESSIONS },
  duelist: { subtitle: 'The Hollow', folder: 'duelist', drawn: ALL_EXPRESSIONS },
  // The heavyset pilot from the concept doc (James, 2026-12-09). His house is undecided.
  abyssal: { subtitle: 'Grappler', folder: 'abyssal', drawn: ALL_EXPRESSIONS },
  // Drawn portraits approved by James (2026-12-09); its name and house are undecided.
  void_seer: { subtitle: 'Assassin', folder: 'void_seer', drawn: ALL_EXPRESSIONS },
  // The Bell's pilot, drawn portraits approved by James; her name and house are undecided.
  bell: { subtitle: 'Zoner', folder: 'bell', drawn: ALL_EXPRESSIONS },
};

/** One fuel segment per dunk survived: a dunk recovery costs this share of the tank. */
const FUEL_SEGMENTS = Math.max(3, Math.round(1 / DUNK_RECOVERY_FUEL_FRACTION));
const SEGMENT_GAP = 2.4;
const MAX_BREAKS = 3;
/** Break moons orbit the top of the ring, spread apart and clear of the name (degrees from 12 o'clock). */
const MOON_ANGLES = [-30, 0, 30];
const FIERCE_SECONDS = 0.9;
const SHOCKED_SECONDS = 0.7;
const GLITCH_SECONDS = 0.45;
const CALLOUT_SECONDS = 1.1;
/** Portrait images loading or loaded, by URL, held so their downloads finish. */
const preloadedPortraits = new Map<string, HTMLImageElement>();

const CALLOUTS: Partial<Record<FighterOutcome, string>> = {
  launch_hit: 'Launch',
  dunk_hit: 'Dunk',
  launch_break: 'Break',
  parried: 'Parry',
  clash: 'Clash',
};

// A guard can start a counter on the very tick that it deflects the attack.
// Keep one cue through that launch, including the frame it goes into recovery.
export function combatCallout(outcome: FighterOutcome, counterLaunch: boolean): string | undefined {
  if (counterLaunch && outcome === 'parried') return 'Counter';
  if (counterLaunch && outcome === 'launch_hit') return undefined;
  return CALLOUTS[outcome];
}

interface PilotView {
  root: HTMLDivElement;
  face: HTMLDivElement;
  fill: SVGCircleElement;
  moons: HTMLSpanElement[];
  name: HTMLDivElement;
  subtitle: HTMLDivElement;
  fuel: HTMLElement;
  characterId: string | null;
  expression: PilotExpression | null;
  fuelKey: string;
  fierceUntil: number;
  shockedUntil: number;
  glitchUntil: number;
}

export interface PilotCards {
  update(snapshot: RenderSnapshot): void;
  /** Round wins and the wins needed; `roundsToWin` 0 hides the round count. */
  setRounds(p1Wins: number, p2Wins: number, roundsToWin: number): void;
  /** The round-start call (roundCeremony.ts), or null for none. */
  setRoundCall(call: RoundIntroCall | null): void;
}

const SVG = 'http://www.w3.org/2000/svg';

function element<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, parent?: HTMLElement): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  parent?.appendChild(node);
  return node;
}

/** Dash pattern that lights `share` (0..1) of a ring split into FUEL_SEGMENTS. */
export function fuelRingDashes(share: number): string {
  const segment = 100 / FUEL_SEGMENTS;
  const lit = Math.max(0, Math.min(1, share)) * 100;
  const parts: number[] = [];
  for (let i = 0; i < FUEL_SEGMENTS; i += 1) {
    const on = Math.max(0, Math.min(segment - SEGMENT_GAP, lit - i * segment));
    parts.push(Number(on.toFixed(2)), Number((segment - on).toFixed(2)));
  }
  return parts.join(' ');
}

/** The expression a fighter's portrait should wear now. */
export function pilotExpression(
  own: Pick<PlayerRenderSnapshot, 'id' | 'fuel' | 'maxFuel' | 'helpless' | 'recovering' | 'boostActive' | 'superBoost'>,
  winner: PlayerId | null,
  timers: { fierce: boolean; shocked: boolean },
): PilotExpression {
  if (winner) return winner === own.id ? 'triumphant' : 'defeated';
  if (own.helpless > 0 || own.recovering > 0) return 'hurt';
  if (timers.shocked) return 'shocked';
  if (timers.fierce) return 'fierce';
  if (own.maxFuel > 0 && own.fuel / own.maxFuel <= 1 / FUEL_SEGMENTS) return 'desperate';
  if (own.boostActive || own.superBoost > 0) return 'straining';
  return 'focused';
}

function outcomeFrame(own: PlayerRenderSnapshot, opponent: PlayerRenderSnapshot, winner: PlayerId | null): OutcomeFrame {
  const fields = (player: PlayerRenderSnapshot) => ({
    launchFlash: player.launchFlash,
    breakFlash: player.breakFlash,
    helpless: player.helpless,
    recovering: player.recovering,
    parry: player.parry,
    presentationAction: player.presentationAction,
  });
  return { own: fields(own), opponent: fields(opponent), winner };
}

function createPilot(root: HTMLElement, side: 'p1' | 'p2'): PilotView {
  const card = element('div', `gw-pilot ${side}`, root);
  const ring = element('div', 'gw-ring', card);
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 100 100');
  svg.setAttribute('class', 'gw-fuel');
  const circle = (className: string, dashes: string): SVGCircleElement => {
    const node = document.createElementNS(SVG, 'circle');
    node.setAttribute('class', className);
    node.setAttribute('cx', '50');
    node.setAttribute('cy', '50');
    node.setAttribute('r', '45');
    node.setAttribute('pathLength', '100');
    node.setAttribute('stroke-dasharray', dashes);
    svg.appendChild(node);
    return node;
  };
  circle('gw-fuel-track', `${(100 / FUEL_SEGMENTS - SEGMENT_GAP).toFixed(2)} ${SEGMENT_GAP}`);
  const fill = circle('gw-fuel-fill', fuelRingDashes(1));
  ring.appendChild(svg);
  const face = element('div', 'gw-face', ring);
  element('div', 'gw-face-img', face);
  element('div', 'gw-face-tint', face);
  element('div', 'gw-face-grain', face);
  element('div', 'gw-face-scan', face);
  const moons = MOON_ANGLES.map((angle) => {
    const moon = element('span', 'gw-moon', ring);
    moon.style.setProperty('--gw-moon-angle', `${side === 'p1' ? angle : -angle}deg`);
    return moon;
  });
  const text = element('div', 'gw-pilot-text', card);
  const name = element('div', 'gw-pilot-name', text);
  const subtitle = element('div', 'gw-pilot-subtitle', text);
  const fuel = element('div', 'gw-pilot-fuel', text);
  return { root: card, face, fill, moons, name, subtitle, fuel, characterId: null, expression: null, fuelKey: '', fierceUntil: 0, shockedUntil: 0, glitchUntil: 0 };
}

function portraitUrl(profile: PilotProfile | undefined, expression: PilotExpression): string | null {
  if (!profile?.folder) return null;
  const file = profile.drawn.includes(expression) ? expression : 'standin';
  return `/assets/pilots/${profile.folder}/${file}.jpg`;
}

export function createPilotCards(root: HTMLElement): PilotCards {
  const views: Record<PlayerId, PilotView> = { P1: createPilot(root, 'p1'), P2: createPilot(root, 'p2') };
  const round = element('div', 'gw-round', root);
  const roundDots = { P1: element('div', 'gw-round-dots p1', round), P2: element('div', 'gw-round-dots p2', round) };
  const roundLabel = element('span', 'gw-round-label', round);
  round.insertBefore(roundLabel, roundDots.P2);
  const callout = element('div', 'gw-callout', root);
  const roundCall = element('div', 'gw-round-call', root);
  let roundCallKey = '';
  let calloutHideAt = 0;
  let roundsKey = '';
  let previous: Record<PlayerId, OutcomeFrame> | null = null;
  const counterLaunch = { P1: false, P2: false };
  let lastGameTime = -Infinity;

  function showCallout(text: string, side: 'p1' | 'p2', now: number): void {
    callout.textContent = text;
    callout.dataset.side = side;
    callout.classList.remove('show');
    void callout.offsetWidth;
    callout.classList.add('show');
    calloutHideAt = now + CALLOUT_SECONDS;
  }

  function setCharacter(view: PilotView, player: PlayerRenderSnapshot): void {
    if (view.characterId === player.characterId) return;
    view.characterId = player.characterId;
    view.expression = null;
    const profile = PILOTS[player.characterId];
    view.name.textContent = CHARACTER_BY_ID[player.characterId]?.displayName ?? player.characterId;
    view.subtitle.textContent = profile?.subtitle ?? '';
    view.root.dataset.character = player.characterId;
    // Warm the cache so expression swaps never flash empty. The images are kept, since a
    // collected Image cancels its download part way (a failed request in the smoke tests).
    for (const expression of profile?.drawn ?? []) {
      const url = portraitUrl(profile, expression)!;
      if (preloadedPortraits.has(url)) continue;
      const image = new Image();
      image.src = url;
      preloadedPortraits.set(url, image);
    }
  }

  function setExpression(view: PilotView, expression: PilotExpression): void {
    if (view.expression === expression) return;
    view.expression = expression;
    view.root.dataset.expression = expression;
    const profile = view.characterId ? PILOTS[view.characterId] : undefined;
    view.root.dataset.drawn = String(Boolean(profile?.drawn.includes(expression)));
    const url = portraitUrl(profile, expression);
    (view.face.firstElementChild as HTMLDivElement).style.backgroundImage = url ? `url("${url}")` : '';
  }

  return {
    setRoundCall(call: RoundIntroCall | null): void {
      const key = call ? `${call.kind}:${call.text}` : '';
      if (key === roundCallKey) return;
      roundCallKey = key;
      roundCall.classList.remove('show');
      if (!call) return;
      roundCall.textContent = call.text;
      roundCall.dataset.kind = call.kind;
      void roundCall.offsetWidth;
      roundCall.classList.add('show');
    },
    setRounds(p1Wins: number, p2Wins: number, roundsToWin: number): void {
      const key = `${p1Wins}:${p2Wins}:${roundsToWin}`;
      if (key === roundsKey) return;
      roundsKey = key;
      round.hidden = roundsToWin <= 0;
      roundLabel.textContent = `Round ${Math.min(p1Wins + p2Wins + 1, roundsToWin * 2 - 1)}`;
      for (const [id, wins] of [['P1', p1Wins], ['P2', p2Wins]] as const) {
        roundDots[id].replaceChildren(...Array.from({ length: Math.max(0, roundsToWin) }, (_, i) => {
          const dot = document.createElement('b');
          if (i < wins) dot.className = 'won';
          return dot;
        }));
      }
    },

    update(snapshot: RenderSnapshot): void {
      const now = performance.now() / 1000;
      // A rewind or seek starts the outcome history afresh rather than reading it as events.
      if (snapshot.gameTime < lastGameTime || snapshot.gameTime - lastGameTime > 0.5) {
        previous = null;
        counterLaunch.P1 = counterLaunch.P2 = false;
        callout.classList.remove('show');
      }
      lastGameTime = snapshot.gameTime;
      const current = {
        P1: outcomeFrame(snapshot.players.P1, snapshot.players.P2, snapshot.winner),
        P2: outcomeFrame(snapshot.players.P2, snapshot.players.P1, snapshot.winner),
      };
      for (const id of ['P1', 'P2'] as const) {
        const view = views[id];
        const player = snapshot.players[id];
        setCharacter(view, player);
        if (previous) {
          for (const outcome of detectOutcomes(id, previous[id], current[id])) {
            if (outcome === 'launch_hit' || outcome === 'dunk_hit') view.fierceUntil = now + FIERCE_SECONDS;
            if (outcome === 'got_parried') view.shockedUntil = now + SHOCKED_SECONDS;
            if (outcome === 'launched' || outcome === 'dunked' || outcome === 'got_parried') view.glitchUntil = now + GLITCH_SECONDS;
            if (outcome === 'parried') counterLaunch[id] = player.presentationAction === 'launch';
            const text = combatCallout(outcome, counterLaunch[id]);
            // A clash is seen by both; call it once.
            if (text && (outcome !== 'clash' || id === 'P1')) showCallout(text, id === 'P1' ? 'p1' : 'p2', now);
          }
        }
        if (player.presentationAction !== 'launch') counterLaunch[id] = false;
        setExpression(view, pilotExpression(player, snapshot.winner, { fierce: now < view.fierceUntil, shocked: now < view.shockedUntil }));
        view.root.classList.toggle('glitch', now < view.glitchUntil);
        const share = player.maxFuel > 0 ? player.fuel / player.maxFuel : 0;
        const percent = Math.round(share * 100);
        const fuelKey = `${percent}`;
        if (fuelKey !== view.fuelKey) {
          view.fuelKey = fuelKey;
          view.fill.setAttribute('stroke-dasharray', fuelRingDashes(share));
          view.fuel.innerHTML = `${percent}<small>%</small>`;
          view.root.classList.toggle('empty', percent <= 0);
        }
        const breaks = Math.max(0, Math.min(MAX_BREAKS, Math.floor(player.launchBreaks)));
        view.moons.forEach((moon, i) => moon.classList.toggle('spent', i >= breaks));
      }
      previous = current;
      if (callout.classList.contains('show') && now >= calloutHideAt) callout.classList.remove('show');
    },
  };
}
