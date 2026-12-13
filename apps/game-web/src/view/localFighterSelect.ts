import { CHARACTER_BY_ID, SELECTABLE_CHARACTER_IDS, type CharacterId } from '../sim/characters';
import type { PlayerId, PlayersById } from '../sim/types';
import { FIGHTER_PALETTE_COUNT, FIGHTER_PALETTE_LABELS } from './fighter3d/paletteLabels';
import { pilotPortraitUrl } from './pilotPortraits';
import './localFighterSelect.css';

const SEATS = ['P1', 'P2'] as const;

// The ladder owns P2. Never mark the saved sparring opponent as a ladder pick.
export function fighterSelection(loadout: PlayersById<CharacterId>, arcade: boolean, palette: number | null) {
  const p2 = arcade ? null : loadout.P2;
  const mirror = loadout.P1 === p2;
  const colours = palette === null ? [] : SEATS.filter((seat) => seat === 'P1' || !arcade).map((seat) => {
    const index = seat === 'P2' && mirror ? (palette + 1) % FIGHTER_PALETTE_COUNT : palette;
    const label = FIGHTER_PALETTE_LABELS[loadout[seat]]?.[index] ?? index + 1;
    return `${seat} · ${label}`;
  });
  return {
    P1: loadout.P1,
    P2: p2,
    note: [mirror && 'Mirror match', colours.length && `3D colours in Settings   /   ${colours.join('   /   ')}`]
      .filter(Boolean).join('   •   '),
  };
}

function shortcut(label: string, choose: () => void): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = label;
  button.addEventListener('click', choose);
  // Keep native Tab/Enter/Space activation separate from the menu's row cursor.
  button.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') event.stopPropagation();
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      event.stopPropagation();
      const next = event.key === 'ArrowLeft' ? button.previousElementSibling : button.nextElementSibling;
      if (next instanceof HTMLButtonElement) next.focus();
    }
  });
  return button;
}

/** A direct-pick shortcut to the existing two selector rows. The menu owns the loadout. */
export function createLocalFighterSelect(panel: HTMLElement, choose: (seat: PlayerId, id?: CharacterId) => void) {
  let target: PlayerId = 'P1';
  const layout = panel.querySelector<HTMLElement>('.start-local-layout')!;
  const picker = document.createElement('div');
  picker.className = 'local-pick';
  picker.append('Choose fighter for');
  const switches = SEATS.map((seat) => {
    const button = shortcut(seat, () => {
      choose(seat);
      layout.scrollTop = 0;
    });
    button.dataset.seat = seat;
    button.setAttribute('aria-label', `Choose fighter for ${seat}`);
    picker.append(button);
    return button;
  });
  panel.querySelector('.start-panel-subtitle')!.replaceWith(picker);

  const strip = document.createElement('div');
  strip.className = 'local-faces';
  const cards = SELECTABLE_CHARACTER_IDS.map((id) => {
    const fighter = CHARACTER_BY_ID[id];
    const button = shortcut('', () => choose(target, id));
    button.dataset.fighter = id;
    const face = document.createElement('img');
    face.alt = '';
    face.src = pilotPortraitUrl(id, 'focused');
    const name = document.createElement('strong');
    name.textContent = fighter.displayName;
    const style = document.createElement('span');
    style.textContent = fighter.mechanicsTag;
    const markers = SEATS.map((seat) => {
      const marker = document.createElement('b');
      marker.dataset.seat = seat;
      marker.textContent = seat;
      return marker;
    });
    button.append(face, name, style, ...markers);
    strip.append(button);
    return { button, markers, fighter };
  });
  const description = document.createElement('div');
  description.className = 'local-style';
  description.setAttribute('aria-live', 'polite');
  strip.append(description);
  layout.prepend(strip);
  const note = document.createElement('div');
  note.className = 'local-colours';
  panel.querySelector('.start-local-roster')!.append(note);

  return {
    update(loadout: PlayersById<CharacterId>, arcade: boolean, palette: number | null) {
      const seat = panel.querySelector<HTMLElement>('.start-menu-row.active')?.dataset.seat;
      if (arcade || seat === 'P1') target = 'P1';
      else if (seat === 'P2') target = 'P2';
      const selection = fighterSelection(loadout, arcade, palette);
      switches[1].disabled = arcade;
      SEATS.forEach((seat, i) => switches[i].setAttribute('aria-pressed', String(target === seat)));
      for (const { button, markers, fighter } of cards) {
        SEATS.forEach((seat, i) => { markers[i].hidden = selection[seat] !== fighter.id; });
        button.setAttribute('aria-pressed', String(selection[target] === fighter.id));
        button.setAttribute('aria-label', `Pick ${fighter.displayName} for ${target}, ${fighter.mechanicsTag}`);
      }
      const active = CHARACTER_BY_ID[loadout[target]];
      const detail = `${target}  /  ${active.displayName}  ·  ${active.blurb}`;
      if (description.textContent !== detail) description.textContent = detail;
      note.hidden = !selection.note;
      note.textContent = selection.note;
    },
  };
}
