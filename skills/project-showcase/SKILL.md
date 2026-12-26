---
name: project-showcase
description: Presents a person's projects on a portfolio or showcase page, each through one animation of its own recorded data with plain captions, on one scrolling page. Use when building or redesigning a portfolio, a projects section, a personal site or a showcase of past work, or when the user says the project pages are boring, generic or look like a template.
---

# Project showcase

Each project is shown by one picture of it working, drawn from what it actually recorded. Everything else on the page stays quiet. This came out of a redesign where every themed look was turned down; what the user approved was a plain page whose interest came entirely from the projects.

## What was turned down, and why

- **Themes and metaphors.** A pea-green LCD terminal, beige paper and ink, a dark "lab instrument", a specimen cabinet and a sticker sheet were all rejected as coming "from a rolodex of options". Rolling more style candidates made it worse. Don't pick a theme; let the projects carry the page. The same goes for one section: a language model drawn as a building under construction "makes no sense", and as trains carrying its training data got "what does a train have to do with a language model".
- **Things only the author finds interesting.** Patterns found inside a model's weights, a chart of GPU power, a film of a training dashboard: the user asked "who cares about the rings?" and said a recruiter wouldn't. Link the dashboard.
- **One layout for every project.** Three sections mocked up at once, each a heading, a paragraph, links and a widget, got "They're all slop".
- **Motion that repeats.** A drawing that rebuilt itself word by word "gets old fast". Draw it once in a couple of seconds and leave it still.
- **Widgets that don't fit.** Where a widget comes from doesn't matter: your own, a design plugin's or a changed one is fine if it is well made and makes sense for this subject. The rejected ones were poor or out of context.
- **Files shown as the story.** Four versions of a document in columns, joined by a line, got "there is nothing interesting about how the information is displayed". Show the idea behind the change, not the files that changed.
- **Diagrams that need the author to explain them.** Numbered plates, abstract plots and numbers out of context ("why did you pick these numbers?") were called useless. If a picture needs a paragraph to decode, replace it.
- **Stat callouts beside a picture.** Three big figures next to an animation were called "kinda bullshit" and removed; the picture and the recorded examples made the point.
- **Counts that go stale.** "36 documents", "9,012 insights": for anything still running, use no counts or a rough one ("about a thousand").
- **Slogans in the hero.** "I build X and show you what they actually did" was called slop. State plain facts: who, where, what they are looking for.
- **Weak old work.** Projects that never had a page were dropped. Ones that had a page became a short list at the end: name, year, one line, repo link.

## What worked

- **One scrolling page, no project pages.** A section per project, with a heading, a few plain sentences, links and the picture, laid out to suit that picture. Old project addresses redirect to the section's `#id`.
- **The picture is the mechanism, from recorded data.** Examples that worked:
  - an RL agent: every frozen evaluation episode as a dot crossing the game's map, turning red as it reaches the milestone, beside footage of one of them (the runs-on-a-map skill). An earlier version drew each episode as a line and read as a tangle;
  - a language model: its answer to a question set large, with an arc from each written word to the words its attention heads looked at. Pointing at a word picks out its arcs. This replaced rows of padded and packed training data;
  - a query rewriter: real questions with the model's changes marked in red pen, crossings-out and insertions. This replaced a chart of ranks;
  - a design plugin: one of its own live pieces walking across a film of its gallery;
  - a daily recommender: the live list itself, as a feed;
  - a knowledge app: the brain-map skill.
  A chart of a metric over time is the weakest choice; use it only when the change over time is the story.
- **For a way of working, an image from the person's own idea.** A section on how someone uses coding agents showed a solid block of real rules from their old skills, with a two-word request readable only as the gap between them; then the rules cleared and the request stood alone. The image came from a line in one of those skills, about drawing a vase by shading everything around it.
- **Real examples, failures included.** Side-by-side model answers chosen to show differences: one fixed (gold: Ag became Au), one that both get wrong, one where the new model loops. Pick them from the project's own recorded evaluation set, and say they are recorded. Read the rest of the set first, and tell the user if the pair you picked flatters one side.
- **Captions say what you are looking at.** One line under each picture: what each mark is, where the data comes from, what to notice.
- **Live data, with an honest fallback.** A daily feed reads its live source. When that is unset or fails, show a recorded day and say so on the page.
- **Quiet frame.** White page, near-black in the system's dark theme, one sans family, one accent that marks only what is live, picked or reached. page-direction still applies to type and theme.

## How to run it

1. Ask why they built it and what a stranger should take from it; the section exists to answer that. Write its sentences with the describe-my-work skill.
2. Read each project's repo and find what it recorded: logs, evaluation outputs, traces, a demo's own data files. Write a script that extracts only what each picture needs into small JSON files, and rerun it when results change. Nothing is simulated.
3. If the page already exists, open it in a browser before proposing a change. A proposal made from the code alone was rejected as making no sense.
4. Build a mock of one section, as one HTML page or artifact with the real data, and show it before touching the site. Port it once approved, then start the next section. After two rejected ideas, stop drawing and ask why they work that way or what changed their mind, not which layout they prefer. The answer to that is what led to the approved image above.
5. When the user says "keep it simple", cut the extra encoding (confidence shading, extra model columns, extra callouts) rather than explaining it.
6. Check every number in the copy against the extracted data before showing it.
7. When a data file changes shape, give it a new address (a build id in the query string works). Browsers reuse the old copy, and new code reading it crashed a live page for returning visitors.
