import { CHARACTER_BY_ID, type CharacterId } from '../sim/characters';
import { pilotPortraitUrl } from './pilotPortraits';

export const endings = {
  vanguard: {
    title: 'The night watch', ink: '#a0d9ff', portrait: 'focused',
    text: 'Two taps on the hull. The old signal for a change of watch. Vigil takes his hand off the lance and taps twice in reply.',
  },
  bell: {
    title: 'The second toll', ink: '#ffe1a1', portrait: 'shocked',
    text: 'Carillon holds the clapper still. Far beneath the cathedral pool, a bell answers the one she rang years ago.',
  },
  abyssal: {
    title: 'The catch', ink: '#84eadb', portrait: 'triumphant',
    text: 'A gauntlet breaks the surface of the oil. He reaches down to claim it. It takes him by the wrist.',
  },
  void_seer: {
    title: 'Tomorrow', ink: '#d7acff', portrait: 'triumphant',
    text: 'She ties the blindfold over her eyes and waits. For the first time in her life, she has to guess which way to turn.',
  },
  duelist: {
    title: 'An echo', ink: '#ffa88c', portrait: 'focused',
    text: 'The Houses leave. Long after the last ship has gone, the Hollow tries the two words again. Rest now.',
  },
} as const;

export function arcadeEnding(id: CharacterId): HTMLElement | null {
  if (!Object.prototype.hasOwnProperty.call(endings, id)) return null;
  const story = endings[id as keyof typeof endings];
  const panel = document.createElement('article');
  panel.className = 'arcade-ending';
  panel.style.setProperty('--ink', story.ink);
  const painting = document.createElement('img');
  painting.alt = '';
  painting.src = pilotPortraitUrl(id, story.portrait);
  const copy = document.createElement('div');
  const name = document.createElement('small');
  name.textContent = CHARACTER_BY_ID[id].displayName;
  const heading = document.createElement('h3');
  heading.textContent = story.title;
  const text = document.createElement('p');
  text.textContent = story.text;
  copy.append(name, heading, text);
  panel.append(painting, copy);
  return panel;
}
