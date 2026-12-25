// Contents: insertion sort, quicksort, breadth-first search, list reversal, tree insertion, sliding window; EXAMPLES.
// The showcase algorithms. Each is shown as written here, compiled from its own source.
import { trace } from './trace.js';

function insertionSort(a) {
  for (let i = 1; i < a.length; i++) {
    trace.mark('i', i);
    trace.note(`Walk ${a[i]} left until its neighbour is no bigger`);
    for (let j = i; j > 0; j--) {
      trace.mark('j', j);
      if (a[j - 1] <= a[j]) break;
      [a[j - 1], a[j]] = [a[j], a[j - 1]];
    }
  }
  trace.mark('i');
  trace.mark('j');
  trace.note('Sorted');
  return a;
}

function quicksort(a) {
  function sort(lo, hi) {
    if (lo >= hi) return;
    trace.mark('lo', lo);
    trace.mark('hi', hi);
    trace.mark('pivot', hi);
    const pivot = a[hi];
    trace.note(`Partition around ${pivot}: smaller values go left of i`);
    let i = lo;
    for (let j = lo; j < hi; j++) {
      trace.mark('i', i);
      trace.mark('j', j);
      if (a[j] < pivot) {
        if (i !== j) [a[i], a[j]] = [a[j], a[i]];
        i++;
      }
    }
    if (i !== hi) [a[i], a[hi]] = [a[hi], a[i]];
    trace.mark('i');
    trace.mark('j');
    trace.mark('pivot', i);
    trace.note(`${pivot} is now in its final place`);
    sort(lo, i - 1);
    sort(i + 1, hi);
  }
  sort(0, a.length - 1);
  for (const name of ['lo', 'hi', 'pivot']) trace.mark(name);
  trace.note('Sorted');
  return a;
}

function breadthFirst(grid, queue) {
  grid[0][0] = 1;
  queue.push([0, 0]);
  while (queue.length) {
    const [r, c] = queue.shift();
    trace.mark('at', [r, c], grid);
    const wave = grid[r][c];
    trace.note(`Spread from wave ${wave} to wave ${wave + 1}`);
    for (const [dr, dc] of [[1, 0], [0, 1], [-1, 0], [0, -1]]) {
      const y = r + dr, x = c + dc;
      if (grid[y]?.[x] !== 0) continue;
      grid[y][x] = wave + 1;
      queue.push([y, x]);
    }
  }
  trace.mark('at');
  trace.note('Every open cell reached, nearest first');
}

function reverseList(head) {
  let prev = null;
  let cur = head;
  trace.mark('prev', prev);
  trace.mark('cur', cur);
  while (cur) {
    const next = cur.next;
    trace.mark('next', next);
    cur.next = prev;
    trace.note(`Point ${cur.val} back at ${prev ? prev.val : 'nothing'}`);
    prev = cur;
    cur = next;
    trace.mark('prev', prev);
    trace.mark('cur', cur);
  }
  return prev;
}

function insertKeys(root, keys) {
  for (let k = 0; k < keys.length; k++) {
    trace.mark('next key', k, keys);
    const key = keys[k];
    trace.note(`Insert ${key}: smaller goes left, larger goes right`);
    let node = root;
    for (;;) {
      trace.mark('node', node);
      const side = key < node.val ? 'left' : 'right';
      if (!node[side]) {
        node[side] = { val: key, left: null, right: null };
        break;
      }
      node = node[side];
    }
  }
  trace.mark('node');
  trace.mark('next key');
  return root;
}

function longestUnique(letters, window) {
  let lo = 0;
  let best = 0;
  trace.mark('lo', lo);
  for (let hi = 0; hi < letters.length; hi++) {
    trace.mark('hi', hi);
    while (window.has(letters[hi])) {
      trace.note(`${letters[hi]} is already inside: shrink from the left`);
      window.delete(letters[lo]);
      trace.mark('lo', ++lo);
    }
    window.add(letters[hi]);
    if (hi - lo + 1 > best) {
      best = hi - lo + 1;
      trace.mark('best', `${best}`);
      trace.note(`New longest run without a repeat: ${best}`);
    }
  }
  return best;
}

const list = (values) => values.reduceRight((next, val) => ({ val, next }), null);

export const EXAMPLES = [
  {
    id: 'insertion', title: 'Insertion sort', fn: insertionSort, start: 0.56,
    args: () => [[7, 3, 9, 2, 8, 4, 6, 1]],
    notice: 'Everything left of i is already in order. Each new value trades places with its neighbour until it meets one that is no bigger.',
  },
  {
    id: 'quick', title: 'Quicksort', fn: quicksort, start: 0.462,
    args: () => [[6, 2, 9, 4, 8, 1, 7, 3, 5]],
    notice: 'The faded bars are outside lo and hi, so this pass cannot touch them. One swap moves the pivot to where it will stay.',
  },
  {
    id: 'bfs', title: 'Breadth-first search', fn: breadthFirst, start: 0.55, views: { queue: 'cells' },
    args: () => [[[0, 0, 0, '#', 0, 0], [0, '#', 0, '#', 0, 0], [0, '#', 0, 0, 0, '#'], [0, 0, '#', '#', 0, 0], ['#', 0, 0, 0, 0, 0]], []],
    notice: 'Each number is how many moves from the corner. The queue only ever holds two neighbouring waves, which is why the first visit is the shortest.',
  },
  {
    id: 'reverse', title: 'Reversing a linked list', fn: reverseList, start: 0.55,
    args: () => [list([1, 2, 3, 4, 5])],
    notice: 'No node moves. Only the arrows turn around, one per pass, and next holds on to the rest of the list while cur lets go of it.',
  },
  {
    id: 'bst', title: 'Binary search tree insertion', fn: insertKeys, start: 0.973, views: { keys: 'cells' },
    args: () => [{ val: 50, left: null, right: null }, [30, 70, 20, 40, 60, 80, 35]],
    notice: 'A new key walks down from the root, one comparison per level, and hangs where it first finds an empty side.',
  },
  {
    id: 'window', title: 'Sliding window', fn: longestUnique, start: 0.62,
    args: () => [[...'pwwkewdp'], new Set()],
    notice: 'Both ends only move right. The set holds exactly the letters between lo and hi, so a repeat is found without looking back.',
  },
];
