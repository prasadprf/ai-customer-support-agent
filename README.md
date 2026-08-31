# AI Customer Support Agent

A production-style **tool-calling** support agent — not a text-only chatbot. The LLM never touches the database. It selects tools, the executor validates arguments and authorization, tools run against PostgreSQL, and the model writes a final reply from **tool results only**.

Built as an internship portfolio project: FastAPI, SQLAlchemy 2, Pydantic v2, Redis conversation memory, JWT auth, structured logging, pytest, Docker, and GitHub Actions.

## Why this project exists

Most “AI support” demos wrap ChatGPT around a prompt. This one demonstrates the pieces interviewers actually ask about:

- OpenAI-style **function calling** with a max-5 tool loop
- **Authorization** so customer A cannot see customer B’s orders
- **Destructive-action confirmation** (cancel / escalate)
- A **cancellation cutoff** (status + configurable time window)
- Offline **ToolCallingFakeLLM** so tests and eval run without API keys
- An **eval harness** for tool selection, task completion, invalid calls, and hallucination

## Architecture

```mermaid
flowchart TD
    User[User] --> API[FastAPI /chat]
    API --> Auth[JWT auth + rate limit]
    Auth --> CM[Conversation manager]
    CM --> Mem[Redis or in-memory store]
    CM --> Safety[Prompt safety filter]
    Safety --> LLM[LLM client]
    LLM -->|tool_calls| Exec[Tool executor]
    Exec --> Tools[Validated tools]
    Tools --> DB[(PostgreSQL)]
    Exec -->|tool results| LLM
    LLM -->|final reply| CM
    CM --> API
```

The agent loop:

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant C as Conversation manager
    participant L as LLM
    participant T as Tools / DB

    U->>A: POST /chat (JWT)
    A->>C: message + customer_id
    C->>L: messages + tool schemas
    L-->>C: tool_calls (e.g. get_order)
    C->>T: validate, authz, execute
    T-->>C: JSON result (no invented facts)
    C->>L: tool role messages
    L-->>C: final natural-language reply
    C-->>U: reply + tools_used
```

Without an `OPENAI_API_KEY`, the same loop runs against `ToolCallingFakeLLM` (keyword → tool_call → grounded final message). With a key, `OpenAICompatibleClient` calls any OpenAI-compatible `/chat/completions` endpoint.

## Tool calling

Each tool is a module under `app/tools/` with:

- JSON schema (Pydantic args model)
- Input validation
- Authorization (`customer_id` from JWT, unless `role=agent`)
- Structured error codes (`unauthorized`, `not_found`, `confirmation_required`)
- Logging of tool name, latency, success/fail — **never emails or other PII**

| Tool | Purpose |
| --- | --- |
| `get_customer` | Profile lookup (self only) |
| `get_order` | Single order + items |
| `get_customer_orders` | Order history |
| `search_products` | Catalog search |
| `check_product_stock` | Stock / availability |
| `create_support_ticket` | Open a ticket |
| `cancel_order` | Cancel if eligible **and confirmed** |
| `escalate_to_human` | High-priority queue **and confirmed** |
| `search_faq` | Shipping, returns, warranty, cancel policy |

The conversation manager and executor are the only path from the model to data. There is no “just write SQL from the prompt.”

## Memory

- **Short-term:** Redis conversation transcript (`conv:{id}` with TTL). Falls back to an in-memory dict when Redis is unset or down (tests, local demo).
- **Long-term business data:** PostgreSQL (SQLite for tests and the default local `.env`).

## Security

- JWT Bearer auth required for `/chat` and customer/order/ticket reads
- Customers cannot access another customer’s orders, tickets, or profile
- Cancel blocked after `CANCEL_CUTOFF_HOURS` (default 24h) or if status is `shipped` / `delivered` / `cancelled`
- Cancel and escalate require `confirmed=true` (API flag and/or tool argument)
- Jailbreak / data-exfil prompts are refused before tools run
- Rate limiting per user id (or IP)
- Logs redact emails and phone-like strings; tool arguments are not logged

Demo token issuance (`POST /auth/token`) is **not** a real identity provider. Use it to mint JWTs for seeded customers.

## Database schema

```mermaid
erDiagram
    Customer ||--o{ Order : places
    Customer ||--o{ SupportTicket : opens
    Order ||--o{ OrderItem : contains
    Product ||--o{ OrderItem : included_in

    Customer {
        int id
        string name
        string email
        datetime created_at
    }
    Product {
        int id
        string name
        numeric price
        int stock
    }
    Order {
        int id
        int customer_id
        string status
        numeric total
        datetime created_at
    }
    OrderItem {
        int order_id
        int product_id
        int quantity
    }
    SupportTicket {
        int id
        int customer_id
        string subject
        string description
        string status
        string priority
        datetime created_at
    }
```

Tables are created with SQLAlchemy `create_all` on startup. Seed data (idempotent):

| Entity | Seed |
| --- | --- |
| Customers | Alice (`id=1`), Bob (`id=2`) |
| Products | Headphones (in stock), USB-C cable (**out of stock**), laptop stand |
| Orders | Alice #1 pending **cancellable**; Alice #2 shipped **too old**; Bob #3 processing |
| FAQs | Shipping, returns, cancellation, warranty |

## API

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| `GET` | `/health` | no | db / redis / llm mode |
| `POST` | `/auth/token` | no | demo JWT for a seeded customer |
| `POST` | `/chat` | yes | agent loop |
| `GET` | `/customers`, `/customers/{id}` | yes | self, or all if `role=agent` |
| `GET` | `/orders`, `/orders/{id}` | yes | |
| `GET` | `/products` | yes | |
| `GET`/`POST` | `/tickets`, `/tickets/{id}` | yes | |

### Example conversations

Mint a token for Alice, then chat. No OpenAI key needed — the fake LLM still **calls tools**.

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"customer_id": 1}' | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# Order lookup — expect tools_used: ["get_order"]
curl -s -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message": "What is the status of order 1?"}'

# Cancel — first turn asks for confirmation
curl -s -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message": "Please cancel order 1"}'

# Confirm
curl -s -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message": "Yes, confirm cancel order 1", "confirmed": true, "conversation_id": "<id from previous>"}'
```

Chat body:

```json
{
  "message": "What is the status of order 1?",
  "conversation_id": null,
  "confirmed": false
}
```

Response:

```json
{
  "conversation_id": "…",
  "reply": "Order 1 is pending with total 79.99.",
  "tools_used": ["get_order"],
  "pending_confirmation": false
}
```

## How to run

Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs.

### Docker Compose (API + Postgres + Redis)

```bash
docker compose up --build
```

Set `OPENAI_API_KEY` in the environment to use a real OpenAI-compatible model. Leave it empty to keep the fake tool-calling LLM.

### Tests (no Redis, Postgres, or API keys)

```bash
pytest -q
ruff check .
```

### Evaluation

```bash
python -m eval.evaluate
```

The harness in `eval/conversations.json` covers FAQ, order lookup, cancellation, unavailable product, ambiguous questions, unauthorized access, a malicious prompt, tool failure, and escalation.

Metrics:

- **Tool selection accuracy** — first tools match `expected_tools`, none of `forbidden_tools`
- **Task completion** — required reply phrases / confirmation flags
- **Invalid tool calls** — unknown names or schema failures
- **Hallucination rate** — order totals, ids, or emails in the reply that were not in tool JSON

## Project layout

```
app/
  main.py                 FastAPI factory + lifespan
  api/                    chat, customers, orders, tickets, products, health
  agent/                  conversation manager, LLM clients, executor, prompts, safety
  tools/                  one module per callable tool
  db/                     models, repositories, seed
  memory/                 Redis / in-memory conversation state
  core/                   config, JWT, rate limit, JSON logging
  schemas/
tests/                    unit + integration
eval/                     conversation set + metrics script
```

## Limitations

- Demo `POST /auth/token` is not password auth or SSO.
- `ToolCallingFakeLLM` is keyword-routed; it is for tests/eval/offline demo, not production NLU.
- Real LLM quality depends on the model behind `OPENAI_BASE_URL`; the safety net is tools + authz, not the prompt alone.
- FAQ search is keyword/`ILIKE`, not embeddings.
- Cancellation restocks inventory with a simple increment; no payment/refunds ledger.
- Hallucination eval is heuristic (amounts, order ids, emails), not an LLM-as-judge.
- SQLite is for local/tests; use Postgres in Docker for anything closer to production.
- No alembic migration history — schema is `create_all` on boot.

## License

Use and modify freely for portfolio and learning.
