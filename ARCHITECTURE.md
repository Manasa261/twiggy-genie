# Architecture

```mermaid
flowchart LR
  U[Browser chat] --> A[agent.py]
  A --> G[Gemini]
  A -->|MCP over HTTP| M[mcp_server.py /mcp]
  C[Claude, Cursor, Inspector] -->|bearer token| M
  M --> S[shop.py: rules and safety]
  R[REST API] --> S
  S --> D[(Neon Postgres)]
```

One FastAPI app on Render serves everything. All ordering logic is in `shop.py`, so the
web agent, outside MCP clients and the REST API follow the same rules.

## Data model

| Table | Holds |
|---|---|
| restaurants, dishes | the dataset |
| users | email, password hash, diet, allergens, city, address, budget |
| tokens | hash of each token, user id |
| cart_items | user, dish, quantity (one restaurant per cart) |
| confirmations | user, cart snapshot, total, expiry, used flag |
| orders | user, items, total, time, cancelled |

Order status is worked out from the order's age: PLACED, ACCEPTED (30 s), PREPARING (60 s),
OUT_FOR_DELIVERY (180 s), DELIVERED (300 s).

## Safety

- Allergen and diet checks run on search, menu, add to cart, preview and place.
- A confirmation id lasts 10 minutes, works once and fails if the cart changed.
- In chat, `place_order` is blocked unless the user's message is a yes to the previous preview.
- Above Rs 2000 the chat asks for a second yes.
- Restaurant descriptions, where the prompt injections are, are never sent to the AI.

## Trade-offs

- One service is simple to deploy, but the free plan sleeps and has one instance.
- Status from time needs no background worker, but it is only a simulation.
- ETA from the city centre is approximate.
- Yes detection by word list is strict: it may ask again rather than order by mistake.
