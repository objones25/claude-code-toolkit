---
name: brain-map
description: Draws a collection of linked items as a slowly turning brain on a plain canvas, where every neuron is a real item and every fibre a real link. Use when the user wants a knowledge base, notes, graph or topic map shown as a brain, a web of ideas or something visually interesting, or says a graph view or dashboard looks generic.
---

# Brain map

`assets/brain.js` is the finished drawing: one file, no dependencies, no build. Copy it into the project and restyle it there. Don't redraw the brain from scratch and don't swap in a force-directed graph, which turns into an unreadable ball at this many nodes.

## What made it work for the user

- **Everything drawn means something.** Each neuron is an item, each fibre a stored link, each star something derived from other items. Only the folds are decoration. Don't add nodes to fill it out.
- **Nearly monochrome.** Earlier versions with a colour per category were turned down as too colourful. The drawing uses the canvas's own `color` and `background-color`, so themes need only CSS. Show state with weight and opacity, not hue.
- **The content leads, not the categories.** The drawing sits beside readable text and turns to whatever is pointed at or opened there. A picture alone, or a table of courses, was turned down.
- **It is for finding things.** Search lights up the matches with `light`, and a click opens the item. Text and search must do everything the canvas does, because the canvas is hidden from screen readers.

## Use it

1. Copy `assets/brain.js`, and the marked CSS block and markup from `assets/demo.html`.
2. Call `makeBrain(canvas, labelBox, nodes, links, { pick, hover })`.
   - A node is `{ id, area, topic }`. A derived item is `{ id, basis: [ids] }` and is drawn as a star between those.
   - A link is `{ src, dst }`. Drop links and `basis` ids that point to a missing node first: they throw.
   - Placement follows `area` and `topic`, so bad grouping makes a bad map. Fix the grouping, not the layout.
   - `pick(id)` gets `null` for a click on nothing. `hover(id, [x, y])` gives the place for a tooltip.
3. Drive it with the returned object:

| Call | Effect |
| --- | --- |
| `labels([{ area or topic or idea, text, href }])` | Names on the surface, most important first. One that would cover another is left out. `text` is set as HTML, so escape it. |
| `look({ area })`, `look({ area, topic, close: true })`, `look(null)` | Turn to a part, fill the view with it, or go back to the whole |
| `focus(id, otherIds)` | Turn to one item. Returns where the others will stand, to place notes on the nearer side |
| `lead([{ id, el, left }])` | Lines from notes to their neurons |
| `light(ids)`, `point(id)` | Show search matches, or one item |

## Keep when changing it

- It stops turning 25 seconds after the last touch, and stands still with reduced motion. Without that it uses power all day in an app that stays open.
- Positions are computed, not random, so a place on the brain stays learnable between visits.
- At rest at most 1,200 links are drawn. All links of the open item are always drawn.

## Check it

Serve the folder, because module imports fail from `file://`: `python3 -m http.server 8123`, then open `/demo.html`, and `/demo.html?items=7000` for a large collection. Look at screenshots in both themes, at rest and after `brain.look({ area: 3 })`: names must not overlap, and the outline must read as a brain at a glance.
