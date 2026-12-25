# Networks

Files are in `assets/networks/<piece>/`. Every piece needs `assets/foundations/tokens.css` and a theme; JS pieces that read colors also need `assets/foundations/atelier.js`.

## Contents

- [Using this kit](#using-this-kit)
- [Adjacency matrix](#adjacency-matrix): `adjacency-matrix.css`, `adjacency-matrix.js`
- [Dependency tree](#dependency-tree): `dependency-tree.css`, `dependency-tree.js`
- [Layer map](#layer-map): `layer-map.css`, `layer-map.js`
- [Neighbourhood](#neighbourhood): `neighbourhood.css`, `neighbourhood.js`
- [Path finder](#path-finder): `path-finder.css`, `path-finder.js`

## Using this kit

Each piece is a function on `window.atelierGraph` that takes plain data and returns a `<section>`. Every mark is a real item and every line a real link. Positions come from the data, so a place stays put between visits. Every picture has the same facts as text.

```js
const data = {
  nodes: [{ id: 'api/orders', name: 'api/orders', group: 'api', size: 210, date: '2026-12-01' }], // only id and name are required
  links: [{ from: 'api/orders', to: 'lib/log', value: 3 }],                                        // value is optional
};
```

A duplicate id, a link to a missing node, a duplicate link or a value that is not a positive number throws. A node without a name throws.

### Pieces

| piece | answers | call | ceiling |
|---|---|---|---|
| neighbourhood | what touches this | `neighbourhood(data, {id, key})` | 20,000 nodes, 100,000 links |
| path-finder | why is B reachable from A | `pathFinder(data, {from, to})` | 50,000 links |
| dependency-tree | what does this pull in, or who needs it | `dependencyTree(data, {root, dir})` | 5,000 items under the root |
| layer-map | which links point the wrong way | `layerMap(data)` | 150 boxes |
| adjacency-matrix | where the blocks and the shared items are | `adjacencyMatrix(data, {order})` | 500 items |

Over a ceiling a piece throws a `RangeError` that says what to do. Nothing is cut silently. `atelierGraph.collapse(data)` folds nodes into their `group`, which is the way under the layer-map and matrix limits.

### Core

`assets/networks/graph-core.js` has no DOM and can run in Node: `graph`, `step`, `distances`, `paths` (k shortest simple paths), `components`, `cycles`, `layers`, `untangle`, `order`, `collapse`.

### Install

1. Copy `assets/networks/graph-core.js`, `assets/networks/net-ui.js`, `assets/networks/net.css`, and the `.js` and `.css` of the pieces you use.
2. Load the foundations `tokens.css` and a theme, or map the project's own variables onto `--ink`, `--ink-2`, `--ink-3`, `--bg`, `--surface`, `--surface-2`, `--line`, `--line-strong`, `--accent`, `--accent-ink`, `--focus`, `--font-body`, `--font-display`, `--font-mono`, `--weight-*`, `--text-*`, `--space-*`, `--radius-s`, `--border-w`.
3. Load `graph-core.js`, then `net-ui.js`, then the pieces. adjacency-matrix also needs the foundations `atelier.js`.
4. `append()` the returned element. Call its `destroy()` before removing it, where it has one.

### Taste rules

- No force-directed layout.
- Ink for the data, `--accent` for the selection only. Say direction with a word, an arrowhead or a line style.
- Lead with the finding ("2 of 239 imports point upward") and name the items.
- Start from a question and an item, not from the whole graph. Pair the matrix with path-finder: a matrix is poor at showing paths.
- Set `verbs` to the data's own words: `{ out: 'cites', in: 'cited by', noun: 'paper', link: 'citation' }`.

## Adjacency matrix

Rows and columns are the items, a cell is a link. No lines cross at any density: blocks show modules and a full column shows what everyone depends on. It is poor at showing paths, so pair it with `path-finder`.

### Use

Copy `assets/networks/graph-core.js`, `net-ui.js` and `net.css`, `adjacency-matrix.js`, `adjacency-matrix.css` and the foundations `atelier.js`, plus tokens.

```html
<link rel="stylesheet" href="net.css">
<link rel="stylesheet" href="adjacency-matrix.css">
<div id="slot"></div>
<script src="atelier.js"></script>
<script src="graph-core.js"></script>
<script src="net-ui.js"></script>
<script src="adjacency-matrix.js"></script>
<script>
const data = {
  nodes: ['app', 'router', 'db'].map((id) => ({ id, name: id })),
  links: [{ from: 'app', to: 'router' }, { from: 'router', to: 'db' }],
};
document.getElementById('slot').append(atelierGraph.adjacencyMatrix(data));
</script>
```

Signature: `atelierGraph.adjacencyMatrix(data, options) -> HTMLElement`, with `destroy()`. Options: `order` (`group`, the default; `cluster`; `degree`; `name`), `verbs`, `unit` (what a link value counts), `title`. It fires `adjacency-matrix:select` with `{from, to}` on a click or Enter on a filled cell.

Over 500 items it throws. Over 200 the names are dropped and cells shrink to fit about 800px; the line above the grid still names the cell under the crosshair.

`cluster` is reverse Cuthill-McKee, which pulls linked items toward the diagonal. It is cheap and not the best at showing blocks: optimal-leaf-ordered hierarchical clustering scored higher in [ReorderBench](https://arxiv.org/html/2408.12169v2) and is not built here.

### Knobs

`--adjacency-matrix-ink` (cell colour), `--adjacency-matrix-height` (where it starts to scroll, 34rem).

### Accessibility and motion

The canvas is hidden from screen readers. A [grid](https://www.w3.org/WAI/ARIA/apg/patterns/grid/) with one real cell lies over it: arrows move, Home and End go to the ends of a row, with Ctrl to the first and last cell, Page Up and Down jump ten rows. Each move is announced, as "a imports b, 3 names". Two tables give every link by weight and the links per item. Cycle cells are a ring and dot, a shape and not a colour. Nothing moves.

### Source

[Les Misérables co-occurrence](https://bost.ocks.org/mike/miserables/).

## Dependency tree

A foldable outline of what a root depends on, or with "Inverted" who depends on it. A dependency graph is not a tree, so each item opens in one place only. Later mentions say "shown above" and jump there, and a link back to a parent says "cycle". Use `file-tree` for real folders.

### Use

Copy `assets/networks/graph-core.js`, `net-ui.js` and `net.css`, `dependency-tree.js` and `dependency-tree.css`, plus tokens.

```html
<link rel="stylesheet" href="net.css">
<link rel="stylesheet" href="dependency-tree.css">
<div id="slot"></div>
<script src="graph-core.js"></script>
<script src="net-ui.js"></script>
<script src="dependency-tree.js"></script>
<script>
const data = {
  nodes: ['app', 'router', 'db'].map((id) => ({ id, name: id })),
  links: [{ from: 'app', to: 'router' }, { from: 'router', to: 'db' }],
};
document.getElementById('slot').append(atelierGraph.dependencyTree(data, { root: 'app' }));
</script>
```

Signature: `atelierGraph.dependencyTree(data, options) -> HTMLElement`. Options: `root` (required), `dir` (`'out'` or `'in'`), `open` (levels open at the start, default 1), `verbs`. The element has `reveal(id)`, which opens the way to an item and focuses it; an id that is not under the root throws.

Rows are built when their parent is first opened. Over 5,000 items under the root it throws.

Which place an item opens in comes from a depth-first walk in name order, as in `cargo tree`, so an item can sit deeper than its shortest route from the root.

### Knobs

`--dependency-tree-indent`, `--dependency-tree-guide`.

### Accessibility and motion

The [WAI-ARIA tree pattern](https://www.w3.org/WAI/ARIA/apg/patterns/treeview/): one tab stop, up and down, right to open or step in, left to close or step out, Home, End, `*` to open siblings, type to find, Enter to toggle or to follow "shown above". Nothing moves.

### Source

[`cargo tree`](https://doc.rust-lang.org/cargo/commands/cargo-tree.html): de-duplication, `--invert` and depth.

## Layer map

Stacks items in layers so that dependencies point downward, and calls out every link that cannot: a sentence with the count, then the list. For a codebase's imports those links are the finding. For more than 150 items, fold them by group first with `atelierGraph.collapse(data)`.

### Use

Copy `assets/networks/graph-core.js`, `net-ui.js` and `net.css`, `layer-map.js` and `layer-map.css`, plus tokens.

```html
<link rel="stylesheet" href="net.css">
<link rel="stylesheet" href="layer-map.css">
<div id="slot"></div>
<script src="graph-core.js"></script>
<script src="net-ui.js"></script>
<script src="layer-map.js"></script>
<script>
const data = {
  nodes: ['app', 'router', 'db'].map((id) => ({ id, name: id })),
  links: [{ from: 'app', to: 'router' }, { from: 'router', to: 'db' }],
};
document.getElementById('slot').append(atelierGraph.layerMap(data));
</script>
```

Signature: `atelierGraph.layerMap(data, {verbs}) -> HTMLElement`, with `destroy()`. Over 150 nodes it throws.

A link points upward only when it is part of a cycle. Which link of a cycle is named comes from the Eades, Lin and Smyth ordering: it keeps the number small but does not promise the fewest, and it does not know which link you would rather cut. Read the named link as one place where the cycle can be opened.

Boxes in a layer are ordered by the mean position of their neighbours, four sweeps.

### Knobs

`--layer-map-gap` (space above and below each layer), `--layer-map-link`.

### Accessibility and motion

Every layer is a headed list of buttons, and the upward links and the cycles are lists of their own. One tab stop for the boxes: arrows move within and between layers, Home and End go to a layer's ends, Enter pins a box and Escape unpins it. The focused box is described by a line naming what it imports and what imports it. Upward links are dashed with an arrowhead, so they do not rely on colour. Nothing moves.

Under 30rem only the upward links and the links of the focused box are drawn, because layers wrap onto several lines there.

### Source

The stages of [ELK Layered](https://eclipse.dev/elk/reference/algorithms/org-eclipse-elk-layered.html).

## Neighbourhood

For one item, what points to it and what it points to, with counts. Each name moves the view there, so it answers "what touches this?" at any graph size, and it is the text view the other network pieces can link to. It shows one step only: use `path-finder` for longer chains and `dependency-tree` for everything underneath.

### Use

Copy `assets/networks/graph-core.js`, `net-ui.js` and `net.css`, `neighbourhood.js` and `neighbourhood.css`. The page needs the foundations `tokens.css` and a theme (or those variables mapped to its own).

```html
<link rel="stylesheet" href="net.css">
<link rel="stylesheet" href="neighbourhood.css">
<div id="slot"></div>
<script src="graph-core.js"></script>
<script src="net-ui.js"></script>
<script src="neighbourhood.js"></script>
<script>
const data = {
  nodes: ['app', 'router', 'db'].map((id) => ({ id, name: id })),
  links: [{ from: 'app', to: 'router' }, { from: 'router', to: 'db' }],
};
document.getElementById('slot').append(atelierGraph.neighbourhood(data, { id: 'router' }));
</script>
```

Signature: `atelierGraph.neighbourhood(data, options) -> HTMLElement`. Options: `id` (where to start, default the first node), `key` (the address is `#key=id`, default `node`; give each instance on a page its own), `verbs` (`{out, in, noun, link}`), `unit` (printed after each link value). It fires `neighbourhood:select` with `{id}`. `destroy()` removes its address listener.

The names are real links that set `location.hash`, so Back works. In an app with a hash router, pick a `key` that the router ignores, or the two will fight over the address.

Lists show the first 100 rows, heaviest first, with a "Show all" button.

### Knobs

`--neighbourhood-column` (narrowest a list column gets, 16rem), `--neighbourhood-rule` (the line under the name).

### Accessibility and motion

The piece is text: two headed lists, a breadcrumb of visited items (8 at most) and a search box with completion. After following a name, focus moves to the new item's heading. An unknown name or address is said in a status line. Nothing moves.

### Source

Outgoing and incoming counts as in [hierarchical edge bundling](https://observablehq.com/@d3/hierarchical-edge-bundling); a local view as in [Obsidian's graph](https://obsidian.md/help/plugins/graph).

## Path finder

Pick A and B and get the shortest chains between them as named steps: why a package is shipped, how one paper leads to another. Up to five paths, none visiting an item twice. It answers about two items; for everything under one, use `dependency-tree`.

### Use

Copy `assets/networks/graph-core.js`, `net-ui.js` and `net.css`, `path-finder.js` and `path-finder.css`, plus tokens.

```html
<link rel="stylesheet" href="net.css">
<link rel="stylesheet" href="path-finder.css">
<div id="slot"></div>
<script src="graph-core.js"></script>
<script src="net-ui.js"></script>
<script src="path-finder.js"></script>
<script>
const data = {
  nodes: ['app', 'router', 'db'].map((id) => ({ id, name: id })),
  links: [{ from: 'app', to: 'router' }, { from: 'router', to: 'db' }],
};
document.getElementById('slot').append(atelierGraph.pathFinder(data, { from: 'app', to: 'db' }));
</script>
```

Signature: `atelierGraph.pathFinder(data, options) -> HTMLElement`. Options: `from`, `to` (ids), `k` (paths shown, 1 to 20, default 5), `verbs`. `atelierGraph.paths(graph, from, to, {k, dir})` returns the id arrays without any page.

Over 50,000 links it throws. When the shortest path is more than 100 steps long it shows that one only and says so, because finding the next ones gets slow.

### Knobs

`--path-finder-column` (narrowest a path column gets, 14rem), `--path-finder-line`.

### Accessibility and motion

Two text inputs with completion, a Swap button and a choice of direction. Each path is an ordered list with a heading that gives its length, and each step says how it is joined to the one before. The result count is announced. "No path" is stated, and so is a path the other way. Nothing moves.

### Source

"Show paths" in [GitHub's dependency graph](https://docs.github.com/en/code-security/concepts/supply-chain-security/about-the-dependency-graph) and [`cargo tree -i`](https://doc.rust-lang.org/cargo/commands/cargo-tree.html). Later paths are found with Yen's method.
