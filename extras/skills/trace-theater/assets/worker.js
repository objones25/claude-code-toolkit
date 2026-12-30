// Runs a pasted function off the main thread so a loop that never ends can be killed.
import { compile, trace, explain } from './trace.js';

onmessage = ({ data: { source, args }, ports: [port] }) => {
  // Bound before the pasted code is compiled: it cannot reach this port, or swap the function out.
  const reply = port.postMessage.bind(port);
  onmessage = null;
  let fn;
  try {
    fn = compile(source);
    const { initial, steps, result } = trace(fn, ...args);
    let preview;
    try { preview = JSON.stringify(result) ?? String(result); } catch { preview = '(not printable as JSON)'; }
    reply({ data: { initial, steps, source }, result: preview.slice(0, 200) });
  } catch (error) {
    reply({ error: explain(error, fn) });
  }
};
