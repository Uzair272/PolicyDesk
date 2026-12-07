# PolicyDesk Support Chat

An actual LLM application, not a scripted demo. A Python server retrieves relevant policy passages, sends them and the conversation to a configured model, and streams its generated answer into a responsive chat interface. Replies can include clickable model citations with exact source excerpts. Any passages supplied to the model but not cited remain visible in a separate Retrieved Sources list. The included Northline Supply shop and policies are fictional.

## Run locally with Ollama

Requirements: Python 3.10+ and [Ollama](https://ollama.com/). Start Ollama and install the default model:

```sh
ollama pull qwen2.5:3b
python3 server.py
```

Open **http://127.0.0.1:8000**. On Windows, use `py -3 server.py` if `python3` is unavailable. Model performance depends on your hardware. Without a reachable model, the app reports an error instead of showing a canned reply.

## Connect a different model

Use an OpenAI-compatible endpoint that supports `POST /chat/completions` with `stream: true`, such as llama.cpp or a cloud provider. Set these server-side environment variables (never include the API key in the browser or commit it):

| Variable | Default |
| --- | --- |
| `POLICYDESK_LLM_BASE_URL` | `http://127.0.0.1:11434/v1` |
| `POLICYDESK_LLM_MODEL` | `qwen2.5:3b` |
| `POLICYDESK_LLM_API_KEY` | Required by some cloud providers; empty for local Ollama |
| `POLICYDESK_HOST` / `POLICYDESK_PORT` | `127.0.0.1` / `8000` |
| `POLICYDESK_DB` | `data/chat.sqlite3` |
| `POLICYDESK_PUBLIC_HOST` | Optional host allowlist for a reviewed reverse proxy, comma-separated |
| `POLICYDESK_COOKIE_SECURE` | Set to `1` behind HTTPS |

Windows PowerShell example: `$env:POLICYDESK_LLM_MODEL = "qwen2.5:1.5b"`. In bash or WSL use `export POLICYDESK_LLM_MODEL=qwen2.5:1.5b`. Install that model in Ollama before changing the setting. The app probes `GET /models` for its readiness badge; some compatible providers omit that endpoint or model metadata, so “unverified” is not a definitive diagnosis.

### Docker (Ollama on the host)

```sh
docker build -t policydesk-chat .
docker run --rm -p 127.0.0.1:8000:8000 --add-host=host.docker.internal:host-gateway \
  -e POLICYDESK_LLM_BASE_URL=http://host.docker.internal:11434/v1 \
  -v policydesk-data:/app/data policydesk-chat
```

Ollama must be listening on an interface the container can reach. If it is loopback-only, use the direct Python launch above, or configure a local provider network. Do not expose an unauthenticated Ollama server to the Internet.

## What to try

1. Ask “Can I return an unopened item?” and open its citation.
2. Follow with “And what if it arrived broken?” without restating the shop or item.
3. Ask the assistant to access a specific order. It has no access to actual orders.
4. Import a small fictional `.txt` or `.md` file from the sidebar, ask a question it answers, and open the imported excerpt. Uploads are stored per browser session on this server. If using a cloud model, only use content you are authorized to send there.

## Implementation and limits

- Standard-library Python HTTP server, browser-native JavaScript, normalized term-based retrieval with BM25-style ranking, and SQLite. A short preceding question context can rerank retrieved passages for follow-ups. Only a selected subset of passages is sent per request.
- NDJSON events `delta`, `done`, and `error` bridge OpenAI-compatible provider output to the browser. Draft tokens are visible until the response is finalized. Final citation IDs are checked against the actual retrieved passages. The UI distinguishes passages explicitly cited by the model from additional retrieved context, and saves both with the turn. This is citation-identity checking, not semantic proof every model claim is correct. The app can show a response without citations for greetings or refusals and cannot guarantee absence of hallucinations. Imported source text is treated as data in the prompt, not perfectly isolated from prompt injection.
- Browser session IDs are random HttpOnly cookies. History, imports and excerpts live in your local database, not in browser JavaScript storage. Sensitive or customer-identifying data does not belong in this portfolio application. With a remote inference provider, prompts, recent turns and selected excerpts are sent to that provider and its retention terms apply.
- “New conversation” clears this session's messages but intentionally leaves its imported knowledge. Removing a document does not erase historical citation excerpts. Delete the local database/data volume to remove all local state. Browser access by possession of the session is not account authentication.
- This is a local/self-hosted portfolio app; production exposure would require account access controls, shared rate limits, privacy and retention controls, abuse monitoring, dependency and infrastructure review, and a stronger evaluation suite. No live order or refund actions are implemented.

## Tests

`python3 -m unittest discover -s tests -v`

Six automated checks start this server and a deliberately deterministic local fixture provider. They verify HTTP routes, request protocol, streaming, citation handling, conversation persistence, session isolation, document import/removal, and provider error handling. These are integration tests, not an LLM quality benchmark. To verify actual inference, do the browser walkthrough above using a real model.
