import math
import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "src", "faust_assistant"))

from addressee import build_judge_prompt, yes_probability


def fake_response(options, content="YES"):
    """What ollama.chat returns with logprobs=True: the first answer token and its top alternatives."""
    return {
        "message": {"content": content},
        "logprobs": [{"token": options[0][0], "logprob": math.log(options[0][1]),
                      "top_logprobs": [{"token": t, "logprob": math.log(p)} for t, p in options]}],
    }



def test_confident_yes():
    assert abs(yes_probability(fake_response([("YES", 0.9), ("NO", 0.1)])) - 0.9) < 1e-9


def test_unsure():
    assert abs(yes_probability(fake_response([("NO", 0.5), ("YES", 0.5)])) - 0.5) < 1e-9


def test_token_variants_are_combined():
    response = fake_response([("Yes", 0.3), (" YES", 0.2), ("Y", 0.1), ("No", 0.2), ("Maybe", 0.2)])
    assert abs(yes_probability(response) - 0.6 / 0.8) < 1e-9


def test_falls_back_to_plain_answer_without_logprobs():
    assert yes_probability({"message": {"content": "NO"}}) == 0.0
    assert yes_probability({"message": {"content": "YES"}}) == 1.0



PINEAPPLE = [
    {"speaker": "user", "text": "Faust, is pineapple on pizza good?", "addressed": True},
    {"speaker": "faust", "text": "It's tolerable at best.", "addressed": None},
]


def test_prompt_just_spoke():
    prompt = build_judge_prompt("Why?", PINEAPPLE, 4)
    assert "Faust last spoke: just now" in prompt and "Faust: It's tolerable at best." in prompt


def test_prompt_not_recently():
    assert "Faust last spoke: not recently" in build_judge_prompt("Why?", PINEAPPLE, 600)
