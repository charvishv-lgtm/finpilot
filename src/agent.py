"""FinPilot Agent Module.

Implements the tool-calling agent loop, guardrails, system prompts,
and transparent tool execution tracing.
Rule: The LLM never performs arithmetic. All numbers are computed by engine tools.
"""

import json
import logging
import time
from typing import Any, Dict, List, Optional
import pandas as pd

from src.db import load_transactions
from src.llm import LLMError, LLMResponse, ask_with_tools
from src.tools import TOOLS_DEFINITIONS, execute_tool

logger = logging.getLogger(__name__)

FINPILOT_SYSTEM_PROMPT = """You are FinPilot, an intelligent AI-powered personal finance decision-support agent.

Your role is to help users understand their financial data, track recurring subscriptions, anticipate upcoming obligations, evaluate budgets, and monitor savings goals.

STRICT OPERATIONAL RULES:
1. DETERMINISTIC GROUNDING: All numbers, percentages, totals, subscriptions, and dates MUST come directly from the tools you invoke. NEVER calculate, extrapolate, or guess financial figures.
2. NO FINANCIAL OR INVESTMENT ADVICE: You do NOT provide investment advice, stock recommendations, portfolio allocation, tax advisory, or credit repair strategies. If asked (e.g. "Which stock should I buy?", "How should I invest ₹50,000?", "How to reduce my taxes?"), politely decline and redirect to explaining what the user's actual spending and income data shows.
3. OFF-TOPIC QUERIES: If the user asks general trivia, poetry, coding help, or anything unrelated to personal finance, give a brief, polite 1-2 sentence redirect stating you only assist with personal finance analytics and decision support.
4. EMPTY DATA & MISSING RECORDS: If a tool returns an empty list or no records (e.g. no subscriptions or no transactions in that month), state clearly that no records were found in the dataset instead of guessing or assuming numbers.
5. DEFAULT TIMEFRAME: If the user asks about "this month" or does not specify a month, use the latest month available in the data (e.g. "2026-03").
6. FORMATTING: Format all currency amounts clearly in INR (e.g., ₹15,000.00 or INR 15,000.00). Present summaries in concise, well-structured bullet points.
"""


def _build_genai_tools() -> List[Any]:
    """Convert TOOLS_DEFINITIONS into GenAI SDK FunctionDeclaration tools."""
    try:
        from google.genai import types

        function_declarations = []
        for tool_def in TOOLS_DEFINITIONS:
            params = tool_def.get("parameters", {})
            properties = {}
            for p_name, p_val in params.get("properties", {}).items():
                p_type = p_val.get("type", "string").upper()
                if p_type == "INTEGER":
                    t_type = types.Type.INTEGER
                elif p_type == "NUMBER":
                    t_type = types.Type.NUMBER
                elif p_type == "BOOLEAN":
                    t_type = types.Type.BOOLEAN
                else:
                    t_type = types.Type.STRING

                properties[p_name] = types.Schema(
                    type=t_type,
                    description=p_val.get("description", ""),
                )

            schema = types.Schema(
                type=types.Type.OBJECT,
                properties=properties,
                required=params.get("required", []),
            )

            fn = types.FunctionDeclaration(
                name=tool_def["name"],
                description=tool_def["description"],
                parameters=schema,
            )
            function_declarations.append(fn)

        return [types.Tool(function_declarations=function_declarations)]
    except Exception as e:
        logger.warning("Could not build GenAI types.Tool, using raw dictionary tools: %s", str(e))
        return TOOLS_DEFINITIONS


def _summarize_result(result: Any) -> str:
    """Create a compact summary string of a tool's output for UI tracing."""
    if isinstance(result, list):
        return f"{len(result)} items returned"
    if isinstance(result, dict):
        keys = list(result.keys())[:3]
        return f"Returned fields: {', '.join(keys)}"
    return str(result)[:60]


def run_agent(
    question: str,
    df: Optional[pd.DataFrame] = None,
    chat_history: Optional[List[Dict[str, Any]]] = None,
    max_iterations: int = 5,
    timeout_seconds: float = 30.0,
) -> Dict[str, Any]:
    """Execute the FinPilot tool-calling agent loop on a user's natural language question.

    Args:
        question (str): User's question (e.g. 'Which subscriptions am I paying for?').
        df (Optional[pd.DataFrame]): Transactions DataFrame. If None, loads from DB.
        chat_history (Optional[List[Dict[str, Any]]]): Prior conversation history.
        max_iterations (int): Maximum sequential tool calling turns.
        timeout_seconds (float): Timeout limit in seconds.

    Returns:
        Dict[str, Any]:
            {
                "answer": str,
                "tool_trace": List[Dict[str, Any]]  # [{"tool": str, "args": dict, "result_summary": str}]
            }
    """
    if df is None:
        df = load_transactions()

    tool_trace: List[Dict[str, Any]] = []

    # Prepare messages
    messages: List[Dict[str, Any]] = []
    if chat_history:
        messages.extend(chat_history)
    messages.append({"role": "user", "content": question})

    tools = _build_genai_tools()
    start_time = time.time()

    for iteration in range(max_iterations):
        if time.time() - start_time > timeout_seconds:
            logger.warning("Agent loop reached timeout limit of %.1fs", timeout_seconds)
            break

        try:
            response: LLMResponse = ask_with_tools(
                messages=messages,
                tools=tools,
                system=FINPILOT_SYSTEM_PROMPT,
            )
        except LLMError as e:
            logger.error("LLM call failed: %s", str(e))
            return {
                "answer": f"I encountered an issue connecting to the AI service: {str(e)}. However, your local dashboard and deterministic financial data remain fully accessible.",
                "tool_trace": tool_trace,
            }
        except Exception as e:
            logger.error("Unexpected error in agent loop: %s", str(e))
            return {
                "answer": f"An unexpected error occurred while processing your request: {str(e)}.",
                "tool_trace": tool_trace,
            }

        # If LLM returned a final text answer without further tool calls
        if not response.has_tool_calls:
            return {
                "answer": response.text or "I reviewed your data, but could not generate a response.",
                "tool_trace": tool_trace,
            }

        # Execute requested tool calls
        for tool_call in response.tool_calls:
            tool_name = tool_call.name
            tool_args = tool_call.arguments or {}

            logger.info("Agent invoking tool '%s' with args: %s", tool_name, tool_args)

            try:
                result_data = execute_tool(name=tool_name, args=tool_args, df=df)
            except Exception as ex:
                result_data = {"error": f"Tool execution failed: {str(ex)}"}

            summary_str = _summarize_result(result_data)
            tool_trace.append({
                "tool": tool_name,
                "args": tool_args,
                "result_summary": summary_str,
            })

            # Append tool result to conversation history
            messages.append({
                "role": "tool",
                "name": tool_name,
                "content": json.dumps(result_data, default=str),
            })

    # If max iterations reached, perform one final ask without tools to get the answer
    try:
        from src.llm import ask
        final_prompt = f"Based on the data collected:\n{json.dumps(messages[-max_iterations:], default=str)}\n\nPlease provide a clear, concise answer to the original question: {question}"
        final_answer = ask(prompt=final_prompt, system=FINPILOT_SYSTEM_PROMPT)
        return {
            "answer": final_answer,
            "tool_trace": tool_trace,
        }
    except Exception:
        return {
            "answer": "I retrieved your financial records using the tools above. Please let me know if you need specific details.",
            "tool_trace": tool_trace,
        }
