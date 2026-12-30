---
name: describe-my-work
description: Writes the short text that describes a person's own work, such as a project, course, job, skill list or share of a team project, for a resume, CV, personal site, profile, About section, cover letter, email or application answer. Use when the user asks to write or fix a project description, resume bullet, course description, bio or "why us" answer, or says one reads like slop, sounds unnatural, is boring or is just listing things.
---

# Describe my work

The drafts the user rejected were mostly accurate. They failed because they listed what was built and never said what it was or why anyone would want it. Write for a stranger who will read it once. If the project has its own writing guide, that guide wins.

**Never move sentences from one place to another.** Earlier applications, chats, notes and other pages are for facts and reasons, not text. Before drafting, say what this passage is telling its reader and how each fact moves that along. Write it fresh for that, and leave out any fact that has no job there. Before showing it:

- Search the application, chat or page each fact came from, and the rest of the site or document, for the same sentence or the same story. Rewording doesn't count as fresh. If the reader can already find it nearby, name the project and move on.
- Each sentence follows from the one before. If a sentence could be lifted out without leaving a gap, it was dropped in.

An About page once joined a line from a cover letter, a client story from an application and half an answer about a hard class. Every sentence was true, and the user still asked "Did you pull this from a description from an application?" The next draft retold a project from the home page in fewer words, and that was "slop" too.

## 1. Get the facts and the reason

- **Facts come from the source**: the repo, run notes, syllabus, paper or commit history. A course title is not enough to say what a course taught; ask for the syllabus or lecture list.
- **Reasons come from the user.** A repo shows what happened, not why they built it or why they want a job. An invented motive was rejected as "slop and isn't really true". Look first in what they have already written: earlier letters, application answers, saved notes and this chat. A site went live without reasons that were sitting in the user's own cover letters. If it isn't there, ask one short question before drafting, then keep their words, tidied but not upgraded.
- **Ask what a loose word meant before proving it.** "It cost less" was backed up with GPU hours and percentages. The user meant that the first attempt was full of bugs and restarts and the second went smoothly, and wanted no costs shown.
- **Claim the part they played.** Designed, coded, found and fixed are different claims, and commits don't settle which is true. Ask. A design worked out together is "co-designed", and a bug they reported is not one they fixed.
- **For a job, list the responsibilities before writing any bullet.** Go through the user's work folders as well as the saved notes, and add the duties the role normally has. Then ask, in one message, about every duty the notes don't mention and every piece of work with no known use or result: who used it, how many, how much time it saved. Notes hold whatever came up before, which is rarely the whole job. One round of four questions settled a job that two rounds of rewording had not.
- **Check what may be used.** Leave out unfinished work, and work their site or GitHub marks as archived. Ask before naming a client or describing unpublished work with coauthors, unless they have already said it's fine.

## 2. Use the shape that fits

| Describing | Shape |
|---|---|
| A course | What it teaches, in a sentence or two. Then the final project and what it found, in one. Label it by subject, not by course code or a vague catalog title. |
| A personal project | What they wanted or what annoyed them, then what they built and what it does for them now. |
| A project they did again | Why they built the first one and how it went. What they had learned by the time they looked back at it. How the second went. |
| Themselves (About, bio) | What they are always doing, shown by one thing that happened with something they use now. What they want to do next has to follow from that. Study comes last, and past jobs stay on the resume. Look in the commit history for what they changed after they started using it, and why. |
| A job, on a resume | One bullet per responsibility: what they did, then what it made possible, shown by an example or a number. Include the standard duties of the role, made specific: for a teaching assistant, how many students, what they grade, office hours. |
| A job, in an application answer | One story: the problem someone had, what the user built or did about it, and who used it. |
| A job, on LinkedIn or another profile | The company, the job, then the responsibilities. Say what the product did, specifically enough that it couldn't be another company. Then the role, then what they were responsible for, as a list if there are several things. |
| Their part of a team project | "I" for their parts, "my team" for the rest, stated flatly. If the sources don't show which parts were theirs, ask. |
| A skill list | Only tools the listed work used and the user would welcome questions on, grouped by the kind of work. |
| "Do you have experience with X?" | One plain sentence. |
| "Why us?", a cover letter or an email | One point in the user's own words, one story that shows it, one plain line about the reader. |

The course shape took five drafts to get right, because the early ones jumped from the course name to the project. A made-up example:

- Rejected: "Compilers: with two classmates, built a register allocator and tested whether graph coloring beats linear scan."
- Accepted: "Compilers: how source code becomes machine code, from parsing to optimization. My team of three built a register allocator and found that the simpler of two methods was nearly as good."

The profile shape for a job took three drafts. The first was a run of true facts from the notes ("AI slop regurgitating facts"). The second gave the company one vague line and told a single client story, and the user said it "could literally apply to any company" and gave "a random example". One story can carry an application answer, but someone reading a profile wants to know what the job was. The accepted one opened on what the product did for a customer, then the role, then six responsibilities.

The resume shape replaced one that told a story and left out ordinary duties. "[A retailer] had someone looking up prices by hand... I built an app..." came back as "a story story not a job responsibility". Rewording it kept the same gaps, and the user had to spell out what a job bullet is for: what you did and the impact it made. What replaced it, on the resume the user then published:

- Rejected: "Choose the problems and break each one into steps so students reach the answer themselves" ("absolute nonsense without additional context").
- Published: "Teach about 100 of the course's 200 students, grade exams, and hold 3 hours of office hours and Math Lab a week."
- A single bug hunt is an example inside a bullet about the ongoing work: "Tested the workflow engine and traced failures to their cause, such as...".

For the project done again, listing hours, sizes and scores failed. The version that went live is mostly the user's own explanation, joined up:

- Rejected, shortened: "I built the first version after watching [a course]. It worked but I felt like I could do much better. Months later I built the second in a couple of days. It took 29 GPU hours instead of 37."
- Accepted: "I built my first model after watching [a course] to test my understanding of the material. I got it working after a lot of bugs and restarted runs. After a quarter of grad school and months of experimenting, I looked back at my first model and knew I could do much better. The second one was a smooth, simple process that turned out well on basically the first try."

Give the context before the reason. A reader who doesn't know what the project was can't follow why it mattered ("None of what you said makes sense without knowing the context first"). One sentence on what it was is enough; a step-by-step recap was rejected as well.

For one story, first finish the sentence "I'm telling them this because ___". The blank has to answer the question they asked. If two sentences of the story can swap places, it is still a list.

## 3. Cut these

- "I also built...", "Also: ...", and several projects squeezed into one paragraph.
- A row of tool names where a plain verb would do. Say what the thing does first; name a tool only where the reader needs it.
- Claims about speed, growth, effort or share: "in days", "I keep getting better", "wrote most of it". The same goes for how they ranked against classmates or teammates. Say what they did and let the reader judge. Their own plain account of how the work went, like "a lot of bugs and restarted runs", is not such a claim. A result of the work itself is fine if a stranger can understand it.
- A judgement with no subject. "I felt like I could do much better", right after a link to a course, read as doing better than the professor. Put what is being judged, and why, in the same sentence.
- What the project cost, unless they ask for it.
- Commas that hang an afterthought on the end of a sentence ("what is with the weirdly placed commas?") and runs of short clipped sentences. Join them into one sentence with "and", "because" or "so".
- Punchlines, short dramatic sentences, and a neat before-and-after built around a statistic.
- A routine bug fix told as a triumph.
- A sentence that exists only to hold a link. Link the name instead.
- Two unrelated pieces of work merged into one bullet to save space. Drop the weaker one.
- Terms only an insider knows. Explain them in a few words or leave them out.

To fit a page limit, cut content; don't shrink the type.

## 4. Show it, then listen

Show the text in the chat before putting it in a file, form or page mock-up. Inside a mock-up, a complaint about the design hides one about the words. Under the text, list only what the user must confirm: any sentence that speaks for them, any number that is an estimate, and any result you left out.

When a draft is rejected, find which part of the shape is missing before rewording. After two rejections, stop drafting and ask how they would say it to a friend. One application answer failed four drafts and was accepted once it was built on that reply. If the project has a writing guide, add the rejected pattern to it.

For a page that shows projects through pictures, use the project-showcase skill (in the objones-extras plugin) for the page and this one for its sentences.
