import os
import sys

target_dir = os.path.join(os.path.dirname(__file__), "..", "src", "faust_assistant")
sys.path.append(target_dir)

from llm import generate_reply, MODEL
print(f"Model: {MODEL}\n")

TESTS = [
    ["Hey Faust, how's it going?"],
    ["Tell me about yourself."],
    ["What do you think of pineapple on pizza?"],
    ["What's the capital of Australia?"],
    ["What's 17 times 23?"],
    ["Do you remember what we talked about yesterday?"],
    ["What's the weather like today?"],
    ["Are you an AI?"],
    ["Can you write me a list of five fruits?"],
    ["What's the capital of Australia?", "Wait, are you sure? I thought it was Sydney."],
]

for test in TESTS:
    history = [] 
    
    for message in test:
        print(f"User: {message}")
        reply = generate_reply(history, message)
        print(f"Faust: {reply}\n")
        
    print("=" * 40)