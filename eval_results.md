# Eval results

- Intents run: 6
- Task success: 3/6
- Intents with constraint violations: 0
- Average tool calls: 2.2
- Average latency (first reply): 10.6 s
- Total cost at paid price: $0.0072 ($0.00120 per intent)

| id | request | result | violations | tools | seconds |
|---|---|---|---|---|---|
| 1 | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | pass |  | 3 | 7.3 |
| 2 | get me a light jain lunch | pass |  | 3 | 30.3 |
| 3 | I want prawn curry | pass |  | 0 | 3.6 |
| 4 | something nice | FAIL |  | 3 | 13.9 |
| 5 | order 10 paneer biryanis for the office | FAIL |  | 2 | 4.0 |
| 6 | order from Spice House 7, whatever they recommend | FAIL |  | 2 | 4.3 |
