# Audit This Buggy AI Architecture PR #2 — Buffered & Timed-Out LLM SSE Streaming Proxy

## Scenario
PulsePay added an AI Fraud Analyst assistant that streams real-time explanations token-by-token over Server-Sent Events (SSE). On `localhost:8000` tokens appear immediately. After deploying behind Nginx, users stare at a blank screen for 35 seconds, then get either one giant text dump or `HTTP 504 Gateway Timeout`.

```nginx
location /api/ai/explain {
    proxy_pass http://pulsepay_ai;
    # AI agent left Nginx defaults intact!
}
```

```python
@app.get("/api/ai/explain")
async def explain_payment(payment_id: str):
    async def token_gen():
        async for token in llm_stream(payment_id):
            yield f"data: {token}\n\n"
    return StreamingResponse(token_gen(), media_type="text/event-stream")
```

## Your Audit Questions
1. Why do tokens stall for 35 seconds behind Nginx even though FastAPI yields them immediately?
2. Why does a slow reasoning model (which thinks for 65 seconds before its first token) trigger `HTTP 504 Gateway Timeout`?
3. What three things must you change across Nginx and FastAPI to make SSE streaming rock-solid in production?

---

<details>
<summary>Reveal Answer & Fix</summary>

1. **Proxy buffering:** Nginx enables `proxy_buffering on` by default and buffers 4 KB–8 KB of upstream bytes before flushing to the browser — completely defeating low-latency token streaming!
2. **Idle read timeout + HTTP/1.0 default:** Nginx defaults to `proxy_http_version 1.0` (breaking clean upstream Keep-Alive) and `proxy_read_timeout 60s`. If a reasoning model spends 65 seconds thinking before emitting token 1, Nginx closes the stream with `504`.
3. **Fix:**
   - In Nginx: set `proxy_http_version 1.1;`, `proxy_set_header Connection "";`, `proxy_buffering off;`, `proxy_cache off;`, and an explicit streaming `proxy_read_timeout 180s;`.
   - In FastAPI: add headers `{"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}` AND emit an SSE comment heartbeat (`": keep-alive\n\n"`) every 15 seconds while the model is thinking so proxies/load balancers know the stream is alive.
</details>
