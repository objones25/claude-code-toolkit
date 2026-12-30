import { compile, trace } from './trace.js';
import { createPlayer, minimap } from './player.js';
import { EXAMPLES } from './examples.js';
import { runInWorker } from './run.js';

const figures = document.querySelector('#figures');
const score = document.querySelector('.score');
export const players = {};

EXAMPLES.forEach(({ id, title, fn, args, notice, views, start }, n) => {
  const data = trace(compile(fn.toString()), ...args());
  figures.insertAdjacentHTML('beforeend', `<figure id="${id}"><figcaption><h2><span class="number">Fig. ${n + 1}</span>${title}</h2><p>${notice}</p></figcaption><div></div></figure>`);
  players[id] = createPlayer(figures.lastElementChild.lastElementChild, data, { views, label: title, start: Math.round(start * data.steps.length) });
  score.insertAdjacentHTML('beforeend', `<li><a href="#${id}"><span class="name"><span class="number">${n + 1}</span>${title}</span><span class="strip">${minimap(data.steps)}</span><span class="count" title="steps">${data.steps.length}</span></a></li>`);
});

const form = document.querySelector('form');
const status = form.querySelector('.status');
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button');
  const stage = document.querySelector('.own-player');
  players.own?.pause();
  button.disabled = true;
  status.textContent = 'Running…';
  try {
    let args;
    try { args = JSON.parse(form.querySelector('#args').value); } catch (e) { throw new Error(`Arguments are not valid JSON: ${e.message}`); }
    if (!Array.isArray(args)) throw new Error('Arguments must be a JSON array, one entry per parameter.');
    const { data, result } = await runInWorker(form.querySelector('#source').value, args);
    players.own = createPlayer(stage, data, { label: 'Your function' });
    status.textContent = `Recorded ${data.steps.length} steps. Returned ${result}`;
  } catch (error) {
    stage.replaceChildren();
    delete players.own;
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});

// Lets tests and the console reach the figures.
window.theater = { players };
