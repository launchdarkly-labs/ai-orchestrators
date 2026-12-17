"""Shared pricing information for all orchestrators.

Centralized pricing per 1K tokens for cost estimation across current and legacy models.
"""

PRICING = {
    # Claude models
    "claude-sonnet-5-5": {"input": 0.002, "output": 0.010},
    "claude-sonnet-5": {"input": 0.002, "output": 0.010},
    "claude-haiku-5-5": {"input": 0.0001, "output": 0.0005},
    "claude-opus-5-5": {"input": 0.004, "output": 0.020},
    "claude-sonnet-4-5": {"input": 0.003, "output": 0.015},
    "claude-3-5-sonnet-20241022": {"input": 0.003, "output": 0.015},
    # OpenAI models
    "gpt-6-luna": {"input": 0.0001, "output": 0.0005},
    "gpt-6.1-terra": {"input": 0.001, "output": 0.005},
    "gpt-6.2-sol": {"input": 0.010, "output": 0.040},
    "gpt-5": {"input": 0.015, "output": 0.075},
}


def calculate_cost(model_id: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate cost based on model and token counts."""
    if model_id not in PRICING:
        return 0.0

    pricing = PRICING[model_id]
    input_cost = (input_tokens / 1000) * pricing["input"]
    output_cost = (output_tokens / 1000) * pricing["output"]
    return input_cost + output_cost
