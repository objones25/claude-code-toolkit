---
name: email-feedback-form
description: Sends a regular email of items (picks, papers, jobs, tasks) with one Google Form that marks all of them, reads the answers back, and learns from them. Use when building a digest or recommendation email that needs feedback, creating Google Forms or sending Gmail from code, or deciding what a person's answers should change.
---

# Email with one feedback form

Marking has to be nearly free or nobody does it, and then nothing is learned. The user rejected a link per item, and anything that opens a second page to confirm.

Reference implementation, with offline tests: the user's private repo `objones25/youtube-agent`, files `forms.py`, `google_api.py`, `gmail.py`, `email_view.py` and `learning.py` in `src/youtube_agent/`.

## The shape

- One email, one link at the bottom, one form for the whole list, one Submit.
- Every item starts on the answer that means "nothing to say" (here "Didn't watch"), set through a prefilled link. The person changes only what they used.
- Items appear in the same order, with the same numbers, in the email and the form.
- Never put the form's link anywhere public. A stranger's answers would change what is learned.

Show the user a mockup of the email before building it. Mail clients drop most CSS, so use tables and inline styles, and send a plain-text part too.

## Google

- Sign in once as the user with OAuth (a Desktop app client). Set the consent screen to **In production**: in Testing, the refresh token expires after 7 days and the job dies a week later.
- Scopes: `gmail.send`, `forms.body`, `forms.responses.readonly`. No Sheet is needed.
- Create the form, add items with `batchUpdate`, then **publish it with `setPublishSettings`** and turn on accepting responses. The question ids come back in the `batchUpdate` replies; store which item each belongs to.
- A prefill entry is `entry.<n>`, where n is the question id read as a hexadecimal number. This comes from the working code, not Google's docs, so open one real link and check that the answers are filled in.
- A resend reuses the form already made for that list.

## Reading answers

- Before each run, read the forms from the last week, because people answer late. Apply submissions oldest first, and apply each one once, by response id and submit time, so an old answer can't overwrite a newer correction.
- Ask the user what a second submission of the same form means. Taking only the latest drops what was marked in the first.
- One form that can't be read must not stop the others or the day's email.

## Learning from them

- **No answer is not a dislike.** A list can hold more than a day's worth, so unused items may come back any number of times. Only an explicit bad mark counts against anything.
- Limit the list by the time it takes, not only the number of items. Ten videos came to 7 hours.
- Keep every mark with its time and source, and each pick's score parts and where it came from, from the first day. What isn't recorded can't be learned from later.
- For "which sources to try", give each a Beta distribution, add one for a good or bad mark, and draw once per source per run. New sources get tried because they are uncertain, with no hand-set quotas.
- Before changing the ranking, replay a real past list from its stored parts. Match the list that was sent first, then show what the change would have done.
