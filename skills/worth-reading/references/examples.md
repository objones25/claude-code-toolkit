# Rejected and final

Real drafts Claude wrote, what the user said, and the text that was published or sent. Use them to see what changed. Never reuse the sentences. Square brackets stand in for names and personal details.

## 1. A result acted out

- **Rejected:** "The right passage was 68th. Now it's 1st."
- **User:** "I don't like that phrasing. It sounds like slop."
- **Final:** two table columns, "Rank as typed" and "Rank rewritten".
- **Why:** a before-and-after number belongs in a table.

## 2. Names the subject, then jumps to a project

A CV entry for a course.

- **Rejected:** "Information retrieval ([course code]): course paper with two classmates reproducing [a published method], a search-query rewriter trained with reinforcement learning, and testing whether counting repeated query terms changes what it learns"
- **User:** "You say the course and then cut randomly to an assignment."
- **Final:** "Information retrieval: how search engines find and rank documents, from BM25 to neural ranking and RAG. My team of three reproduced [a published method], which trains a language model to rewrite search queries."
- **Why:** the reader learns what the course is first, so the project makes sense when it arrives. The detail about repeated terms is gone.

## 3. No context

An answer to "Why do you want to work here?" for a robotics company.

- **Rejected:** "In my [class] this fall, everything we trained was in a simulator. I want to figure out if our methods work in real life, because a simulator gives you a lot of things that don't always apply to real life. At [company] I'd get to work with real robots."
- **User:** "None of what you said makes sense without knowing the context first."
- **Final:** "For my [class] this fall, my team studied how the choice of initial conditions affects massively parallel reinforcement learning, where thousands of simulated robots practice a task at the same time. In a simulator, you can start each robot in any position you want, like with the object already in its gripper. That doesn't always apply to real life, so I want to figure out if our methods work on real robots. At [company] I'd get to work with them."
- **Why:** "our methods" and "a lot of things" now refer to something the reader has been told.

## 4. A story with no point, then an invented one

An answer to "Why us?" for a company that trains models and agents. Four drafts failed.

- **Rejected, first story (excerpt):** "In one game it bought 53. [...] I had paid it to own [an item], so it owned [the item]. That was my ninth training run and the [obstacle] is still there."
- **User:** "This sounds like slop but its on the right track with a story." The next draft had no punchlines: "There is no point to your story. You're just rambling."
- **Rejected, point added by Claude:** "I want to work on RL environments because of a mistake I made training an agent to play [a game]."
- **User:** "Still sounds like slop and isn't really true..."
- **Final, after asking for the real reason:** "I like figuring out how to make agents smarter and cheaper. For [a class], five of us made an agent that finds bugs in C code, and I built the harness and the MCP tools. I used Langfuse to see which tools it was choosing. In one run it found the bug about a third of the way in, then kept calling tools until it hit its limit, and that one bug cost $1.60. I tried a much cheaper model and it found the same bug for about half a cent. I love tinkering with that kind of thing. I also like RL and building models, and at [company] I could work on both."
- **Why:** it opens with the user's reason and the story shows it. The two prices stay because "cheaper" is the point; the 53 and the ninth run proved nothing.

## 5. A list of claims

Two paragraphs from an email asking for a job.

- **Rejected:** "I rebuilt my website in a few hours: [link]. Right now I'm working on a skill for design systems that comes with its own dashboard. I'm building it in days, and I keep getting better at this."
- **User:** "I think the idea is I'm always building stuff ... stuff I actually use in my day to day life."
- **Final:** "I've gathered years of notes and wanted one place where I could easily find my way around them. So I built [name], a Mac app that reads my notes, pulls out the ideas and shows how they connect. I also watch a lot of YouTube, and my feed kept filling up with clickbait. Now I have an agent that goes through new videos every morning and emails me the ones worth watching."
- **Why:** each project starts with the problem it solved. Speed and "getting better" are gone.

## 6. A slogan

- **Rejected:** "CS master's student at [university]. I build agents and learning systems, and show you what they actually did."
- **User:** "This also sounds like slop"
- **Final:** "Computer science master's student at [university]."
- **Why:** the second sentence was for effect. The page below it already shows the work.

## 7. A findings report nobody asked for

A web page on how the user works with Claude Code.

- **Rejected:** "One skill cost more than it saved. [Skill name] turns repeated tasks into scripts. When agents filled in the same short web form five times, it saved no tokens or tool calls. A longer task was not tested."
- **User:** "this is nonsense. Most of this page is nonsense."
- **Final, after several more drafts:** "Claude used to make a lot of mistakes, so I wrote rules to stop them before they happened. I had skills for how to test, how to structure code and what code should never do, with scripts and hooks to check that Claude followed them. The code came out right, but I had to micromanage everything. Now I treat Claude more like an employee. I can have five sessions open and go back and forth between them. When one gets something wrong I correct it, turn that into a rule or a skill if it will come up again, and have it redo the task."
- **Why:** test results became an account of a problem, what fixing it cost and what changed. Each sentence needs the one before it.

## 8. Afterthoughts hung on commas

- **Rejected:** "A plugin I made for Claude Code, to get Claude to be more creative with its designs. The dinosaur is one of its pieces. It's walking on the gallery, where you can open the rest."
- **User:** "what is with the weirdly placed commas?"
- **Final:** "I made this plugin to get Claude Code to be more creative with its designs. The dinosaur is one of its pieces and it's walking on the gallery where you can open the rest."
- **Why:** whole sentences with a subject, joined where the ideas join.

## 9. Cut, not fixed

- "The first time it was graded, it found nothing. I went through the logs and saw that it had stopped after one turn ... After that, it found all five known bugs in our practice programs." ("this is a stupid example and sounds like slop")
- "The follower is printed; the leader is next." ("sounds like slop")
- "I use Claude Code, and my plugin for it is here: [link]" ("reads like slop")

All true. None helped the reader with what the passage was for.
