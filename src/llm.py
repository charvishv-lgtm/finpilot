"""FinPilot LLM Provider-Agnostic Wrapper Module.

Provides standard interfaces `ask` and `ask_with_tools` with exponential backoff retries,
automatic environment/secrets configuration, and normalized response structures.
Supports google-genai (default) and anthropic.
"""

import os
import time
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """Custom exception for LLM configuration, network, or execution errors."""
    pass


@dataclass
class ToolCall:
    """Normalized tool call structure for agent orchestration."""
    name: str
    arguments: Dict[str, Any]
    id: Optional[str] = None


@dataclass
class LLMResponse:
    """Normalized LLM response structure supporting both text and tool calls."""
    text: Optional[str] = None
    tool_calls: List[ToolCall] = field(default_factory=list)

    @property
    def has_tool_calls(self) -> bool:
        return len(self.tool_calls) > 0


def get_llm_config() -> Dict[str, str]:
    """Retrieve LLM provider, API key, and model name from Streamlit secrets or environment variables."""
    provider = None
    api_key = None
    model = None

    # 1. Streamlit secrets priority (Cloud deployment)
    try:
        import streamlit as st
        if hasattr(st, "secrets"):
            if "LLM_PROVIDER" in st.secrets:
                provider = str(st.secrets["LLM_PROVIDER"]).lower().strip()
            if "LLM_API_KEY" in st.secrets:
                api_key = str(st.secrets["LLM_API_KEY"]).strip()
            if "LLM_MODEL" in st.secrets:
                model = str(st.secrets["LLM_MODEL"]).strip()
    except Exception:
        pass

    # 2. Environment variables fallback (Local development)
    if not provider:
        provider = os.getenv("LLM_PROVIDER", "google-genai").lower().strip()
    if not api_key:
        api_key = os.getenv("LLM_API_KEY", "").strip()
    if not model:
        model = os.getenv("LLM_MODEL", "").strip()

    # 3. Model defaults
    if not model:
        if "anthropic" in provider:
            model = "claude-3-5-sonnet-20241022"
        else:
            model = "gemini-2.5-flash"

    return {
        "provider": provider,
        "api_key": api_key,
        "model": model,
    }


def _execute_with_retry(func, max_retries: int = 3, base_delay: float = 1.0):
    """Execute a callable with exponential backoff retry on failure."""
    last_err = None
    for attempt in range(max_retries):
        try:
            return func()
        except Exception as e:
            last_err = e
            wait_time = base_delay * (2 ** attempt)
            logger.warning("LLM call failed (attempt %d/%d): %s. Retrying in %.1fs...", attempt + 1, max_retries, str(e), wait_time)
            if attempt < max_retries - 1:
                time.sleep(wait_time)
    raise LLMError(f"LLM request failed after {max_retries} attempts: {str(last_err)}") from last_err


def ask(prompt: str, system: Optional[str] = None, json_mode: bool = False, temperature: float = 0.2) -> str:
    """Send a prompt to the configured LLM and return the text response.

    Args:
        prompt (str): User prompt / content.
        system (Optional[str]): System instructions.
        json_mode (bool): Whether to enforce JSON output format.
        temperature (float): Sampling temperature (default 0.2).

    Returns:
        str: Text response from the model.

    Raises:
        LLMError: If credentials are missing or API request fails.
    """
    config = get_llm_config()
    api_key = config["api_key"]
    provider = config["provider"]
    model = config["model"]

    if not api_key or api_key == "your_gemini_api_key_here":
        raise LLMError(
            "LLM API key is not configured. Please set 'LLM_API_KEY' in your .env file or Streamlit secrets."
        )

    def _call_gemini() -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        gen_config = types.GenerateContentConfig(
            system_instruction=system if system else None,
            temperature=temperature,
            response_mime_type="application/json" if json_mode else None,
        )
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=gen_config,
        )
        if not response or not response.text:
            return ""
        return response.text.strip()

    def _call_anthropic() -> str:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        messages = [{"role": "user", "content": prompt}]
        params: Dict[str, Any] = {
            "model": model,
            "max_tokens": 4096,
            "messages": messages,
            "temperature": temperature,
        }
        if system:
            params["system"] = system
        response = client.messages.create(**params)
        text_blocks = [block.text for block in response.content if getattr(block, "type", "") == "text"]
        return "\n".join(text_blocks).strip()

    if "anthropic" in provider:
        return _execute_with_retry(_call_anthropic)
    else:
        return _execute_with_retry(_call_gemini)


def ask_with_tools(
    messages: List[Dict[str, Any]],
    tools: List[Any],
    system: Optional[str] = None,
    temperature: float = 0.2,
) -> LLMResponse:
    """Send conversation messages with tool definitions and receive a normalized response.

    Args:
        messages (List[Dict[str, Any]]): Conversation history in format:
            [{"role": "user"|"assistant"|"tool", "content": ..., "tool_call_id": ...}, ...]
        tools (List[Any]): List of tool declarations (functions or schema dictionaries).
        system (Optional[str]): System instructions.
        temperature (float): Sampling temperature.

    Returns:
        LLMResponse: Normalized response with either `text` or `tool_calls`.

    Raises:
        LLMError: If credentials are missing or API request fails.
    """
    config = get_llm_config()
    api_key = config["api_key"]
    provider = config["provider"]
    model = config["model"]

    if not api_key or api_key == "your_gemini_api_key_here":
        raise LLMError(
            "LLM API key is not configured. Please set 'LLM_API_KEY' in your .env file or Streamlit secrets."
        )

    def _call_gemini_tools() -> LLMResponse:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        
        # Build contents from messages
        contents = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "tool":
                # Tool response
                contents.append(
                    types.Part.from_function_response(
                        name=msg.get("name", "tool"),
                        response={"result": content},
                    )
                )
            elif role == "assistant":
                contents.append(types.Content(role="model", parts=[types.Part.from_text(text=str(content))]))
            else:
                contents.append(types.Content(role="user", parts=[types.Part.from_text(text=str(content))]))

        gen_config = types.GenerateContentConfig(
            system_instruction=system if system else None,
            temperature=temperature,
            tools=tools if tools else None,
        )

        response = client.models.generate_content(
            model=model,
            contents=contents,
            config=gen_config,
        )

        tool_calls: List[ToolCall] = []
        if response.function_calls:
            for fc in response.function_calls:
                args = dict(fc.args) if hasattr(fc, "args") and fc.args else {}
                tool_calls.append(ToolCall(name=fc.name, arguments=args, id=getattr(fc, "id", None)))

        text = response.text.strip() if response.text else None
        return LLMResponse(text=text, tool_calls=tool_calls)

    def _call_anthropic_tools() -> LLMResponse:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        params: Dict[str, Any] = {
            "model": model,
            "max_tokens": 4096,
            "messages": messages,
            "temperature": temperature,
            "tools": tools,
        }
        if system:
            params["system"] = system

        response = client.messages.create(**params)
        tool_calls = []
        text_blocks = []
        for block in response.content:
            if getattr(block, "type", "") == "tool_use":
                tool_calls.append(ToolCall(name=block.name, arguments=block.input, id=block.id))
            elif getattr(block, "type", "") == "text":
                text_blocks.append(block.text)

        text = "\n".join(text_blocks).strip() if text_blocks else None
        return LLMResponse(text=text, tool_calls=tool_calls)

    if "anthropic" in provider:
        return _execute_with_retry(_call_anthropic_tools)
    else:
        return _execute_with_retry(_call_gemini_tools)
