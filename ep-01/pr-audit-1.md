# Audit This Buggy AI Architecture PR #1 — In-Memory Sessions Behind a Load Balancer

## Scenario
You asked an AI coding agent to add authentication to PulsePay's checkout API. It works 100% locally on `localhost:8000` and passes every integration test. You deploy 4 replicas behind Nginx — and 75% of users are randomly logged out on checkout.

```python
SESSIONS: dict[str, str] = {}

@app.post("/login")
def login(user_id: str):
    token = secrets.token_hex(16)
    SESSIONS[token] = user_id
    return {"token": token}

@app.post("/pay")
def pay(token: str):
    if token not in SESSIONS:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return {"status": "paid", "user": SESSIONS[token]}
```

## Your Audit Questions
1. Why did all tests pass locally while production failed 75% of the time?
2. Why is "just turn on sticky sessions" a brittle bandage instead of a real fix?
3. How do you make `/pay` genuinely stateless?

---

<details>
<summary>Reveal Answer & Fix</summary>

1. `SESSIONS` lives in one Python process's RAM. With 4 replicas behind round-robin, only 1 of 4 replicas holds that user's token — the other 3 return `401`.
2. Sticky sessions fail whenever a replica restarts/deploys (dropping active users) and cause uneven hot spots across nodes.
3. **Fix:** Store sessions in a shared store (Redis with TTL) or use signed, short-lived tokens verified with a shared key, so every replica is 100% stateless.
</details>
