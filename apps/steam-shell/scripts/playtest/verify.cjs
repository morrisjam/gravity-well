'use strict';

// Fixed diagnostic only. No IPC, preload, remote debugger or caller-supplied code.
async function exercise() {
  const wait = async (get, label) => {
    for (let i = 0; i < 150; i++) {
      const result = get();
      if (result) return result;
      await new Promise(resolve => setTimeout(resolve, 100));
    }
    throw new Error('Timed out at ' + label + ': ' + document.body.innerText.slice(0, 300));
  };
  const button = pattern => [...document.querySelectorAll('button')].find(
    b => b.offsetWidth && !b.disabled && pattern.test(b.textContent.trim()));
  const click = async pattern => (await wait(() => button(pattern), pattern)).click();
  const assets = document.documentElement.dataset;
  await wait(() => assets.assetPreloadState === 'ready', 'asset preload');
  if (window.require || window.process || window.gravityWellSteam) throw new Error('Unexpected bridge');
  await click(/^Enter$/);
  await wait(() => document.body.innerText.includes('Play offline.'), 'offline guest prompt');
  if (/sign (in|up)/i.test(document.body.innerText)) throw new Error('Account prompt in offline playtest');
  await click(/^Continue( as Guest)?$/);
  if (button(/^Online$/)) throw new Error('Online play enabled');
  await click(/^Settings$/);
  if (button(/^(Manage Account|Sign Out|Social)$/)) throw new Error('Online actions in offline settings');
  const volume = document.querySelector('[aria-label="Music volume"]');
  const read = () => volume.querySelector('.start-volume-value').textContent;
  const before = read();
  if (before === '70%') volume.click();
  const after = read();
  await click(/^Back$/);
  await click(/^Local$/);
  const faces = await wait(() => {
    const cards = [...document.querySelectorAll('.local-faces [data-fighter]')];
    return cards.length && cards.every(b => b.offsetWidth && b.querySelector('img').naturalWidth) && cards;
  }, 'portraits');
  const mode = button(/^Mode:/);
  for (let i = 0; i < 8 && mode.textContent !== 'Mode: Arcade Ladder'; i++) mode.click();
  if (mode.textContent !== 'Mode: Arcade Ladder') throw new Error('No Arcade Ladder');
  for (const face of faces) {
    face.click();
    if (face.getAttribute('aria-pressed') !== 'true') throw new Error('Pick failed');
  }
  const decoder = new OfflineAudioContext(1, 1, 44100);
  const decode = async id => {
    const audio = await fetch('/assets/audio/pilots/' + id + '.mp3');
    return (await decoder.decodeAudioData(await audio.arrayBuffer())).duration;
  };
  const voiceSeconds = await decode('01a');
  const endingSeconds = {};
  for (const id of ['v1', 'c1', 'a1', 's1', 'h1', 'h2']) {
    endingSeconds[id] = await decode('arc_' + id);
    if (endingSeconds[id] < 1) throw new Error('Missing ending recording ' + id);
  }
  const movie = await fetch('/assets/cinematics/opening.mp4', { headers: { Range: 'bytes=0-31' } });
  if (movie.status !== 206 || (await movie.arrayBuffer()).byteLength !== 32) throw new Error('Film range failed');
  await document.fonts.ready;
  const fonts = [...document.fonts].filter(font => font.status === 'loaded').map(font => font.family);
  if (!fonts.length) throw new Error('Missing fonts');
  const film = document.createElement('video');
  film.muted = true;
  film.src = '/assets/cinematics/opening.mp4';
  await wait(() => film.videoWidth > 0 || film.error, 'opening metadata');
  if (film.error) throw new Error(film.error.message);
  const filmSize = [film.videoWidth, film.videoHeight];
  film.removeAttribute('src');
  film.load();
  await click(/^Start Local Match$/);
  await wait(() => !document.querySelector('.start-menu')?.offsetWidth, 'match start');
  const hud = await wait(() => {
    const text = document.querySelector('#matchInfo').textContent;
    return text.startsWith('Mode: Arcade | 1/') && text;
  }, 'Arcade first stage');
  return {
    hud, filmSize, atlases: assets.characterAssetReadyIds,
    before, after, fighters: faces.map(b => b.dataset.fighter), fonts,
    voiceSeconds, endingSeconds, movieStatus: movie.status, stageModels: assets.stageModelLoadedIds,
    preloadBytes: Number(assets.assetPreloadBytes), mode: mode.textContent,
  };
}

module.exports = page => page.executeJavaScript('(' + exercise.toString() + ')()');
