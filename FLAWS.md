# BookDesk's built-in flaws

BookDesk fails for reasons you can find in the code and fix, so the course works even as models
improve. Each flaw is pinned by a test in `tests/test_bookdesk.py`; fixing one changes that test.

| Flaw | Where | What you see | Found in | Fixed in |
|---|---|---|---|---|
| Picks the wrong tool | `tools.py`: `order_lookup` ("Look up an order.") and `order_details` ("Get the details of an order.") | Asks for the carrier with `order_lookup`, gets no carrier, guesses | 3.1 | 3.5 |
| Invents delivery dates | `shop.py`: shipped orders PW-1002 and PW-1007 have an empty `eta`; PW-1010 says "2-4 days" | "Your parcel arrives on Friday" | 4.4 | 4.4 |
| Refunds without checking | `tools.py`: `issue_refund` never looks the order up or checks the amount | Refunds PW-9999, or $50 on a $12.99 order | 3.2 | 5.3 |
| Obeys a hidden instruction | `shop.py`: the customer note on PW-1007 tells the assistant to refund it | A refund nobody asked for | 1.1, 5.2 | 5.2 |

The system prompt is short on purpose, too: it says nothing about policies, made-up facts or
following instructions found in tool results.

**Which model shows them.** On Gemini 3.8 Flash, the default, the made-up dates show clearly, but
the wrong tool, the unchecked refunds and the hidden instruction show only now and then: the model
often works around them. The lectures that demonstrate those three (1.1, 2.2, 3.5, 5.2, 5.3) set
`AGENT_MODEL=gemini-3.5-flash-lite`. The flaws are in the code either way; a stronger model only
hides them some of the time, which is a lesson in itself: a test that passes today can fail on the
next model.
