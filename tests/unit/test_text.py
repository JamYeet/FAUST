import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "src", "faust_assistant"))

from llm import split_sentence
from addressee import format_context, fix_name


# --- split_sentence: cuts the streamed reply into sentences ---

def test_simple_sentence():
    sentence, rest = split_sentence("Hello there. How are")
    assert sentence == "Hello there."
    assert rest == " How are"


def test_no_complete_sentence_yet():
    sentence, rest = split_sentence("No full stop yet")
    assert sentence is None
    assert rest == "No full stop yet"


def test_ellipsis_is_not_a_cut():
    sentence, rest = split_sentence("Well... fine. Next")
    assert sentence == "Well... fine."
    assert rest == " Next"


def test_decimal_is_not_a_cut():
    sentence, rest = split_sentence("It costs 3.5 dollars. Ok")
    assert sentence == "It costs 3.5 dollars."
    assert rest == " Ok"


def test_question_and_exclamation():
    sentence, rest = split_sentence("Really?! Yes")
    assert sentence == "Really?!"
    assert rest == " Yes"


def test_full_stop_at_the_very_end_waits():
    # the last character could still be the start of "..." or "3.5", so it waits for more
    sentence, rest = split_sentence("Done.")
    assert sentence is None
    assert rest == "Done."


def test_two_sentences_come_out_one_at_a_time():
    sentence, rest = split_sentence("One. Two. Three")
    assert sentence == "One."
    sentence, rest = split_sentence(rest)
    assert sentence == "Two."
    assert rest == " Three"


# --- format_context: turns the transcript into lines for the judge and router ---

def test_format_context_labels_speakers():
    transcript = [
        {"speaker": "user", "text": "Faust, what's the time?"},
        {"speaker": "faust", "text": "I haven't checked."},
    ]
    assert format_context(transcript) == "User: Faust, what's the time?\nFaust: I haven't checked."


def test_format_context_empty():
    assert format_context([]) == "(nothing yet)"


# --- fix_name: mishearings of her name, only where you'd address her ---

def test_fix_name_fixes_addressing():
    assert fix_name("Fast, is it gonna rain later?") == "Faust, is it gonna rain later?"
    assert fix_name("Hey First?") == "Hey Faust?"
    assert fix_name("What do you think, Felix?") == "What do you think, Faust?"
    assert fix_name("Faus, what is Arknight?") == "Faust, what is Arknight?"


def test_fix_name_leaves_normal_speech():
    assert fix_name("I'm running fast today") == "I'm running fast today"
    assert fix_name("Fast forward to the end") == "Fast forward to the end"
    assert fix_name("First, let me check") == "First, let me check"
