"""
app.py
Day 24 - Research Agent (Multi-Tool Agent)

Combines Day 22's calculator and Day 23's web search into ONE agent
that has both tools available at once, and can chain them - e.g.
search for a number, then calculate something using that number.

KEY DIFFERENCE FROM DAY 22-23: this loop can run MULTIPLE rounds,
not just one. The model might need: search -> get a number -> calculate
with that number -> THEN give the final answer. Each "round" is one
trip through the loop below.
"""

import os
import json
import streamlit as st
from groq import Groq, BadRequestError
from dotenv import load_dotenv

from calculator import calculate
from web_search import search_web

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# Both tools described together - the model picks whichever fits (or both)
tools = [
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": (
                "Evaluates a basic math expression and returns the result. "
                "Use this for ANY math calculation - addition, subtraction, "
                "multiplication, division, percentages - instead of guessing "
                "the answer yourself."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "A math expression to evaluate, e.g. '23 * 47' or '15 / 100 * 250'",
                    }
                },
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_web",
            "description": (
                "Searches the live internet for current information. "
                "Use this for recent events, news, current prices, or "
                "anything that may have changed after your training data. "
                "Do NOT use this for general knowledge you already know well, "
                "and do NOT use this for math - use calculate for that."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query, e.g. 'current Bitcoin price'",
                    }
                },
                "required": ["query"],
            },
        },
    },
]

# Maps tool name -> actual Python function to run
available_functions = {
    "calculate": calculate,
    "search_web": search_web,
}

MODEL = "openai/gpt-oss-120b"  # switched from llama-3.3-70b-versatile -
# that model frequently narrated tool calls as plain text instead of
# emitting real structured tool_calls. gpt-oss-120b is what Groq's own
# tool-use documentation uses as the example model, and is documented
# to handle structured tool calling more reliably.

MAX_ROUNDS = 5  # safety cap - prevents infinite tool-call loops


def ask_research_agent(user_question: str) -> tuple[str, list]:
    """
    Runs the multi-round tool-calling loop and returns:
    - the final answer (str)
    - a log of every tool call made along the way (list), so the UI
      can show the user exactly what the agent did, step by step
    """
    messages = [
        {
            "role": "system",
            "content": (
                "You have access to two tools: 'calculate' for math, and "
                "'search_web' for current/real-time information (prices, news, "
                "events, anything that may have changed since your training). "
                "You do NOT have real-time knowledge on your own - you MUST "
                "use the search_web tool whenever a question depends on current "
                "data, instead of saying you don't have access to real-time "
                "information. Only say you cannot answer if search_web actually "
                "fails or returns no useful result."
            ),
        },
        {"role": "user", "content": user_question},
    ]
    tool_call_log = []

    for round_num in range(MAX_ROUNDS):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=tools,
                tool_choice="auto",
            )
        except BadRequestError as e:
            if "tool_use_failed" in str(e):
                # Model botched its tool call syntax - retry this round
                # WITHOUT tools, and explicitly tell it tools are unavailable
                # right now, so it doesn't try to fake a tool call with no
                # schema to follow (which caused a second crash here before).
                fallback_messages = messages + [{
                    "role": "user",
                    "content": (
                        "(System note: tool calling failed and is temporarily "
                        "unavailable for this request. Do not attempt to call "
                        "any tool. Answer using only what you already know, "
                        "and clearly say if you cannot confirm current/live "
                        "information without search.)"
                    ),
                }]
                fallback = client.chat.completions.create(
                    model=MODEL,
                    messages=fallback_messages,
                    tools=tools,
                    tool_choice="none",
                )
                return fallback.choices[0].message.content, tool_call_log
            raise

        response_message = response.choices[0].message
        tool_calls = response_message.tool_calls

        if not tool_calls:
            return response_message.content, tool_call_log

        messages.append(response_message)

        for tool_call in tool_calls:
            function_name = tool_call.function.name
            function_args = json.loads(tool_call.function.arguments)
            function_to_call = available_functions[function_name]
            function_result = function_to_call(**function_args)

            tool_call_log.append({
                "round": round_num + 1,
                "tool": function_name,
                "args": function_args,
                "result": function_result,
            })

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "name": function_name,
                "content": function_result,
            })

    final_attempt = client.chat.completions.create(
        model=MODEL,
        messages=messages,
    )
    return final_attempt.choices[0].message.content, tool_call_log


# --- Streamlit UI ---
st.set_page_config(page_title="Day 24 - Research Agent", page_icon="🕵️")
st.title("🕵️ Day 24 — Research Agent")
st.caption("This agent has BOTH a calculator and web search. Try a question that needs both, in sequence.")

st.info(
    "💡 Try: \"What's 15% of the current Bitcoin price?\" — this needs search first, "
    "then a calculation using what it found.",
    icon="💡"
)

user_input = st.text_input("Ask something:", placeholder="What's 15% of the current Bitcoin price?")

if st.button("Ask"):
    if user_input.strip() == "":
        st.warning("Please type a question first.")
    else:
        with st.spinner("Researching..."):
            answer, tool_log = ask_research_agent(user_input)

        if tool_log:
            with st.expander(f"🔧 Agent used {len(tool_log)} tool call(s) - click to see the steps"):
                for step in tool_log:
                    st.write(f"**Round {step['round']} — called `{step['tool']}`**")
                    st.write(f"Arguments: `{step['args']}`")
                    st.write(f"Result: {step['result'][:300]}")
                    st.divider()

        st.write("**Answer:**")
        st.write(answer)