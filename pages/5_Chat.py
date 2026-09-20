"""FinPilot Natural Language Decision Support Chat Page (Feature F11).

Provides an interactive chat interface powered by deterministic tool calling,
transparent step-by-step reasoning traces, and preset financial questions.
"""

import streamlit as st

from src.agent import run_agent
from src.auth import require_login
from src.ui_helpers import empty_state, get_transactions

# 1. Login Protection
require_login()

st.set_page_config(page_title="FinPilot - Financial AI Assistant", page_icon="💬", layout="wide")

df = get_transactions()
if df.empty:
    empty_state()
    st.stop()

st.title("💬 FinPilot Decision Support AI")
st.caption("FinPilot explains your data; it does not give investment or financial advice.")

# 2. Preset Example Question Buttons
st.markdown("##### ⚡ Quick Questions")
col1, col2, col3, col4 = st.columns(4)

preset_prompt = None

with col1:
    if st.button("🏆 Top Spending", help="Where did I spend the most this month?", use_container_width=True):
        preset_prompt = "Where did I spend the most this month?"

with col2:
    if st.button("🔁 Subscriptions", help="Which subscriptions am I paying for?", use_container_width=True):
        preset_prompt = "Which subscriptions am I paying for?"

with col3:
    if st.button("📈 Spending Increases", help="What expenses increased compared with last month?", use_container_width=True):
        preset_prompt = "What expenses increased compared with last month?"

with col4:
    if st.button("🎯 Committed Budget", help="How much of my budget is already committed?", use_container_width=True):
        preset_prompt = "How much of my budget is already committed?"

# 3. Chat History Initialization
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Hello! I am **FinPilot**, your transparent personal finance decision-support assistant.\n\n"
                "I analyze your actual bank statements using deterministic calculations to answer questions "
                "about your cashflow, budgets, recurring subscriptions, and savings goals. "
                "Ask me anything or click a preset question above!"
            ),
            "tool_trace": [],
        }
    ]

# Render Existing History
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        trace = msg.get("tool_trace", [])
        if trace:
            with st.expander("🔍 How I got this (Deterministic Tool Trace)", expanded=False):
                for idx, step in enumerate(trace, start=1):
                    st.markdown(
                        f"**Step {idx}: `{step.get('tool')}`**\n"
                        f"- **Parameters:** `{step.get('args')}`\n"
                        f"- **Result Summary:** {step.get('result_summary')}"
                    )

# 4. Handle Input (from text input or preset button)
user_query = st.chat_input("Ask a question about your spending, subscriptions, budgets, or goals...")
prompt_to_process = preset_prompt or user_query

if prompt_to_process:
    # Add User Message
    st.session_state.messages.append({"role": "user", "content": prompt_to_process})
    with st.chat_message("user"):
        st.markdown(prompt_to_process)

    # Generate Assistant Response
    with st.chat_message("assistant"):
        with st.spinner("Analyzing financial transactions with deterministic tools..."):
            try:
                agent_result = run_agent(question=prompt_to_process, df=df)
                answer = agent_result.get("answer", "I could not generate an answer.")
                tool_trace = agent_result.get("tool_trace", [])
                
                st.markdown(answer)
                if tool_trace:
                    with st.expander("🔍 How I got this (Deterministic Tool Trace)", expanded=False):
                        for idx, step in enumerate(tool_trace, start=1):
                            st.markdown(
                                f"**Step {idx}: `{step.get('tool')}`**\n"
                                f"- **Parameters:** `{step.get('args')}`\n"
                                f"- **Result Summary:** {step.get('result_summary')}"
                            )

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer,
                    "tool_trace": tool_trace,
                })
            except Exception as e:
                error_msg = f"⚠️ An error occurred while communicating with the agent: {str(e)}"
                st.error(error_msg)
                st.session_state.messages.append({"role": "assistant", "content": error_msg, "tool_trace": []})

# Clear Chat Option
st.markdown("---")
if st.button("🗑️ Clear Chat History", type="secondary"):
    st.session_state.messages = []
    st.rerun()
