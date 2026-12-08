// The Gravity Well logo: the well mark (perspective rings sinking into a white-hot core)
// beside the wordmark, set live in Syncopate so it scales crisply. Direction "Event
// Horizon"; the mark is also public/assets/brand/gravity-well-mark.svg.
//
// The rings share one axis through the core, so the mark centres on the point of the cone.
// Live, each ring carries glints that orbit it, neighbours turning opposite ways and the
// inner rings faster, and a pulse of light leaves the core and climbs the rings (styles.css).

/** Each ring, outermost first: centre height, radius, stroke width and opacity. */
const RINGS: ReadonlyArray<readonly [number, number, number, number]> = [
  [34, 46, 2.2, 0.55], [40, 36, 2.4, 0.7], [46, 27, 2.6, 0.82],
  [51, 19, 2.8, 0.92], [55, 12, 3, 1], [58, 6, 3.2, 1],
];
const AXIS_X = 50;
const CORE_Y = 59;
/** Ring height over width: the tilt of the well. */
const RING_ASPECT = 0.34;

export function createWellMark(): SVGSVGElement {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('viewBox', '0 10 100 60');
  svg.setAttribute('class', 'gw-mark');
  svg.setAttribute('aria-hidden', 'true');
  const halo = document.createElementNS(ns, 'ellipse');
  halo.setAttribute('class', 'gw-mark-halo');
  halo.setAttribute('cx', String(AXIS_X));
  halo.setAttribute('cy', String(CORE_Y - 4));
  halo.setAttribute('rx', '22');
  halo.setAttribute('ry', '12');
  svg.appendChild(halo);
  RINGS.forEach(([cy, rx, width, opacity], index) => {
    const ring = document.createElementNS(ns, 'g');
    ring.setAttribute('class', 'gw-mark-ring');
    // Counted from the core outwards, so the pulse climbs and the spin alternates from it.
    ring.style.setProperty('--ring', String(RINGS.length - 1 - index));
    ring.setAttribute('opacity', String(opacity));
    for (const part of ['gw-mark-band', 'gw-mark-glint']) {
      const ellipse = document.createElementNS(ns, 'ellipse');
      ellipse.setAttribute('class', part);
      ellipse.setAttribute('cx', String(AXIS_X));
      ellipse.setAttribute('cy', String(cy));
      ellipse.setAttribute('rx', String(rx));
      ellipse.setAttribute('ry', (rx * RING_ASPECT).toFixed(1));
      ellipse.setAttribute('stroke-width', String(width));
      ellipse.setAttribute('pathLength', '100');
      ring.appendChild(ellipse);
    }
    svg.appendChild(ring);
  });
  const core = document.createElementNS(ns, 'circle');
  core.setAttribute('class', 'gw-mark-core');
  core.setAttribute('cx', String(AXIS_X));
  core.setAttribute('cy', String(CORE_Y));
  core.setAttribute('r', '2.6');
  svg.appendChild(core);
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
