"""Dollars per million tokens (input, output), from each provider's pricing page.

Prices change: check them before quoting a cost, and add any model you use.
Gemini: https://ai.google.dev/gemini-api/docs/pricing (paid tier; the free tier costs nothing).
"""

PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.8-flash": (1.50, 7.50),  # from 1 January 2027
    "gemini-4-hydrogen": (1.50, 7.50),
    "gemini-4-neon": (3.00, 15.00),
    "llama3.2": (0.0, 0.0),  # runs on your machine
}


def cost(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """None when the price is unknown, so a report never shows a made-up $0."""
    if model not in PRICES:
        return None
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
