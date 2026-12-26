---
name: runs-on-a-map
description: Shows many recorded runs of a game agent, robot or simulation as dots crossing a map drawn from the environment's own layout data. Covers finding which frame each recorded position is in, checking it, drawing the terrain as a theme-following mask, and playing the runs back. Use when the user wants to visualize agent trajectories, episodes, rollouts or playthroughs on a game map or floor plan, or says a trajectory plot is a tangle, unclear, or looks like a graph.
---

# Runs on a map

A reader should recognise the place first, then see the runs move through it. In the session behind this skill, lines between points were a tangle, gray boxes for towns were "AI slop", and a timetable chart was "a graph instead of a map". Terrain drawn from the game's real layout, with one dot per run, was approved.

A finished example, Pokemon Red with 64 runs:

- [kanto.py](https://github.com/objones25/first-website/blob/3485a75929fa91ee24e222be88bdb2b2eba2cc9f/scripts/kanto.py): positions, terrain and a PNG writer, standard library only
- [test_kanto.py](https://github.com/objones25/first-website/blob/3485a75929fa91ee24e222be88bdb2b2eba2cc9f/scripts/test_kanto.py): one test per kind of move
- [KantoMap.tsx](https://github.com/objones25/first-website/blob/3485a75929fa91ee24e222be88bdb2b2eba2cc9f/src/components/home/KantoMap.tsx): playback

## 1. Prove the positions before drawing

A tangle usually means wrong positions, not too many runs. Recorded positions are often local to a room or level, and an event that changes level can hold the position in the level being left or the one being entered. It can differ by kind of move. In Pokemon Red:

| Move | The recorded position is in |
| --- | --- |
| Through a door | the map being left |
| Over a map edge | the map being entered |
| Blackout or respawn | the map being entered, at the respawn point |

- Work out the frame for each kind of move, and write a test for each.
- Raise an error for any position outside its level's bounds, and run every recorded run through it. Zero errors is the pass mark.
- On leaving an interior, use its exit list to find the outside door. Take the nearest exit, not the first within reach: doors come in side-by-side pairs.
- Compare a number you already trust, such as the step each run reached its goal, before and after.
- A dot crossing empty space may be right. Look for a tunnel or a respawn before calling it a bug.

## 2. Draw the terrain from layout data

- Get the layout from the environment's source or a disassembly: tile grids, tile kinds, exits. Don't trace a screenshot or copy game art.
- Give each kind of tile a simple mark: walkable nearly blank, water dashes, trees dots, buildings solid, cliffs hatching. Keep it faint, so the dots stand out.
- Write one image whose opacity is the drawing and use it as a CSS `mask` over a plain colour. One file then follows light and dark themes.
- Leave out areas no run visits if they collide with text.

## 3. Play it back

- One dot per run, moved with a CSS transform to its last known position. Don't draw trails or invent the path between points.
- Dots at the same place spread in a small spiral, each keeping its slot until it leaves. Without fixed slots the whole cluster jitters.
- One accent colour marks runs that reached the goal, with a live "N of M" at the place where it happens.
- Beside the map, show real footage of one run and ring that run's dot. Say in the caption that they are the same run, and if the footage is at another speed, say that too.
- Render the dots only once the scale is known, at their starting places, or they fly in from the corner.
- Under reduced motion, show the end state and don't start the footage.

## 4. Check it

Look at it wide, narrow, tall and at phone width, in both themes. Labels are what break: on a town at one width, over the page's text at another. Anchor a label by the edge nearest its place, and include the text column in the scale calculation.
