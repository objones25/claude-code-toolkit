# HTTP API design

Every endpoint, parameter and response field is a promise you have to keep. Design the interface to be hard to misuse, and expose as little as possible. For how an implementation sits behind the interface, see `structural.md` (Ports & Adapters).

- **Names.** Use plural nouns for resources and let HTTP methods supply the verbs.
- **Status codes.** Be precise: 201 with a `Location` header, or 204; 400 for malformed requests and 422 for validation failures; 404; 409; 429 with `Retry-After`.
- **Errors.** Return one consistent machine-readable shape: [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) problem details. Never expose a stack trace.
- **Retries by the client.** Make side-effecting POSTs safe to retry with an `Idempotency-Key` header. It is an [IETF draft](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-idempotency-key-header) (version 09 as of 2026-12-14), not yet an RFC. The server side is in `resilience.md`.
- **Lists.** Paginate every list endpoint with a cursor and a maximum page size.
- **Versioning.** Version from the start (`/v1`). Evolve by adding; don't remove or rename fields.
- **Outbound calls.** Give every one a timeout and a bounded retry with backoff and jitter (`resilience.md`).
