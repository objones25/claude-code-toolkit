---
name: brain-map
description: Draws a collection of linked items as a slowly turning brain on a plain canvas, where every neuron is a real item and every fibre a real link. Use when the user wants a knowledge base, notes, graph or topic map shown as a brain, a web of ideas or something visually interesting, or says a graph view or dashboard looks generic.
---

# Brain map

`assets/brain.js` is the finished drawing and `assets/moves.js` its navigation: no dependencies, no build. Copy both into the project and restyle them there. Don't redraw the brain from scratch and don't swap in a force-directed graph, which turns into an unreadable ball at this many nodes.

## What made it work for the user

- **Everything drawn means something.** Each neuron is an item, each fibre a stored link, each star something derived from other items. Only the folds are decoration. Don't add nodes to fill it out.
- **Nearly monochrome.** Earlier versions with a colour per category were turned down as too colourful. The drawing uses the canvas's own `color` and `background-color`, so themes need only CSS. Show state with weight and opacity, not hue.
- **The content leads, not the categories.** The drawing sits beside readable text and turns to whatever is pointed at or opened there. A picture alone, or a table of courses, was turned down.
- **It is for finding things.** Search lights up the matches with `light`, and a click opens the item. Text and search must do everything the canvas does, because the canvas is hidden from screen readers.

## Use it

1. Copy both files, and the marked CSS block and markup from `assets/demo.html`. Its script shows the wiring, with pages as addresses after `#`.
2. Call `makeMoves(box, name)`, then `makeBrain(canvas, labelBox, nodes, links, { pick, hover, name, moved: moves.moved, controls: moves.box })`, then `moves.start(brain, route)`. All of them are needed.
   - A node is `{ id, area, topic }`. A derived item is `{ id, basis: [ids] }` and is drawn as a star between those.
   - A link is `{ src, dst }`. Drop links and `basis` ids that point to a missing node first: they throw.
   - Placement follows `area` and `topic`, so bad grouping makes a bad map. Fix the grouping, not the layout.
   - `name({ area } or { topic } or { idea })` returns `{ text, href }`. `text` is set as HTML, so escape it. It is called for whatever comes into view.
   - `route()` shows the page of the present address. An empty address is the start.
   - `pick(id)` gets `null` for a click on nothing. `hover(id, [x, y])` gives the place for a tooltip.
3. Drive it with the returned object:

| Call | Effect |
| --- | --- |
| `labels([{ area or topic or idea, text, href }])` | Names on the surface, most important first. One that would cover another is left out. Same shape as `name` returns. |
| `look({ area })`, `look({ area, topic, close: true })`, `look(null)` | Turn to a part, fill the view with it, or go back to the whole |
| `focus(id, otherIds)` | Turn to one item. Returns where the others will stand, to place notes on the nearer side |
| `lead([{ id, el, left }])` | Lines from notes to their neurons |
| `light(ids)`, `point(id)` | Show search matches, or one item |
| `zoom(factor)`, `turn(x, y)` | Move as a person would, for controls of your own |
| `place()`, `revisit(place)` | Where someone moved to by hand, and going there again. `moves.js` uses them for Back |

## Inside a longer page

`moves.js` keeps its pages as addresses after `#` and uses `history` for Back and Forward. In a section of a scrolling page, or an app with its own router, that scrolls the page, overwrites the router's history state and jumps to the top on "whole brain". There, change the copied `moves.js`:

- Keep the page (area, topic or item) in a variable, not the address. Pass `makeMoves` functions to ask whether it is at the start and to go back to it, and call `route()` again after each change.
- Drop Back and Forward, and listen for keys on the brain's own box instead of the window, so `+`, `-` and `0` don't fire while reading the rest of the page.
- Labels are real links (`#area-3`); catch clicks on the stage, `preventDefault()`, and read the page from the `href`.
- There is no teardown: in React's StrictMode, development mounts it twice and shows doubled labels. Production is fine.

## Moving around

The user asked for an easier way around the topics: subtle, perhaps in the bottom left corner, and good with both a mouse and a trackpad.

| | Mouse | Trackpad | Keyboard |
| --- | --- | --- | --- |
| Turn | drag, or Shift and the wheel | drag, or swipe sideways | arrows, once the brain has the focus |
| Zoom | wheel | pinch, or swipe up and down | `+` and `-` |
| Whole brain | button | button | `0` |
| Back, forward | buttons | buttons | Cmd-`[`, Cmd-`]` |

- Names follow the zoom: areas, then topics, then items, by how many are in view.
- Zooming keeps what is under the pointer in place, and drifts back to the middle on the way out. Without that, zooming could end in empty space.
- One swipe does one thing. A swipe up that isn't quite straight must not also turn the brain.
- Safari and Mac app windows report a pinch as `gesturechange`, Chrome as a wheel event with Ctrl. Both are handled; keep both.
- Pointing at the text doesn't move the brain while someone is exploring it.

## Keep when changing it

- It stops turning 25 seconds after the last touch, and stands still with reduced motion. Without that it uses power all day in an app that stays open.
- Positions are computed, not random, so a place on the brain stays learnable between visits.
- At rest at most 1,200 links are drawn. All links of the open item are always drawn.

## Check it

Serve the folder, because module imports fail from `file://`: `python3 -m http.server 8123`, then open `/demo.html`, and `/demo.html?items=7000` for a large collection. Look at screenshots in both themes, at rest and after `brain.look({ area: 3 })`: names must not overlap, and the outline must read as a brain at a glance.

Then move: zoom in until items are named, open one, and press Back. It must return to the spot you had zoomed to, not to the whole brain. Try the pinch in Safari or the app's own window too, because Chrome doesn't send that event.
