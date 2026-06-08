"""
LLM client abstraction.

The assistant talks to "an LLM that can reason about an incident" — it
shouldn't care whether that's the Anthropic API directly or Claude served
through Amazon Bedrock. Both expose the same Claude models; the only thing
that changes is *how you call them*. This module isolates that difference
behind one `analyze_incident()` interface so swapping providers is a one-line
config change, not a rewrite.

  * AnthropicClient — used for local development/demo (this is what the
    live demo in this repo runs against — get a key in minutes at
    console.anthropic.com).
  * BedrockClient   — drop-in for production AWS deployments where the
    assistant runs as a Lambda alongside the rest of your infrastructure,
    inherits IAM permissions instead of managing a separate API key, and
    keeps traffic inside your VPC. (See docs/runbook.md for setup.)

Select via the LLM_PROVIDER env var: "anthropic" (default) or "bedrock".
"""

import os
from abc import ABC, abstractmethod

DEFAULT_MODEL = "claude-sonnet-4-5-20250929"


class LLMClient(ABC):
    @abstractmethod
    def analyze_incident(self, prompt: str) -> str:
        """Send the incident-analysis prompt to the model and return its raw text response."""


class AnthropicClient(LLMClient):
    """Calls the Anthropic API directly. Used for local dev and this repo's live demo."""

    def __init__(self, api_key: str | None = None, model: str = DEFAULT_MODEL):
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key or os.environ["ANTHROPIC_API_KEY"])
        self._model = model

    def analyze_incident(self, prompt: str) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in response.content if block.type == "text")


class BedrockClient(LLMClient):
    """
    Calls Claude via Amazon Bedrock's Converse API.

    Production-shaped on purpose: no API key to manage or rotate — auth is
    whatever IAM role the Lambda/ECS task already runs under, and the model
    ID below maps to the same Claude model the Anthropic client uses.
    """

    def __init__(self, region: str | None = None, model_id: str | None = None):
        import boto3

        self._client = boto3.client("bedrock-runtime", region_name=region or os.environ.get("AWS_REGION", "us-east-1"))
        self._model_id = model_id or os.environ.get(
            "BEDROCK_MODEL_ID", "anthropic.claude-sonnet-4-5-20250929-v1:0"
        )

    def analyze_incident(self, prompt: str) -> str:
        response = self._client.converse(
            modelId=self._model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 1024},
        )
        return "".join(
            block["text"] for block in response["output"]["message"]["content"] if "text" in block
        )


def build_llm_client() -> LLMClient:
    """Factory — reads LLM_PROVIDER from the environment and returns the matching client."""
    provider = os.environ.get("LLM_PROVIDER", "anthropic").lower()
    if provider == "anthropic":
        return AnthropicClient()
    if provider == "bedrock":
        return BedrockClient()
    raise ValueError(f"Unknown LLM_PROVIDER '{provider}' — expected 'anthropic' or 'bedrock'")
