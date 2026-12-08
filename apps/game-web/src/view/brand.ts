// The Gravity Well logo: the well mark (perspective rings sinking into a white-hot core)
// beside the wordmark, set live in Syncopate so it scales crisply. Direction "Event
// Horizon"; the mark is also public/assets/brand/gravity-well-mark.svg.

const RINGS: ReadonlyArray<readonly [number, number, number, number, number]> = [
  [0, 34, 46, 2.2, 0.55], [0.8, 40, 36, 2.4, 0.7], [1.6, 46, 27, 2.6, 0.82],
  [2.2, 51, 19, 2.8, 0.92], [2.6, 55, 12, 3, 1], [2.8, 58, 6, 3.2, 1],
];

export function createWellMark(): SVGSVGElement {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 10 100 60');
  svg.setAttribute('class', 'gw-mark');
  svg.setAttribute('aria-hidden', 'true');
  const group = document.createElementNS(ns, 'g');
  for (const [dx, cy, rx, width, opacity] of RINGS) {
    const ring = document.createElementNS(ns, 'ellipse');
    ring.setAttribute('cx', String(50 + dx));
    ring.setAttribute('cy', String(cy));
    ring.setAttribute('rx', String(rx));
    ring.setAttribute('ry', (rx * 0.34).toFixed(1));
    ring.setAttribute('stroke-width', String(width));
    ring.setAttribute('opacity', String(opacity));
    group.appendChild(ring);
  }
  const core = document.createElementNS(ns, 'circle');
  core.setAttribute('cx', '52.8');
  core.setAttribute('cy', '59');
  core.setAttribute('r', '2.6');
  svg.append(group, core);
  return svg;
}

/** The full logo: the mark above the wordmark. The wordmark text stays readable to screen readers. */
export function createLogo(className = ''): HTMLDivElement {
  const logo = document.createElement('div');
  logo.className = `gw-logo ${className}`.trim();
  const word = document.createElement('div');
  word.className = 'gw-wordmark';
  word.textContent = 'Gravity Well';
  logo.append(createWellMark(), word);
  return logo;
}
