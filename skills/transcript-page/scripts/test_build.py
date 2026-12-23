import pytest

from build import InputError, paragraphs, render

TPL = "<nav>{{LINKS}}</nav><main>{{BODY}}</main>{{WORDS}}"


def seg(sec, text):
    return {"startMs": sec * 1000, "text": text}


def test_sentence_straddling_a_chapter_goes_where_most_of_it_is():
    segs = [seg(0, "Intro ends here."), seg(8, "This sentence starts"), seg(9, "just before"),
            seg(10, "the new chapter and runs on into it a long way.")]
    paras = paragraphs(segs, [0, 10])
    assert [p["ch"] for p in paras] == [0, 1]
    assert paras[1]["words"][0] == "This"


def test_paragraphs_split_at_sixty_words_and_keep_start_time():
    segs = [seg(i, "one two three four five six seven eight nine ten.") for i in range(13)]
    paras = paragraphs(segs, [0])
    assert [len(p["words"]) for p in paras] == [60, 60, 10]
    assert paras[1]["start"] == 6


def test_render_applies_fixes_escapes_and_counts_words():
    data = {"segments": [seg(0, "I use cloud code <daily>.")], "chapters": [[0, "A & B"]],
            "fixes": [["cloud code", "Claude Code"]]}
    page, n = render(data, TPL)
    assert "Claude Code &lt;daily&gt;." in page
    assert "A &amp; B" in page and page.endswith("5")
    assert n == 1


def test_case_insensitive_fix():
    data = {"segments": [seg(0, "Edit Cloud MD now.")], "chapters": [[0, "x"]],
            "fixes": [[r"\bcloud ?md\b", "CLAUDE.md", "i"]]}
    assert "Edit CLAUDE.md now." in render(data, TPL)[0]


@pytest.mark.parametrize("data, msg", [
    ({"segments": [], "chapters": [[0, "x"]]}, "segments"),
    ({"segments": [seg(0, "a.")], "chapters": [[5, "x"]]}, "starting at 0"),
    ({"segments": [seg(0, "a.")], "chapters": [[0, "x"], [0, "y"]]}, "ascending"),
])
def test_bad_input_names_the_problem(data, msg):
    with pytest.raises(InputError, match=msg):
        render(data, TPL)


def test_template_without_placeholders_fails():
    with pytest.raises(InputError, match="LINKS"):
        render({"segments": [seg(0, "a.")], "chapters": [[0, "x"]]}, "<main>{{BODY}}</main>")
