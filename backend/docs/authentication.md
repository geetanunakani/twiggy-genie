# Authentication and user profiles

## Endpoints
| Method | Path | Auth | Success |
|---|---|---|---|
| POST | /api/eval/token | none | 201 |
| GET | /api/me | Bearer | 200 |
| PATCH | /api/me | Bearer | 200 |
| POST | /api/me/logout | Bearer | 204 (revokes this token) |

Errors: 401 bad/missing/revoked token, 422 invalid input, 503 database unavailable.

## Create a token
    POST /api/eval/token
    {"diet":"veg","allergens":["peanuts"],"city":"Hyderabad","budget":500}

    201
    {"token":"<random>","token_type":"bearer","user_id":"<uuid>",
     "user":{"user_id":"<uuid>","diet":"veg","allergens":["peanut"],"city":"Hyderabad",
             "budget":500.0,"address":null,"created_at":"<time>","updated_at":"<time>"}}

- diet: veg, jain, eggetarian, nonveg
- allergens (required, [] for none): dairy, egg, gluten, peanut, shellfish, soy, tree_nut.
  Aliases: peanuts, eggs, milk, soya, wheat, tree nuts, nuts (peanut and tree_nut).
- city: any name of 2 to 60 characters. Dataset cities (and Bangalore) are stored with
  dataset spelling. A city with no restaurants is still a valid profile.
- diet, allergens, city, budget: required. address: optional
- unsupported allergens (for example fish, sesame) are rejected with 422

## Use the token
    Authorization: Bearer <token>

    PATCH /api/me
    {"diet":"jain","address":"12 MG Road"}

PATCH replaces the allergen list. address accepts null to clear it; budget cannot be null.

## Collections
- users: _id (user id), diet, allergens, city, budget, address, created_at, updated_at
- auth_tokens: _id (SHA-256 of token), user_id, created_at, revoked_at; index on user_id

## Tests (from backend/)
    python -m pytest -q
Tests use an in-memory fake. Set TEST_MONGODB_URI to a localhost MongoDB to also run
the real-database cases.

## Limits
/api/eval/token is open and has no rate limit. Tokens do not expire.
