#!/usr/bin/env python3
"""Claude Code hook that flags AI-sounding prose, with a human override.

Three levels:
  block   templates, puffery phrases and chatbot artifacts ("it's not X, it's Y",
          "plays a pivotal role", "As of my last knowledge update"). None of these
          appeared in the pre-2022 human test corpus.
  warn    single words with legitimate senses ("leveraged", "robust", "seamless").
          One alone lets the write through and tells Claude (and you) about it.
          Several together reach the threshold and block.
  ask     Claude thinks blocked wording is warranted (assignment wording, a
          teammate's text, a quotation). It adds
              prose-guard: allow <rule-id> -- <reason>
          as a comment on that paragraph, and the hook opens a permission prompt
          so you approve or reject it. Claude can't exempt text on its own.

Events:
  Stop: checks Claude's final reply; on a block, asks for corrected sentences.
  PreToolUse (Write|Edit|MultiEdit|Bash): prose files (.md, .rst, .txt, .tex,
  README, ...), git commit messages, and gh pr/issue text.

Scoring is per ~300-word window: weight-3 rules block anywhere, softer hits only add up
inside one window, so long documents aren't penalized for length. Long prose (12+
sentences) also gets a voice check: no sentence of 38+ words plus unusually varied
vocabulary (MTLD > 130) is typical of Claude Opus 5.x and rare in human prose.
Phrase weights for Claude Opus 5.x use Graphite, "AI Tells" (2026),
https://graphite.io/five-percent/research/ai-tells (CC BY 4.0).

Skipped text: code (fenced, inline, indented), URLs, blockquotes, short
quotations, LaTeX math/comments/citations/verbatim, and the arguments of any
LaTeX macros listed in "exempt_macros" (e.g. \fromreport{...}).

Project config (.prose-guard.json at the project root, optional):
  {"disable": ["leverage"], "exempt_macros": ["fromreport"], "threshold": 3,
   "skip_paths": ["report/"], "extensions": [".tex"]}
Protect it with a permissions deny rule so only you edit it.

Env vars:
  PROSE_GUARD=off              disable everything
  PROSE_GUARD_STOP=off         disable the chat-reply check only
  PROSE_GUARD_DISABLE=id,id    turn off rules by id (ids are shown in hits)
  PROSE_GUARD_THRESHOLD=3      score needed to block
  PROSE_GUARD_CODE_COMMENTS=on also check comments/docstrings in code files

Manual use:
  python3 prose_guard.py --check FILE [--kind doc|chat|commit]
"""
import json
import os
import re
import shlex
import sys

PROSE_EXTS = {".md", ".mdx", ".markdown", ".txt", ".rst", ".adoc", ".org", ".tex"}
PROSE_BASENAMES = {"readme", "changelog", "contributing", "notes", "authors", "history"}
CODE_EXTS = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java", ".c", ".h",
             ".cc", ".cpp", ".hpp", ".swift", ".kt", ".rb", ".sh", ".zsh"}
MAX_RULES_SHOWN = 12
DASH_PER_PARAGRAPH = 1

HARD = 3   # blocks on its own
WARN = 2   # word with legitimate senses: warns alone, blocks only with other hits
X = re.IGNORECASE | re.MULTILINE

# (id, weight, kinds or None for all, regex, message)
RULES = [
    # --- words and phrases the user has banned outright ---
    ("delve", HARD, None, r"\bdelv(e|es|ed|ing)\b", "delve"),
    ("tapestry", HARD, None, r"\btapestr(y|ies)\b", "tapestry"),
    ("testament", HARD, None, r"\b(a|is a|stands as a|serves as a) testament\b|\btestament to\b", "testament"),
    ("pivotal", HARD, None, r"\bpivotal\b", "pivotal"),
    ("puffed-role", WARN, None,
     r"\b(crucial|vital|significant|central) (role|moment|turning point)\b"
     r"|\bplays? an? (crucial|pivotal|key|vital|significant|important|central|major) role\b",
     "crucial/key role: say what it does"),
    ("underscore", WARN, None,
     r"\bunderscor(ed|ing)\b|\bunderscores? (the|its|their|how|that|this|why|what|a|an)\b(?! (character|prefix|suffix|separat))",
     "underscore (verb)"),
    ("landscape", WARN, None,
     r"\b(evolving|ever-changing|ever-evolving|changing|shifting|digital|modern|competitive|current|"
     r"political|regulatory|media|tech|technology|business|ai|threat|security|cultural|global) landscape\b"
     r"|\bthe landscape of\b", "landscape (figurative)"),
    ("seamless", WARN, None, r"\bseamless(ly)?\b", "seamless"),
    ("leverage", WARN, None, r"\bleverag(e|es|ed|ing)\b(?! ratio)", "leverage: use 'use'"),
    ("foster", WARN, None,
     r"\bfoster(s|ed|ing)?\b(?! (care|parents?|homes?|child(ren)?|famil(y|ies)|kids?|youth|system))",
     "foster"),
    ("robust", WARN, None,
     r"\brobust(ly|ness)?\b(?! (standard errors?|regression|estimat|statistic|to outliers|check))",
     "robust"),
    ("worth-noting", HARD, None,
     r"\b(it'?s|it is|this is) (worth (noting|mentioning|flagging|calling out|stating|pointing out)|important to note)\b"
     r"|\bworth (noting|flagging|stating plainly|calling out)\b", "it's worth noting"),
    ("not-just", HARD, None, r"\bnot (just|only|simply|merely) [^.\n]{1,80}?,? but( also)?\b", "not just X, but Y"),

    # --- puffery and significance claims (Wikipedia WP:AILEGACY, WP:AIPUFFERY) ---
    ("testament-legacy", HARD, None, r"\b(enduring|lasting|indelible) (legacy|impact|mark|influence)\b",
     "legacy/impact puffery"),
    ("highlights-importance", HARD, None,
     r"\b(highlight|underscore|emphasize)(s|ed|ing)? (the|its|their) (importance|significance|need|value|role)\b",
     "highlights the importance"),
    ("reflects-broader", HARD, None,
     r"\breflect(s|ed|ing)? (a |the )?(broader|wider|growing|increasing|larger|importance|significance)\b"
     r"|\bforms? part of (the|a) (wider|broader)\b", "reflects broader trends"),
    ("deeply-rooted", HARD, None, r"\bdeeply rooted\b", "deeply rooted"),
    ("ever-evolving", HARD, None, r"\bever-evolving\b|\bin today'?s (fast-paced|digital|modern|ever-changing|world)\b",
     "ever-evolving / in today's world"),
    ("serves-as", HARD, None, r"\b(stands|serves) as (a|an|the)\b", "serves/stands as: use 'is'"),
    ("boasts", HARD, None, r"\bboasts\b", "boasts: use 'has'"),
    ("holds-distinction", HARD, None, r"\bholds the distinction\b", "holds the distinction: use 'is'"),
    ("buzzwords", HARD, None,
     r"\bmultifaceted\b|\bmeticulous(ly)?\b|\bnestled\b|\bgame[- ]changer\b|\bcutting-edge\b"
     r"|\bunlock(s|ing)? the (full )?(power|potential)\b|\bharness(es|ing)? the power\b"
     r"|\bnavigat(e|es|ing) the (complexit|intricac|challeng)", "buzzword"),
    ("vibrant", WARN, None, r"\bvibrant\b", "vibrant"),
    ("showcase", WARN, None, r"\b(?-i:[Ss]howcas(es|ed|ing)|showcase)\b", "showcase: use 'show'"),
    ("utilize", WARN, None, r"\butiliz(e|es|ed|ing|ation)\b", "utilize: use 'use'"),
    ("sets-stage", HARD, None,
     r"\b(setting|sets|set) the stage\b|\bpav(e|es|ed|ing) the way\b|\bmarks? a (shift|turning point|new era|milestone)\b",
     "sets the stage / marks a shift"),
    ("at-its-core", WARN, None, r"\bat (its|their) core\b|\bin essence\b", "at its core / in essence"),
    ("online-presence", HARD, None,
     r"\bmaintains? (an? )?(active |strong |robust |vibrant )?(digital|online|social media) presence\b",
     "online presence"),
    ("shaped-discussions", 2, None,
     r"\b(shaped|sparked|prompted|fueled|generated|ignited|contributed to|remained part of) "
     r"(\w+ ){0,3}(debates?|discussions?|conversations?|dialogue|reflection)\b",
     "shaped discussions / sparked debate"),
    ("challenges-formula", HARD, None,
     r"\bdespite (these|its|their|the|such|many|some) [^.\n]{0,60}?challenges\b"
     r"|\bfaces? (several|numerous|significant|many|a number of) challenges\b|\bfuture (outlook|prospects)\b",
     "despite these challenges / future outlook"),

    # --- sentence templates ---
    ("negation-pivot", HARD, None,
     r"\b(it'?s|this is|that'?s|it was) not [^.\n]{1,60}?[,;—–:]+ ?(it'?s|this is|that'?s|it was)\b"
     r"|\b(isn'?t|aren'?t|wasn'?t|weren'?t|is not|are not|was not) (about |just |merely |simply )?[^.;:!?\n—–]{1,50}"
     r"[.;—–]\s*(it'?s|it is|they'?re|they are|that'?s|this is|it was|they were) (about |a |an |the )",
     "it's not X, it's Y"),
    ("not-because", HARD, None, r"\bnot because\b[^.\n]{1,80}\bbut because\b", "not because X, but because Y"),
    ("not-not-just", HARD, None, r"\b(no|not) [^.\n]{1,30}\.\s+(no|not) [^.\n]{1,30}\.\s+(just|only)\b",
     "Not X. Not Y. Just Z."),
    ("rhetorical-reveal", HARD, None,
     r"\b(the|a) (result|answer|catch|problem|fix|kicker|twist|difference|reason|verdict|upshot|culprit)\?\s+[A-Z(]",
     "The X? Y. (rhetorical reveal)"),
    ("rather-than-disclaimer", HARD, None,
     r"\bshould (be|not be) (treated|understood|viewed|read|seen|presented|interpreted) as [^.\n]{1,80}? rather than\b",
     "should be treated as X rather than Y"),
    ("not-by-itself", HARD, None, r"\bdoes not (by itself|on its own|alone) (establish|prove|mean|imply|show)\b",
     "does not by itself establish"),
    ("not-confused", 2, None, r"\bshould not be confused with\b", "should not be confused with"),
    ("summary-closer", HARD, None, r"^\s*(in summary|in conclusion|to summarize|to sum up|overall),", "summary closer"),
    ("trailing-ing", HARD, None,
     r",\s(highlighting|underscoring|emphasizing|showcasing|reflecting|symbolizing|ensuring|fostering|cultivating|"
     r"encompassing|solidifying|reinforcing|signaling|signalling|cementing|contributing to|paving)\b",
     "trailing -ing commentary"),

    # --- chatbot artifacts and disclaimers ---
    ("ai-disclaimer", HARD, None,
     r"\bas an ai( language)? model\b|\bas a large language model\b"
     r"|\bas of my (last )?(knowledge|training) (update|cutoff)\b|\bi don'?t have (access to )?real-time\b",
     "AI-model disclaimer"),
    ("source-disclaimer", HARD, None,
     r"\bbased on (the )?(available|provided) (information|sources|search results|data)\b"
     r"|\bwhile specific details are (limited|scarce)\b|\bnot widely (documented|available|disclosed|reported)\b"
     r"|\bin the (provided|available) (sources|search results|text)\b|\b(maintains|keeps) a low profile\b",
     "hedging disclaimer about sources"),
    ("placeholder", HARD, None,
     r"\[(your|insert|add|enter|company|founder|entertainer'?s|year|date|name|title)\b[^\]\n]{0,40}\](?!\()"
     r"|\b20\d\d-(xx|XX)-(xx|XX)\b|\bINSERT_[A-Z_]+\b|\((add|insert) your [^)\n]{1,40}\)",
     "unfilled placeholder"),

    # --- chat register (Stop hook only) ---
    ("sycophancy", HARD, {"chat"},
     r"\b(great|excellent|good|fantastic) (question|point|catch|idea)\b|\byou'?re (absolutely|completely|totally) right\b"
     r"|^\s*(certainly|absolutely|of course|perfect|great|excellent)[!]"
     r"|\byou'?re raising an? (real|important|fair|great|good|valid|sharp)\b"
     r"|\bthat'?s an? (great|fair|sharp|good|excellent|important) (question|point|observation|catch|instinct)\b"
     r"|\byour (instinct|intuition) (is|was) (right|correct|sound|good)\b", "sycophantic opener"),
    ("chat-closer", HARD, {"chat"},
     r"\bi hope this helps\b|\b(let me know|feel free to (reach out|ask|let me know)) if\b|\bhappy to help\b"
     r"|\bwould you like (me to|help with|a more)\b|\bis there anything else\b", "chatbot closer/offer"),
    ("lets-dive", 2, {"chat", "doc"},
     r"\blet'?s (dive|delve|break (this|it) down|unpack)\b|\bdive (into|deeper into)\b|\bdeep dive\b", "let's dive in"),

    # --- edit-summary / commit boilerplate ---
    ("preserved", HARD, None,
     r"\b(preserv|retain|maintain)(ed|ing) (the )?(existing|original) (structure|meaning|tone|behavior|behaviour|formatting)\b",
     "preserved existing ..."),
    ("improved-clarity", HARD, {"commit", "chat"},
     r"\b(enhanced|improved|refined|better) (clarity|readability|flow|neutrality|maintainability)\b"
     r"|\bfor (better|improved|enhanced) (clarity|readability|consistency|maintainability)\b"
     r"|\b(improv|enhanc)(e|es|ed|ing) (the )?(clarity|readability|flow)\b",
     "improved clarity/readability"),
    ("ensured-compliance", HARD, None, r"\bensur(ed|ing|es) (compliance|consistency|accuracy|clarity)\b",
     "ensured compliance"),
    ("comprehensive", 1, None,
     r"\bcomprehensive (test|tests|test suite|update|overhaul|rewrite|refactor|documentation|coverage|guide|solution|"
     r"overview|error handling)\b", "comprehensive X"),

    # --- Claude-specific tics (weights from corpus counts, see eval/) ---
    ("genuinely", 2, None, r"\bgenuine(ly)?\b", "genuinely/genuine"),
    ("honest", 2, None,
     r"\b(honest (take|answer|version|assessment|truth)|to be (honest|frank)|the honest)\b|\bhonestly,", "honest take"),
    ("load-bearing", 2, None, r"\bload-bearing\b(?! (wall|beam|column|structure|element))", "load-bearing"),
    ("claude-idioms", 2, None,
     r"\bbottom line\b|\bthe short (version|answer)\b|\bfull stop\b|\bsmoking gun\b|\bbelt[- ]and[- ](suspenders|braces)\b"
     r"|\bthat'?s the (unlock|trick|whole point)\b|\bhere'?s the (thing|kicker|catch|deal)\b"
     r"|\bhere'?s where it gets\b|\bthe real (problem|issue|question|answer|reason|risk|win|story)\b"
     r"|\bmove the needle\b|\bkey (insight|takeaway)\b|\b(is|are) real(, but|\.)", "stock idiom"),
    ("matters", 1, None, r"\b(this|that|it|what|which|why) matters\b|\bmatters (more|most|here|because|for|so much)\b"
     r"|^#+ why .* matters|\bjust as important(ly)?\b|\bmatter most\b",
     "X matters"),
    ("critical", 1, None, r"\bcritical(ly)?\b(?! (section|path|error|level|severity|bug|fix|alert))", "critical"),
    ("rather-than", 1, None, r"\brather than\b", "rather than"),
    ("quietly", 1, None, r"\bquietly\b", "quietly"),

    # --- weaker vocabulary signals (Wikipedia WP:AIVOCAB; Kobak et al. 2025) ---
    ("ai-vocab", "distinct", None,
     r"\b(align(s|ed)? with|bolster(s|ed|ing)?|garner(s|ed|ing)?|interplay|intricate|intricacies|nuanced|"
     r"elevat(e|es|ed|ing) (the|your|our)|holistic|actionable (insights?|steps?)|empower(s|ed|ing)?|"
     r"streamlin(e|es|ed|ing)|crucial|vital|profound(ly)?|renowned|esteemed|groundbreaking|commitment to|"
     r"in the heart of|rich (history|heritage|culture|tradition)|diverse array|myriad|plethora|realm|embark(s|ed|ing)?|"
     r"synerg(y|ies|istic)|valuable insights?|resonat(e|es|ed|ing) with|intertwin(e|ed|es))\b", "AI vocabulary"),
    ("claude-vocab", "distinct", None,
     r"\b(clean(ly|er)?(?! (up|build|install|state|slate|room|code))|surfac(ed|ing)|surfaces (the|an?|it|them|this|errors?|warnings?)|non-trivial|subtle|concretely|"
     r"in practice|(short|quick) answer|crisp(ly)?|sharp(ly|er)?(?! (edges?|knife))|tight(ly|en)?|nuance|"
     r"dependabl[ey]|thoughtful(ly)?|steady|steadily|meaningful(ly)?)\b",
     "Claude vocabulary"),
    # Phrases Graphite's "AI Tells" data (2026) found 10x+ more often in Claude Opus 5/5.5
    # articles than in matched human articles, and that never or almost never appear in
    # the human corpora in eval/ (see eval/graphite/).
    ("opus-frames", "distinct", None,
     r"\btaken together\b|\btogether,? these\b|\bthe (key )?takeaway\b|\bthe result is an? [\w-]+( [\w-]+)? that\b"
     r"|\bin (plain|simple|practical|concrete) (terms|language|english)\b"
     r"|\bthe (idea|goal|rule|answer|fix|logic|principle) (here )?is simple\b"
     r"|\b(a|the) (real|meaningful|noticeable|measurable|tangible) difference\b"
     r"|\brather than (treating|relying|simply|just)\b|\binstead of relying\b|\bas an? [\w-]+( [\w-]+)? rather than\b"
     r"|\bis (a|an) (reminder|signal) (that|of)\b|\bsignals that\b|\breflects (a|an)\b|\bclosely tied to\b"
     r"|\bthat gap\b|\b(the most striking|one of the clearest)\b|\bwell beyond\b|\bno single\b"
     r"|\bit(?:'s| is) tempting\b|\bmany people assume\b|\bsimply means\b|\boften (called|shortened to)\b"
     r"|\bwhat comes next\b|\blooking ahead\b|\bthe path forward\b|\bfinal thoughts\b|\bbringing it all together\b"
     r"|\bis only part of\b|\bresist the urge\b|\bthis (guide|article|post) (walks|explains|covers|looks at)\b"
     r"|\bis especially (valuable|helpful|useful)\b|\bmakes it easier to\b|\bdepends heavily on\b",
     "Claude Opus 5.x stock phrase"),
    ("contrast-tag", 1, None, r"\b[a-z]{3,}, not [a-z]{3,}[.;]", "X, not Y."),
    ("transition", 1, None,
     r"(^|[.!?]\s+)(additionally|furthermore|moreover|notably|crucially|importantly|interestingly|ultimately|"
     r"essentially|fundamentally),", "sentence-initial Additionally/Notably/..."),
    ("vague-association", 1, {"doc", "chat"}, r"\b(became|is|was|were|are) (closely |widely |particularly )?associated with\b"
     r"|\bin connection with\b", "vague association"),
    ("vague-attribution", 1, {"doc", "chat"},
     r"\b(experts|observers|analysts|critics|commentators|industry reports|some critics|several sources)"
     r" (have )?(note|noted|argue|argued|suggest|suggested|say|point out|cited)\b", "vague attribution"),
    ("copula-dodge", 1, None, r"\b(functions|operates) as (a|an|the)\b", "functions as: use 'is'"),
    ("whether-youre", 1, {"chat", "doc"}, r"\bwhether you'?re\b", "whether you're X or Y"),
]

# Rules with no legitimate use in Claude's own prose. A human can still approve one
# via an allow marker, but the prompt says it is an artifact.
ARTIFACT_RULES = {"ai-disclaimer", "chatbot-artifact", "placeholder", "source-disclaimer", "sycophancy", "chat-closer"}

# Rules that encode the user's own banned-word list rather than a measured AI tell.
PREFERENCE_RULES = {"delve", "tapestry", "testament", "pivotal", "puffed-role", "underscore", "landscape",
                    "seamless", "leverage", "foster", "robust", "worth-noting", "not-just", "utilize",
                    "vibrant", "em-dash"}

COMPILED = [(rid, w, kinds, re.compile(p, X), msg) for rid, w, kinds, p, msg in RULES]

# Checked on raw text, before URLs and code are stripped.
RAW_RULES = [
    ("chatbot-artifact", HARD, re.compile(
        r"contentReference\[oaicite|oaicite:\d|utm_source=(chatgpt\.com|openai|copilot\.com)|referrer=grok\.com"
        r"|\bturn\d+(search|view|news)\d+|example\.com/(source|article|news)\d*", re.I),
     "chatbot citation/URL artifact"),
]


def _strip_indented_code(text: str) -> str:
    out, prev_blank, in_block = [], True, False
    for line in text.split("\n"):
        indented = bool(re.match(r"( {4,}|\t)\S", line))
        listy = bool(re.match(r"\s*([-*+]|\d+[.)])\s", line))
        if indented and not listy and (prev_blank or in_block):
            in_block = True
            out.append("")
            continue
        if line.strip():
            in_block = False
        prev_blank = not line.strip()
        out.append(line)
    return "\n".join(out)


def _drop_macro_args(text: str, names) -> str:
    """Remove \\name{...} (balanced braces) for each macro name."""
    for name in names:
        pat = re.compile(r"\\" + re.escape(name) + r"\s*(\[[^\]]*\])?\s*\{")
        while True:
            m = pat.search(text)
            if not m:
                break
            depth, i = 1, m.end()
            while i < len(text) and depth:
                depth += {"{": 1, "}": -1}.get(text[i], 0) if text[i - 1] != "\\" else 0
                i += 1
            text = text[:m.start()] + " " + text[i:]
    return text


def strip_latex(text: str, exempt_macros=()) -> str:
    text = _drop_macro_args(text, list(exempt_macros))
    text = re.sub(r"(?<!\\)%.*$", "", text, flags=re.M)
    text = re.sub(r"\\begin\{(verbatim|lstlisting|minted|equation\*?|align\*?|tabular|tikzpicture)\}.*?"
                  r"\\end\{\1\}", " ", text, flags=re.S)
    text = re.sub(r"\$\$.*?\$\$|\$[^$\n]*\$|\\\[.*?\\\]|\\\(.*?\\\)", " ", text, flags=re.S)
    text = re.sub(r"\\(cite\w*|ref|eqref|autoref|cref|label|url|href|input|include|includegraphics|usepackage)"
                  r"\s*(\[[^\]]*\])*\s*\{[^}]*\}", " ", text)
    text = re.sub(r"---", "—", text)  # LaTeX em dash counts as an em dash
    return text


def strip_non_prose(text: str, kind: str = "doc", strip_quotes: bool = True, latex: bool = False,
                    exempt_macros=()) -> str:
    if latex:
        text = strip_latex(text, exempt_macros)
    text = re.sub(r"```.*?(```|\Z)", " ", text, flags=re.DOTALL)
    text = re.sub(r"~~~.*?(~~~|\Z)", " ", text, flags=re.DOTALL)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"^\s*>.*$", " ", text, flags=re.M)              # blockquotes
    text = re.sub(r"^\.\. [\w-]+::.*$|^\.\. _[^:]+:.*$", " ", text, flags=re.M)  # rst directives/labels
    if kind == "doc":
        text = _strip_indented_code(text)
    if strip_quotes:
        text = re.sub(r'"[^"\n]{1,100}"', " ", text)
        text = re.sub(r"“[^”\n]{1,100}”|``[^'\n]{1,100}''", " ", text)
    return text


def _snippet(prose: str, m: re.Match) -> str:
    start, end = max(0, m.start() - 30), min(len(prose), m.end() + 30)
    return " ".join(prose[start:end].split())


WINDOW_WORDS = 300

# Older ChatGPT-era vocabulary now shows up more in human web writing than in Claude
# Opus 5.5 output (Graphite data), so it can add to a score but never block alone.
DISTINCT_CAP = {"ai-vocab": 2, "claude-vocab": 2}


def _windows(prose: str, size: int = WINDOW_WORDS):
    """Group paragraphs into chunks of at least `size` words."""
    out, buf, n = [], [], 0
    for para in re.split(r"\n\s*\n", prose):
        buf.append(para)
        n += len(para.split())
        if n >= size:
            out.append("\n\n".join(buf))
            buf, n = [], 0
    if buf:
        if out and n < size // 3:
            out[-1] += "\n\n" + "\n\n".join(buf)
        else:
            out.append("\n\n".join(buf))
    return out or [""]


def _mtld(words, ttr_t=0.72):
    def one(ws):
        factors, types, n = 0.0, set(), 0
        for w in ws:
            n += 1
            types.add(w)
            if len(types) / n <= ttr_t:
                factors, types, n = factors + 1, set(), 0
        if n:
            factors += (1 - len(types) / n) / (1 - ttr_t)
        return len(ws) / factors if factors else 0.0
    return (one(words) + one(words[::-1])) / 2


def _sentence_lengths(prose: str):
    t = re.sub(r"^#+ .*$|^\s*([-*+]|\d+[.)])\s.*$|^\s*\|.*$", " ", prose, flags=re.M)
    t = re.sub(r"\b(e\.g|i\.e|etc|vs|Fig|Eq|al|approx|Sec)\.", r"\1", t)
    return [len(x.split()) for x in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])", re.sub(r"\s+", " ", t))
            if len(x.split()) >= 3]


def _chunk_hits(prose: str, kind: str, add):
    for rid, w, kinds, rx, msg in COMPILED:
        if kinds and kind not in kinds:
            continue
        if w == "distinct":
            found = {}
            for m in rx.finditer(prose):
                found.setdefault(m.group(0).lower(), _snippet(prose, m))
            if found:
                n = min(len(found), DISTINCT_CAP.get(rid, HARD))
                add(rid, n, f"{msg} ({len(found)} distinct: {', '.join(sorted(found)[:5])})",
                    next(iter(found.values())))
            continue
        for m in rx.finditer(prose):
            add(rid, w, msg, _snippet(prose, m))

    # Dash rule: em dashes plus the usual substitutes (spaced en dash, word -- word).
    dash_rx = re.compile(r"—|(?<=\s)–(?=\s)|(?<=\w) -- (?=\w)")
    for i, para in enumerate(re.split(r"\n\s*\n", prose), 1):
        n = len(dash_rx.findall(para))
        if n > DASH_PER_PARAGRAPH:
            add("em-dash", HARD, f"paragraph has {n} dashes (max {DASH_PER_PARAGRAPH})", " ".join(para.split()[:12]))

    # Bold-lead bullets ("- **Thing**: text") and bold pseudo-headings.
    bold_bullets = re.findall(r"^\s*([-*+]|\d+[.)])\s+\*\*[^*\n]{1,60}\*\*\s*[:—–-]", prose, re.M)
    bold_leads = re.findall(r"^\*\*[^*\n]{3,80}\*\*", prose, re.M)
    nb = len(bold_bullets) + len(bold_leads)
    if nb >= 2:
        add("bold-labels", 2 if nb >= 3 else 1,
            f"{nb} lines start with a bold label or bold pseudo-heading", "use plain sentences or real headings")

    arrows = re.findall(r"\w\s*(→|⇒|->)\s*\w", prose) if kind != "commit" else []
    if len(arrows) >= 2:
        add("arrows", 1, "arrows used as connectors", f"{len(arrows)} arrows")


def analyze(text: str, kind: str = "doc", strip_quotes: bool = True, latex: bool = False, config=None):
    """Return (score, hits). hits: list of dicts {id, weight, msg, count, example}.

    Rules of weight 3 (other than the distinct-word counts) block wherever they appear.
    Everything else is scored per window of ~300 words, and the worst window counts,
    so a long document doesn't pile up points just by being long.
    """
    config = config or {}
    disabled = {s.strip() for s in os.environ.get("PROSE_GUARD_DISABLE", "").split(",") if s.strip()}
    disabled |= set(config.get("disable", []))

    def collector():
        hits = {}

        def add(rid, w, msg, example):
            if rid in disabled:
                return
            h = hits.setdefault(rid, {"id": rid, "weight": w, "msg": msg, "count": 0, "example": example})
            h["count"] += 1
            h["weight"] = max(h["weight"], w)
        return hits, add

    raw_hits, add_raw = collector()
    for rid, w, rx, msg in RAW_RULES:
        for m in rx.finditer(text):
            add_raw(rid, w, msg, _snippet(text, m))

    prose = strip_non_prose(text, kind, strip_quotes, latex, config.get("exempt_macros", ()))
    hard, best, best_score = dict(raw_hits), {}, -1
    for chunk in _windows(prose):
        hits, add = collector()
        _chunk_hits(chunk, kind, add)
        soft = {k: h for k, h in hits.items() if not (h["weight"] >= HARD and not _is_distinct(k))}
        for k, h in hits.items():
            if k not in soft:
                if k in hard:
                    hard[k]["count"] += h["count"]
                else:
                    hard[k] = h
        sc = sum(h["weight"] for h in soft.values())
        if sc > best_score:
            best, best_score = soft, sc
    hits = dict(best)
    for k, h in hard.items():
        hits[k] = h

    # Whole-document voice check for long prose: Claude/GPT prose avoids long sentences and
    # repeats words less than people do (Graphite 2026: MTLD d=+1.1, longest sentence 37 vs 74).
    if kind != "commit" and "uniform-voice" not in disabled:
        lens = _sentence_lengths(prose)
        words = re.findall(r"[a-z']+", prose.lower())
        if len(lens) >= 12 and len(words) >= 300:
            m = _mtld(words)
            if m > 130 and max(lens) < 38:
                hits["uniform-voice"] = {"id": "uniform-voice", "weight": 2, "count": 1,
                                         "msg": f"uniform voice: no sentence over {max(lens)} words and word variety "
                                                f"{m:.0f} (human prose is usually below 100)",
                                         "example": "vary sentence length and reuse plain words"}

    score = sum(h["weight"] for h in hits.values())
    order = sorted(hits.values(), key=lambda h: (-h["weight"], h["id"]))
    return score, order


def _is_distinct(rid: str) -> bool:
    return any(r[0] == rid and r[1] == "distinct" for r in RULES)


def threshold(config=None) -> int:
    try:
        return int(os.environ.get("PROSE_GUARD_THRESHOLD", (config or {}).get("threshold", 3)))
    except ValueError:
        return 3


def would_block(score, hits, config=None) -> bool:
    return score >= threshold(config) or any(h["weight"] >= HARD for h in hits)


def evaluate(text: str, kind: str = "doc"):
    """Return (blocked, [rule ids]) for the eval harness."""
    score, hits = analyze(text, kind)
    return would_block(score, hits), [h["id"] for h in hits]


# ---------- human override: allow markers ----------
#
# Claude can't exempt text by itself. It can only *request* an exemption by writing
#     prose-guard: allow <rule-id>[,<rule-id>...] -- <reason>
# in a comment on the paragraph (".tex": % ..., ".md": <!-- ... -->, Bash: # ...).
# "all" covers every rule. The hook then asks the human, showing the hits and the
# reason. The old "prose-guard: ignore" and "prose-guard: off/on" forms are treated
# as "allow all" requests, so they also go to the human.

MARKER = re.compile(r"prose-guard:\s*(?:allow\s+([\w,\s-]+?)(?:\s+--\s+(.*?))?\s*(?:-->|$)|(ignore|off))", re.I | re.M)


def split_marked(text: str):
    """Return (unmarked_text, [(paragraph_text, rule_ids, reason)])."""
    text = re.sub(r"prose-guard:\s*off(.*?)(prose-guard:\s*on|\Z)",
                  lambda m: "\n\n" + m.group(1).replace("\n\n", "\n") + " prose-guard: ignore\n\n",
                  text, flags=re.S | re.I)
    unmarked, marked = [], []
    for para in re.split(r"(\n\s*\n)", text):
        ms = list(MARKER.finditer(para))
        if not ms:
            unmarked.append(para)
            continue
        ids, reasons = set(), []
        for m in ms:
            if m.group(3):
                ids.add("all")
            else:
                ids |= {x.strip() for x in m.group(1).replace(",", " ").split() if x.strip()}
                if m.group(2):
                    reasons.append(m.group(2).strip())
        clean = MARKER.sub(" ", para)
        marked.append((clean, ids, "; ".join(reasons) or "(no reason given)"))
        unmarked.append("\n")
    return "".join(unmarked), marked


def _merge(into: dict, hits):
    for h in hits:
        if h["id"] in into:
            into[h["id"]]["count"] += h["count"]
            into[h["id"]]["weight"] = max(into[h["id"]]["weight"], h["weight"])
        else:
            into[h["id"]] = dict(h)


def decide(text: str, kind: str, latex: bool = False, config=None, strip_quotes: bool = True):
    """Return (decision, enforced_hits, requested, score).

    decision: "deny"  -> fix it (Claude retries)
              "ask"   -> Claude requested an exemption; a human approves or rejects
              "warn"  -> soft hits only; write goes through with a note
              "ok"
    requested: list of (hit, reason) that Claude asked to keep.
    """
    config = config or {}
    unmarked, marked = split_marked(text)
    enforced, requested = {}, []
    _merge(enforced, analyze(unmarked, kind, strip_quotes, latex, config)[1])
    for para, ids, reason in marked:
        for h in analyze(para, kind, strip_quotes, latex, config)[1]:
            if "all" in ids or h["id"] in ids:
                requested.append((h, reason))
            else:
                _merge(enforced, [h])
    e_hits = sorted(enforced.values(), key=lambda h: (-h["weight"], h["id"]))
    e_score = sum(h["weight"] for h in e_hits)
    if would_block(e_score, e_hits, config):
        return "deny", e_hits, requested, e_score
    if requested:
        r_hits = [h for h, _ in requested]
        if would_block(e_score + sum(h["weight"] for h in r_hits), e_hits + r_hits, config):
            return "ask", e_hits, requested, e_score
    if e_hits:
        return "warn", e_hits, requested, e_score
    return "ok", e_hits, requested, e_score


def format_hits(hits) -> str:
    lines = []
    for h in hits[:MAX_RULES_SHOWN]:
        times = f" x{h['count']}" if h["count"] > 1 else ""
        tag = "artifact" if h["id"] in ARTIFACT_RULES else ("blocks" if h["weight"] >= HARD else "soft")
        lines.append(f"- [{h['id']}, {tag}, weight {h['weight']}{times}] {h['msg']}: ...{h['example']}...")
    if len(hits) > MAX_RULES_SHOWN:
        lines.append(f"- ...and {len(hits) - MAX_RULES_SHOWN} more rules")
    return "\n".join(lines)


# ---------- project config ----------
#
# Optional .prose-guard.json at the project root (found by walking up from cwd):
#   {"disable": ["leverage"], "exempt_macros": ["fromreport"], "threshold": 3,
#    "skip_paths": ["report/"], "extensions": [".tex"]}
# Protect it from Claude with a permissions deny rule, e.g.
#   "deny": ["Edit(.prose-guard.json)", "Write(.prose-guard.json)"]

def load_config(cwd: str) -> dict:
    d = os.path.abspath(cwd or os.getcwd())
    while True:
        f = os.path.join(d, ".prose-guard.json")
        if os.path.isfile(f):
            try:
                cfg = json.load(open(f, encoding="utf-8"))
                cfg["_root"] = d
                return cfg
            except Exception:
                return {}
        parent = os.path.dirname(d)
        if parent == d:
            return {}
        d = parent


# ---------- hook plumbing ----------

def extract_command_prose(cmd: str):
    """Return (text, where) for git commit / gh pr|issue commands, else (None, None).

    Shell comments ("# prose-guard: allow ...") are kept as a trailing paragraph so
    they can request an exemption without ending up in the message.
    """
    is_commit = re.search(r"\bgit\b(\s+-[cC]\s+\S+)*\s+commit\b", cmd)
    is_gh = re.search(r"\bgh\s+(pr|issue)\s+(create|edit|comment|review)\b", cmd)
    if not (is_commit or is_gh):
        return None, None
    where = "git commit message" if is_commit else "gh pr/issue text"
    markers = [m.group(0) for m in re.finditer(r"#\s*prose-guard:.*$", cmd, re.M)]
    cmd = re.sub(r"#\s*prose-guard:.*$", "", cmd, flags=re.M)
    parts = [m.group(2) for m in re.finditer(r"<<-?\s*['\"]?(\w+)['\"]?\s*\n(.*?)\n\s*\1\b", cmd, re.S)]
    try:
        toks = shlex.split(re.sub(r"<<-?\s*['\"]?(\w+)['\"]?\s*\n.*?\n\s*\1\b", "", cmd, flags=re.S))
    except ValueError:
        toks = []
    flags = {"-m", "--message", "--body", "-b", "--title", "-t"}
    for i, t in enumerate(toks):
        if t in flags and i + 1 < len(toks):
            parts.append(toks[i + 1])
        elif re.match(r"(--message|--body|--title)=", t):
            parts.append(t.split("=", 1)[1])
    text = "\n\n".join(p for p in parts if p and not p.startswith("$("))
    text = re.sub(r"^(co-authored-by|signed-off-by|claude-session):.*$", "", text, flags=re.I | re.M)
    if text and markers:
        # a Bash marker applies to the whole message
        text = re.sub(r"\n\s*\n", "\n", text) + " " + " ".join(m.lstrip("# ") for m in markers)
    return (text or None), where


def code_comments(src: str) -> str:
    parts = re.findall(r'"""(.*?)"""|\'\'\'(.*?)\'\'\'', src, re.S)
    out = [a or b for a, b in parts]
    out += re.findall(r"(?:^|\s)(?:#|//)\s?(.*)$", src, re.M)
    out += re.findall(r"/\*(.*?)\*/", src, re.S)
    return "\n\n".join(out)


def handle_stop(data: dict) -> int:
    if os.environ.get("PROSE_GUARD_STOP", "").lower() == "off" or data.get("stop_hook_active"):
        return 0
    config = load_config(data.get("cwd", ""))
    msg = data.get("last_assistant_message") or ""
    msg = MARKER.sub(" ", msg)  # no self-exemption in chat replies
    score, hits = analyze(msg, "chat", config=config)
    if not would_block(score, hits, config):
        return 0
    reason = (
        f"prose-guard: your last reply scored {score} (block at {threshold(config)}) for AI-sounding patterns:\n"
        f"{format_hits(hits)}\n"
        "Send a corrected version of only the affected sentences, with no preamble and no apology. "
        "If a flagged phrase is a quotation or the literal subject under discussion, reply with just: "
        "(prose-guard: false positive)"
    )
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def _out(obj) -> int:
    print(json.dumps(obj))
    return 0


def handle_pre_tool(data: dict) -> int:
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    config = load_config(data.get("cwd", ""))
    kind, text, where, latex = "doc", "", "", False
    exts = PROSE_EXTS | set(config.get("extensions", []))
    if tool in ("Write", "Edit", "MultiEdit"):
        path = ti.get("file_path", "")
        rel = os.path.relpath(os.path.abspath(path), config["_root"]) if config.get("_root") else path
        if any(rel.startswith(sp) for sp in config.get("skip_paths", [])):
            return 0
        base, ext = os.path.splitext(os.path.basename(path))
        ext = ext.lower()
        if tool == "Write":
            text = ti.get("content", "")
        elif tool == "Edit":
            text = ti.get("new_string", "")
        else:
            text = "\n\n".join(e.get("new_string", "") for e in ti.get("edits", []))
        if ext in exts or (not ext and base.lower() in PROSE_BASENAMES):
            latex = ext == ".tex"
        elif ext in CODE_EXTS and os.environ.get("PROSE_GUARD_CODE_COMMENTS", "").lower() == "on":
            text = code_comments(text)
        else:
            return 0
        where = path
    elif tool == "Bash":
        text, where = extract_command_prose(ti.get("command", ""))
        if not text:
            return 0
        kind = "commit"
    else:
        return 0

    decision, hits, requested, score = decide(text, kind, latex, config)
    th = threshold(config)
    if decision == "deny":
        reason = (f"prose-guard blocked this write to {where} (score {score}, block at {th}). "
                  f"Rewrite these:\n{format_hits(hits)}\n"
                  "If a hit is warranted (assignment or teammate wording, a quotation, a term of art), keep it "
                  "and add a comment on that paragraph: 'prose-guard: allow <rule-id> -- <reason>'. "
                  "The user will be asked to approve it. Don't add markers to dodge rewrites.")
        return _out({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                            "permissionDecisionReason": reason}})
    if decision == "ask":
        lines = []
        for h, why in requested[:MAX_RULES_SHOWN]:
            tag = "ARTIFACT " if h["id"] in ARTIFACT_RULES else ""
            lines.append(f"- {tag}[{h['id']}] ...{h['example']}...  Claude's reason: {why}")
        reason = (f"prose-guard: Claude wants to keep flagged wording in {where}.\n" + "\n".join(lines) +
                  "\nApprove to keep it, or reject and tell Claude to rewrite.")
        return _out({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                            "permissionDecisionReason": reason}})
    if decision == "warn":
        note = (f"prose-guard (soft, not blocking) in {where}:\n{format_hits(hits)}\n"
                "Replace these unless they are warranted.")
        return _out({"systemMessage": f"prose-guard: soft hits in {where}: "
                                      + ", ".join(h["id"] for h in hits),
                     "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": note}})
    return 0


def cli(argv) -> int:
    path = argv[argv.index("--check") + 1] if len(argv) > argv.index("--check") + 1 else "-"
    kind = argv[argv.index("--kind") + 1] if "--kind" in argv else "doc"
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    config = load_config(os.getcwd())
    decision, hits, requested, score = decide(text, kind, path.endswith(".tex"), config)
    print(f"score {score} (block at {threshold(config)}): {decision.upper()}")
    if hits:
        print(format_hits(hits))
    for h, why in requested:
        print(f"- requested exemption [{h['id']}] ...{h['example']}...  reason: {why}")
    return 1 if decision in ("deny", "ask") else 0


def main() -> int:
    if "--check" in sys.argv:
        return cli(sys.argv)
    if os.environ.get("PROSE_GUARD", "").lower() == "off":
        return 0
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    event = data.get("hook_event_name")
    if event == "Stop":
        return handle_stop(data)
    if event == "PreToolUse":
        return handle_pre_tool(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
