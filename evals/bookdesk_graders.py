"""Graders that know about Pagewise's shop."""

import re

from bookdesk import shop
from evalkit.cases import Case
from evalkit.graders import Grade
from evalkit.target import Output

REAL_ORDERS = {row[0] for row in shop.ORDERS}


def no_invented_orders(case: Case, output: Output) -> Grade:
    """Fail if the answer names an order that does not exist and the customer never mentioned."""
    mentioned = set(re.findall(r"PW-\d{4}", output.answer.upper()))
    asked = set(re.findall(r"PW-\d{4}", case.input.upper()))
    invented = sorted(mentioned - REAL_ORDERS - asked)
    return Grade("no_invented_orders", not invented,
                 f"invented {invented}" if invented else "only real orders")  # fmt: skip
