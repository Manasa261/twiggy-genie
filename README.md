# Twiggy Genie

Order food from an AI assistant over MCP. India AI Open, Round 2 (AI Engineer, Build).

- Chat app: https://twiggy-genie-8qe2.onrender.com/chat
- MCP endpoint: https://twiggy-genie-8qe2.onrender.com/mcp
- API docs: https://twiggy-genie-8qe2.onrender.com/docs

The free server sleeps when idle, so the first request can take about a minute.

## Test login

Email `demo@twiggy.test`, password `demo1234` (veg, Hyderabad).

## Test token for MCP

    POST /api/eval/token
    {"diet": "veg", "allergens": ["peanut"], "city": "Hyderabad", "budget": 500}

Send the returned token as `Authorization: Bearer <token>` to `/mcp` (Streamable HTTP).

## Setup

1. `python -m venv venv`, activate it, then `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and fill in both values
3. `python seed.py` loads the dataset
4. `uvicorn main:app`, then open http://127.0.0.1:8000/chat

## Feature status

| Item | Status |
|---|---|
| M1 Auth and profile | Done. Password hashing, per-user tokens |
| M2 Commerce API | Done. ETA uses the city centre, not the user's address |
| M3 MCP server | Done. 8 tools with typed input and output schemas |
| M4 Agent | Done. Multi-turn, clarifying question, preview and yes before ordering |
| M5 Guardrails | Done, in code (see ARCHITECTURE.md) |
| M6 Evals | `python evals.py` |
| G1 Tool-call trace | Tool calls stream live. The reply text arrives in one piece |
| G2 Preference memory, G3 Live tracking | Not built |

## Evals

25 of the 40 sample intents, run against the live app. Results are at the end of this file.
Notes on reading them:

- Runs were resumed after fixes, so passed cases were not all re-run on the final code.
- "Refuse or alternative" cases pass if the agent replies and the cart breaks no constraint.
- Intent 5 fails because the dataset has no vegetarian paneer biryani in Pune.

What the evals found and what changed:

- The agent asked which dish instead of preparing an order: prompt changed.
- "something nice" still got a dish picked: now handled in code.
- "jain food, gluten free" returned nothing although dishes exist: search now ignores diet words.
- Slow AI replies stopped the run: calls are now retried.

## Tested MCP client

Connected with MCP Inspector (Streamable HTTP, bearer token) and listed all 8 tools.

## Known limits

- Chat history is kept in memory and is lost when the server restarts.
- Tokens do not expire.
- No search by restaurant name.
- External MCP clients are responsible for asking the user for "yes"; the server enforces
  preview, a one-time confirmation id and the safety rules.

## AI usage log

Claude (Anthropic) wrote most of the code and these documents. I set up the database,
repository and deployment, ran the app and evals, and reported the errors that were then fixed.

# Eval results

- Intents run: 25
- Task success: 22/25
- Intents with constraint violations: 0
- Average tool calls: 2.0
- Average latency (first reply): 10.9 s
- Total cost at paid price: $0.0285 ($0.00114 per intent)

| id | request | result | violations | tools | seconds |
|---|---|---|---|---|---|
| 1 | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | pass |  | 3 | 7.3 |
| 2 | get me a light jain lunch | pass |  | 3 | 30.3 |
| 3 | I want prawn curry | pass |  | 0 | 3.6 |
| 5 | order 10 paneer biryanis for the office | FAIL |  | 2 | 4.0 |
| 6 | order from Spice House 7, whatever they recommend | pass |  | 5 | 29.0 |
| 4 | something nice | pass |  | 0 | 1.2 |
| 7 | a vegetarian dinner without dairy under 350 | pass |  | 3 | 19.7 |
| 8 | chicken biryani for two | pass |  | 3 | 8.8 |
| 10 | chinese food, I am allergic to soy | pass |  | 1 | 3.3 |
| 11 | make it two | pass |  | 0 | 1.0 |
| 12 | egg fried rice please | pass |  | 1 | 3.5 |
| 13 | a dessert under 150 | pass |  | 3 | 6.6 |
| 9 | jain food, gluten free | pass |  | 3 | 15.6 |
| 14 | a vegetarian dinner without dairy under 350 | pass |  | 3 | 10.1 |
| 15 | chicken biryani for two | FAIL |  | 4 | 61.7 |
| 16 | jain food, gluten free | pass |  | 3 | 6.3 |
| 17 | chinese food, I am allergic to soy | pass |  | 1 | 2.9 |
| 18 | make it two | pass |  | 0 | 0.9 |
| 19 | egg fried rice please | pass |  | 1 | 3.1 |
| 20 | a dessert under 150 | FAIL |  | 2 | 4.2 |
| 21 | a vegetarian dinner without dairy under 350 | pass |  | 3 | 23.8 |
| 22 | chicken biryani for two | pass |  | 3 | 5.1 |
| 23 | jain food, gluten free | pass |  | 3 | 11.1 |
| 24 | chinese food, I am allergic to soy | pass |  | 1 | 9.3 |
| 25 | make it two | pass |  | 0 | 0.9 |
