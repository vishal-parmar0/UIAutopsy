# Diagram 07 — Authentication and Authorization Flow

Reflects `_resolve_auth()`, `require_auth_and_rate_limit()`, `require_read_auth_and_rate_limit()`, and `check_owner_hash()` in `backend/app/main.py` and `backend/app/security.py`.

```mermaid
flowchart TD
    A["Incoming API Request"] --> B{"Is endpoint GET /health?"}
    B -->|Yes| C["Public (no auth, no rate limit)"]
    B -->|No| D{"Write endpoint or Read endpoint?"}
    D -->|Write| WL["write_limiter (30 req / 60s per client.host)"]
    D -->|Read| RL["read_limiter (max(rate*8, 240) req / 60s per client.host)"]
    WL -->|Exceeded| E429["429 rate_limited"]
    RL -->|Exceeded| E429
    WL -->|Allowed| H["Extract headers: X-User-Gemma-Key, X-Access-Code, X-Access-Password"]
    RL -->|Allowed| H

    H --> K{"X-User-Gemma-Key present?"}
    K -->|Yes| KV{"len >= 10 and no whitespace?"}
    KV -->|No| E401K["401 invalid_key"]
    KV -->|Yes| UK["mode=user_key, owner_hash=HMAC-SHA256(owner_secret, user_key:key)"]

    K -->|No| P{"X-Access-Code or X-Access-Password present?"}
    P -->|No| E401M["401 wrong_code"]
    P -->|Yes| SC{"Server ACCESS_CODE/PASSWORD configured?"}
    SC -->|No| E503["503 server_misconfigured"]
    SC -->|Yes| CMP{"hmac.compare_digest() matches?"}
    CMP -->|No| E401W["401 wrong_code"]
    CMP -->|Yes| OC["mode=code, owner_hash=HMAC-SHA256(owner_secret, code:val)"]

    UK --> OWN{"Accesses existing scan/audit/image?"}
    OC --> OWN
    OWN -->|No| RUN["Execute endpoint handler"]
    OWN -->|Yes| CHK{"check_owner_hash(auth.owner_hash, resource.owner_hash)"}
    CHK -->|Mismatch| E403["403 owner_mismatch"]
    CHK -->|Match or empty hash| RUN
```
