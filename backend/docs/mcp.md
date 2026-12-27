# MCP server

Endpoint `POST /mcp`, stateless Streamable HTTP, header `Authorization: Bearer <token>`
(token from `POST /api/eval/token`).

Layers: mcp_server/server.py (auth, input schemas, errors) ->
app/services/commerce/ (rules) -> the single MongoDB client.

## Tools
| Tool | Arguments (optional in brackets) |
|---|---|
| search_restaurants | [city, cuisine, diet, exclude_allergens, dish_name, max_price, include_closed, limit] |
| get_menu | restaurant_id, [diet, exclude_allergens, dish_name, max_price, min_spice, limit] |
| add_to_cart | dish_id, [quantity 1-20, replace_cart] |
| view_cart | none |
| preview_order | [delivery_address] |
| place_order | confirmation_id, [confirm_high_value] |
| track_order | order_id |
| cancel_order | order_id |

Success: `{"ok": true, "data": {...}}`. Failure: `{"ok": false, "error": {"code", "message"}}`.
Bad argument types are rejected by the MCP schema (`isError: true`).
HTTP 401 bad token, 421 hostname not allowed, 503 database down.

## Collections
| Collection | Key fields | Indexes |
|---|---|---|
| carts | _id = user id, restaurant_id, items, revision | _id |
| order_previews | _id = confirmation id, user_id, cart_revision, items, total, expires_at | _id; TTL on expires_at (+1 day) |
| orders | _id, user_id, confirmation_id, cart_revision, items, total, placed_at, cancelled_at | unique cart_revision; unique confirmation_id; user_id + placed_at |

## Why these decisions
- Auth on every request: stateless, so no session can be borrowed. User id comes only from the token.
- Safety in code: profile diet and allergens are applied to search, menu, add, preview and place.
  Call arguments can only tighten them. Dishes with no allergen list are hidden.
- Descriptions are never returned, so injected text never reaches the model.
- Confirmation: preview stores a snapshot (10 minutes); place re-checks cart, prices, diet, open state.
- No duplicates: unique index on cart_revision, so retries and double previews give one order.
  No transaction needed; a retry finishes clearing the cart if a crash interrupted it.
- Cancel is one atomic update filtered by owner, state and time.

## Simulated status (computed from elapsed time)
PLACED 0-2 min, ACCEPTED 2-5, PREPARING 5 to 5+prep, OUT_FOR_DELIVERY next 15, then DELIVERED.
Cancellable in PLACED and ACCEPTED.

## Limits
- The server cannot prove a human said yes; it enforces preview before place.
- ETA with travel time is not computed: there are no coordinates for user addresses.
- Totals are item prices only. open_hours is shown but only is_open blocks orders.
- add_to_cart is not idempotent: a repeated call adds again.
- No rate limiting.

## Deploying
Set MCP_ALLOWED_HOSTS to the public hostname (no https://), for example myapp.onrender.com.

## Testing with MCP Inspector
Start the API, get a token, then run `npx @modelcontextprotocol/inspector`.
Choose Streamable HTTP, URL http://127.0.0.1:8000/mcp, add the Authorization header, Connect,
open Tools. Try search_restaurants, get_menu (R001), add_to_cart (D0001), preview_order,
place_order, track_order, cancel_order. Use a Bengaluru token for R001.
