// Worker side of runInWorker() in riso.js.
import { printPixels, reconstructionError, suggestInks } from './riso.js';

const tasks = { printPixels, reconstructionError, suggestInks };

// Big sheets are printed in two halves, the lower one by a nested worker: rows are independent,
// so the pixels are the same. Terminating this worker (an abort) terminates the helper too.
const SPLIT_MIN_PX = 1e6;
const isHelper = self.name === 'riso-helper';
let helper = null;

const nextMessage = () => new Promise((resolve, reject) => {
  helper.onmessage = ({ data }) => (data.error ? reject(Object.assign(new Error(data.error.message), { name: data.error.name })) : resolve(data.result));
  helper.onerror = (event) => {
    dropHelper();
    reject(new Error(`riso helper worker failed: ${event.message ?? 'could not load'}`));
  };
});
function dropHelper() {
  helper.terminate();
  helper = null;
}

// A nested worker neither starts nor receives anything while its owner is busy, so the owner
// waits for the helper to say it has started, then has the job, before computing its own half.
async function startHelper() {
  if (helper) return;
  helper = new Worker(import.meta.url, { type: 'module', name: 'riso-helper' });
  await nextMessage();
}

async function printSplit(image, options) {
  await startHelper();
  const started = nextMessage();
  helper.postMessage({ task: 'printPixels', args: [image, options, [1, 2]] });
  await started;
  const lower = nextMessage();
  let upper;
  try {
    upper = printPixels(image, options, [0, 2]);
  } catch (error) {
    dropHelper(); // it is failing on the same input; do not leave its reply unclaimed
    throw error;
  }
  const rest = await lower;
  const data = new Uint8ClampedArray(upper.data.length + rest.data.length);
  data.set(upper.data);
  data.set(rest.data, upper.data.length);
  return { data, width: upper.width, height: upper.height + rest.height };
}

self.onmessage = async ({ data: { task, args } }) => {
  if (isHelper) self.postMessage({});
  try {
    const split = task === 'printPixels' && !isHelper && navigator.hardwareConcurrency > 1
      && args[0].width * args[0].height >= SPLIT_MIN_PX;
    const result = await (split ? printSplit(...args) : tasks[task](...args));
    self.postMessage({ result }, result.data ? [result.data.buffer] : []);
  } catch (error) {
    self.postMessage({ error: { name: error.name, message: error.message } });
  }
};
if (isHelper) self.postMessage({});
