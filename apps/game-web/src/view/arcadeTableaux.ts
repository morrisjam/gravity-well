import type { Winner } from './arcadeStories';

// Paper theatre in a 640 × 520 aperture. Only these authored shapes go into the SVG.
// The playback clock also drives the sound cues, so a background tab can't desync a reveal.
const ink = '#050815';
const repeat = (n: number, draw: (i: number) => string) => Array.from({ length: n }, (_, i) => draw(i)).join('');
const halo = (x: number, y: number, r: number) =>
  `<circle cx="${x}" cy="${y}" r="${r}" fill="url(#arc-light)"/>`;
const star = (x: number, y: number, r: number) =>
  `<g transform="translate(${x} ${y}) scale(${r})">${halo(0, 0, 5)}
    <path fill="white" d="M0 -3L.38 -.4 2 0 .38 .4 0 3 -.38 .4 -2 0 -.38 -.4Z"/></g>`;
const wave = (name: string, x: number, y: number, squeeze = 1) =>
  `<g transform="translate(${x} ${y}) scale(1 ${squeeze})">
    <circle data-part="${name}" fill="none" stroke="currentColor" stroke-width="2" r="1"/></g>`;
const water = (y: number) => `<g transform="translate(0 ${y})">
  <path d="M-300 0H940V400H-300Z" fill="${ink}" opacity=".88"/>
  ${repeat(42, i => `<path stroke="currentColor" opacity=".${1 + i % 4}" d="M${i * 73 % 720 - 60} ${i * i % 160}h${12 + i * 29 % 92}"/>`)}
</g>`;

const watch = `
  ${halo(320, 239, 240)}
  <circle cx="320" cy="239" r="115" fill="none" stroke="currentColor" opacity=".5"/>
  <circle cx="320" cy="239" r="98" fill="currentColor" opacity=".76"/>
  <path fill="${ink}" d="M-300 372L160 308 223 340 280 327 448 369 900 290V600H-300Z"/>
  <g fill="${ink}">
    ${repeat(2, i => `<g transform="translate(${640 * i} 0) scale(${1 - 2 * i} 1)">
      <path d="M35 400V125L76 111 88 24 100 105 145 98V350H120V168Q93 107 66 168V400ZM158 345V186L177 152 190 140 184 350Z"/>
      <path d="M128 223Q194 83 270 96Q200 105 140 278Z"/>
      <path fill="currentColor" opacity=".6" d="M146 105V325L151 109ZM189 165L184 330 191 268Z"/>
    </g>`)}
    <path d="M272 360L302 334 312 225 279 217 280 209 312 212 317 170 323 170 328 212 360 209 361 217 328 225 338 334 368 360Z"/>
  </g>
  <g data-part="plate">
    <path fill="${ink}" stroke="currentColor" d="M-100 306L202 378H438L740 306V570H-100Z"/>
    ${repeat(8, i => `<path fill="none" stroke="currentColor" opacity=".28" d="M-10 ${335 + i * 14}l218 56H432l218 -56"/>`)}
    <path fill="${ink}" stroke="currentColor" d="M230 407L254 383H386L410 407 386 431H254Z"/>
    ${repeat(2, i => `<g data-part="lamp${i}">${star(290 + i * 60, 407, 9)}</g>`)}
  </g>
  ${wave('call1', 320, 210)}${wave('call2', 320, 210)}
  ${wave('reply1', 290, 407)}${wave('reply2', 350, 407)}`;

const toll = `
  ${repeat(7, i => `<path fill="none" stroke="${ink}" stroke-width="16" d="M${-5 + i * 100} 366V85q0 -50 25 -79q25 29 25 79V366"/>`)}
  ${halo(320, 177, 230)}
  <path fill="${ink}" stroke="currentColor" stroke-width="3" d="M314 -80H326V52Q387 68 388 148Q392 198 427 224Q320 244 213 224Q248 198 252 148Q253 68 314 52Z"/>
  <path stroke="currentColor" fill="none" d="M264 114Q320 130 376 114M234 211Q320 225 406 211M226 217Q320 231 414 217"/>
  <g data-part="clapper"><path d="M320 151V258" stroke="currentColor" stroke-width="7"/><circle cx="320" cy="261" r="16"/></g>
  <path d="M266 155Q320 103 374 155Q320 207 266 155" fill="${ink}" stroke="currentColor"/>
  <path d="M266 155Q320 178 374 155" stroke="currentColor" fill="none"/>
  ${water(300)}
  <path d="M217 328Q270 371 265 419Q274 467 320 480Q366 467 375 419Q370 371 423 328Q320 304 217 328Z" opacity=".18"/>
  <g data-part="eye">${halo(320, 390, 162)}
    <path d="M211 390Q320 291 429 390Q320 489 211 390"/>
    <circle cx="320" cy="390" r="44" fill="${ink}"/><circle cx="320" cy="390" r="35" stroke="currentColor" fill="none"/>
    ${star(320, 390, 15)}
  </g>
  ${wave('deep', 320, 390, .53)}${wave('pool', 320, 300, .17)}`;

const catchScene = `
  ${repeat(3, i => `<g transform="translate(${[92, 180, 534][i]} ${[109, 195, 142][i]})">
    ${halo(0, 0, 80)}<path fill="#ffae6c" d="M-4 0Q-20 -26 14 -56L7 -20 16 -33 5 0Z"/>
    <path fill="${ink}" d="M-6 0H6L34 232H-34ZM-53 114H53V135H-53Z"/>
    <path fill="none" stroke="currentColor" opacity=".4" d="M-8 45L13 84H-13L11 45H-8ZM-66 116H66"/>
  </g>`)}
  ${water(342)}
  <clipPath id="arc-oil"><path d="M0 -100H640V447Q320 475 0 447Z"/></clipPath>
  <g clip-path="url(#arc-oil)">
  <g data-part="glove" stroke="currentColor" stroke-width="2" fill="${ink}">
    <path d="M264 650L267 351 225 307 211 248 225 225 260 270 332 254 352 193 381 181 404 265 368 345 378 650Z"/>
    <path d="M249 332L354 348 383 329 381 370 354 388 253 369ZM258 395L357 413 380 398 378 432 354 448 260 430Z"/>
    <path d="M226 226L246 249 229 268 210 247Z"/>
    <path d="M275 358L339 368" stroke-width="6"/>
  </g>
  <g data-part="arm">
    <path fill="#364259" stroke="#ffe4bd" stroke-width="2" d="M200 -122L329 -144 334 176 353 212 334 279 295 302 260 275 244 246 265 205Z"/>
    <path fill="${ink}" d="M215 -90L257 -90 297 176 271 195ZM307 201L330 179 338 211 318 258Z"/>
    ${repeat(5, i => `<path stroke="#ffe4bd" opacity=".65" d="M${247 + i * 3} ${96 + i * 15}l80 -20"/>`)}
  </g>
  <g data-part="grip">
    ${repeat(4, i => `<g transform="translate(${i * 4} ${i * 25})">
      <path fill="${ink}" stroke="currentColor" stroke-width="2" d="M382 184L342 177 294 187 274 201 295 208 347 202 380 212 396 199Z"/>
      <path fill="currentColor" opacity=".5" d="M376 188L344 181 352 191 381 196ZM309 185L315 201 319 198Z"/>
    </g>`)}
  </g>
  </g>
  <ellipse cx="320" cy="461" rx="115" ry="8" fill="none" stroke="currentColor" opacity=".55"/>
  ${wave('slick', 320, 461, .18)}${wave('wake', 320, 461, .18)}
  <g data-part="snap">${star(289, 205, 23)}</g>`;

const paths = ['M320 420Q294 178 94 120', 'M320 420Q233 267 320 65', 'M320 420Q543 285 510 168'];
const tomorrow = `
  ${repeat(4, i => `<circle cx="320" cy="420" r="${100 * (i + 1)}" fill="none" stroke="currentColor" opacity=".36" stroke-dasharray="1 6"/>`)}
  <g data-part="future">
    ${paths.map((d, i) => `<path data-part="road${i}" d="${d}" pathLength="1" stroke="currentColor" stroke-width="3" fill="none" stroke-dasharray="1 1"/>`).join('')}
    ${star(94, 120, 9)}${star(320, 65, 9)}${star(510, 168, 9)}
  </g>
  <g data-part="blindfold" fill="${ink}">
    <path d="M-240 277L150 142 517 159 891 8 634 191 211 207Z"/>
    <path d="M963 296L510 135 98 170 -100 40 87 217 485 192Z"/>
  </g>
  <path data-part="choice" d="M320 420Q294 296 60 302" pathLength="1" stroke="white" stroke-width="3" fill="none" stroke-dasharray="1 1"/>
  <g data-part="pilot">${star(320, 420, 16)}</g>`;

const silence = `
  ${halo(320, 325, 229)}
  <circle cx="320" cy="325" r="123" fill="${ink}" stroke="currentColor"/>
  <g transform="rotate(-15 320 325)">
    ${repeat(5, i => `<ellipse cx="320" cy="325" rx="${171 + i * 21}" ry="${19 + i * 6}" fill="none" opacity=".${8 - i}" stroke="currentColor"/>`)}
  </g>
  ${repeat(3, i => `<g data-part="ship${i}">
    <path fill="${ink}" stroke="currentColor" d="M-11 9L0 -30 11 9 5 5 0 13 -5 5Z"/>
    <path fill="currentColor" d="M-3 14H3L0 88Z"/>${star(0, 14, 4)}
  </g>`)}
  ${wave('voice', 320, 325)}${wave('after', 320, 325)}
  <g data-part="ember">${star(320, 325, 11)}</g>`;

const art = { vanguard: watch, bell: toll, abyssal: catchScene, void_seer: tomorrow, duelist: silence };
const fraction = (n: number) => Math.max(0, Math.min(1, n));

export function makeTableau(host: HTMLElement, id: Winner) {
  host.innerHTML = `<svg viewBox="0 0 640 520" fill="currentColor" aria-hidden="true">
    <defs><radialGradient id="arc-light">
      <stop stop-color="currentColor"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/>
    </radialGradient></defs>
    ${repeat(68, i => `<circle cx="${i * 127 % 637}" cy="${i * i * 43 % 507}" r="${.4 + i % 3 * .45}" opacity=".6"/>`)}
    ${art[id]}</svg>`;
  const parts = new Map(Array.from(host.querySelectorAll<SVGElement>('[data-part]'), el => [el.dataset.part!, el]));
  const set = (part: string, attr: string, value: string | number) => parts.get(part)!.setAttribute(attr, String(value));
  const move = (part: string, x: number, y: number) => set(part, 'transform', `translate(${x} ${y})`);
  const fade = (part: string, n: number) => set(part, 'opacity', fraction(n));

  return (t: number) => {
    const progress = (at: number, length: number) => fraction((t - at) / length);
    const ripple = (part: string, at: number, length: number) => {
      const p = progress(at, length);
      set(part, 'r', 5 + 288 * p);
      fade(part, p === 0 ? 0 : 1 - p);
    };
    switch (id) {
      case 'vanguard':
        ripple('call1', 3.4, 2.4);
        ripple('call2', 4, 2.4);
        ripple('reply1', 8.65, 3);
        ripple('reply2', 9.25, 3);
        fade('lamp0', progress(8.65, .15));
        fade('lamp1', progress(9.25, .15));
        move('plate', 0, 84 * (1 - progress(0, 3)));
        break;
      case 'bell':
        set('clapper', 'transform', `rotate(${20 * Math.sin(t * 3) * (1 - progress(2.4, .85))} 320 151)`);
        set('eye', 'transform', `translate(320 390) scale(1 ${progress(6.4, 1.6)}) translate(-320 -390)`);
        ripple('deep', 6.4, 3.1);
        ripple('pool', 7.5, 4);
        break;
      case 'abyssal': {
        const pull = progress(6.9, .6) ** 2 * 60;
        const rise = 302 * (1 - progress(.5, 3.1)) + pull;
        move('glove', 0, rise);
        const open = 1 - progress(6.35, .25);
        set('grip', 'transform', `translate(0 ${rise}) rotate(${open * 78} 372 219)`);
        move('arm', 0, -340 * (1 - progress(3.5, 2.8)) + pull);
        fade('snap', progress(6.55, .05) - progress(6.6, .42));
        ripple('slick', 1.1, 4);
        ripple('wake', 7.2, 3.2);
        break;
      }
      case 'void_seer': {
        for (let i = 0; i < 3; i++) set('road' + i, 'stroke-dashoffset', 1 - progress(.7 * i, 1.5));
        fade('future', 1 - progress(4.3, 1.2));
        move('blindfold', 0, -310 * (1 - progress(3.8, 1.2)));
        const p = progress(9.7, 2.6);
        set('choice', 'stroke-dashoffset', 1 - p);
        const path = parts.get('choice') as SVGPathElement;
        const tip = path.getPointAtLength(path.getTotalLength() * p);
        move('pilot', tip.x - 320, tip.y - 420);
        break;
      }
      case 'duelist':
        for (let i = 0; i < 3; i++) {
          const p = progress([0, 3.8, 8.7][i], 2.4);
          move('ship' + i, [165, 475, 320][i], 245 - 395 * p * p);
          fade('ship' + i, 1 - p ** 3);
        }
        ripple('voice', 6.6, 3);
        ripple('after', 11.9, 3.1);
        fade('ember', progress(3.8, .5) - progress(4.6, 1) + progress(11.9, .4) - progress(13, 1.7));
    }
  };
}
