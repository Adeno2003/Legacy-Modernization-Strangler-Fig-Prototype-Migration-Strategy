# Week 10 · Legacy Modernization with the Strangler Fig Pattern

A retail monolith owns users, orders, and stock in a shared on-premises database. Even a small stock change puts checkout at risk when all three domains deploy together. This prototype extracts **read-only inventory** first. Users and orders remain on the monolith. Inventory keeps the same public URL and JSON contract throughout the switch.

```mermaid
flowchart LR
    C["Browser or API client"] --> G["Gateway :8080"]
    G -->|"Users and orders"| L["Legacy monolith"]
    G -->|"Inventory before cutover or after rollback"| L
    G -->|"Inventory after cutover"| I["Inventory microservice"]
    L --> LS["Legacy fixtures"]
    I --> IS["Independent inventory snapshot"]
```

The dashboard, health check, and APIs share a single gateway origin. Compose publishes only the gateway port. The gateway reads the inventory routing file for each request and passes through the backend identity and inventory version headers. Legacy and modern inventory return the same item fields. The modern backend builds responses from its own data and adds `X-Inventory-Version: 2`. The browser reports end-to-end request time in milliseconds, including gateway and browser overhead.

## Production migration strategy

| Phase | Work | Exit criteria |
| --- | --- | --- |
| 1. Assess | Inventory API consumers, shared schema, stock write paths, cron jobs, session dependencies, and checkout transactions. Capture baseline status rates and p95 latency. Choose inventory reads first and keep stock reservations with checkout until their write contract is ready. | Documented owners, dependencies, API contracts, and baseline. |
| 2. Add the proxy | Put the gateway at the existing hostname and send all traffic to legacy. Preserve request paths, cookies, and session behavior. Compare metrics and contract tests with baseline. | No client URL changes or session regressions. |
| 3. Extract inventory | Create a service-owned database. Take a consistent snapshot and capture changes from its corresponding log position. Apply changes by SKU with version checks and idempotent upserts, including deletes. Keep the monolith as the sole stock writer. Run read-only shadow comparisons. | Reconcile counts and per-SKU quantities, verify deletes and replay, and keep replication lag within the agreed freshness budget. |
| 4. Cut over reads | Route a small cohort to the new service, then expand after checking parity, 5xx rates, p95 latency, and data freshness. Roll routing back to legacy if these checks breach agreed thresholds while legacy remains authoritative. | All inventory reads served by the new service within the agreed error, latency, and freshness budgets. |
| 5. Move writes and retire legacy | Move checkout's reservation integration to an idempotent inventory API. Fence legacy writes during the ownership switch, drain writes and replication, then promote the new store. Preserve an outbox and a tested reconciliation or reverse-sync plan if post-cutover writes must be rolled back. Retire legacy inventory code after the observation window. Remove the monolith only after users, orders, jobs, and consumers are migrated. | Exactly one writer, audited data parity, verified recovery, and zero remaining legacy dependencies. |

Production users and orders can keep existing sessions behind the gateway while inventory authorization is extracted. Validate the same identity and permissions at both backends during rollout. For user-scoped inventory, pass signed identity context through the gateway and validate it in the new service. This local prototype uses public demo data. Its fixtures stand in for separate stores, and its routing switch models an already-reconciled read cutover.

The gateway returns a clean JSON 502 if the selected backend is unavailable. An operator can intentionally switch inventory reads back to a verified legacy copy. Automatic fallback can mask an outage and expose stale data. Once the modern service owns writes, reverse synchronization or reconciliation must precede any rollback that uses the legacy database.

### Tool evaluation

| Tool | Use in this plan | Tradeoff |
| --- | --- | --- |
| AWS DMS | Full load plus change data capture for a supported relational source and target. Use migration validation and independent stock invariants to compare results. | Replication is asynchronous. Confirm log configuration, source/target support, and lag before routing reads. A separately transformed inventory schema can require a replication staging layer. |
| Debezium | Alternative log-based CDC pipeline when inventory changes need custom transformation or replay. A PostgreSQL connector can snapshot then stream changes from the WAL. | Operate the connector and an event consumer or sink. Handle duplicates, tombstones, replay, and schema evolution. |
| Docker Compose | Reproduce the three services on a single local machine with one published port. | Service packaging gives repeatable runtimes. Business logic extraction and database ownership still require application changes. |

References for the tool comparison are [AWS DMS ongoing replication](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Task.CDC.html), [AWS DMS validation](https://docs.aws.amazon.com/dms/latest/userguide/CHAP_Validating.html), and the [Debezium PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html).

## Run the demo

Install Docker with Compose, then run from the repository root.

```bash
docker compose up --build
```

Open [the local dashboard](http://127.0.0.1:8080/) and select **Run all requests**. In another terminal:

```bash
curl -i http://127.0.0.1:8080/api/users
curl -i http://127.0.0.1:8080/api/orders
curl -i http://127.0.0.1:8080/api/inventory
```

Users and orders should show `X-Served-By: Legacy Monolith`. Inventory starts on the modern service and shows `X-Served-By: Modernized Microservice` and `X-Inventory-Version: 2`.

### Cut over inventory at the same URL

Use an atomic rename in the mounted routing directory so concurrent requests read a complete old or new value.

```bash
printf 'legacy\n' > routing/inventory.next && mv routing/inventory.next routing/inventory
curl -i http://127.0.0.1:8080/api/inventory
printf 'modern\n' > routing/inventory.next && mv routing/inventory.next routing/inventory
curl -i http://127.0.0.1:8080/api/inventory
```

Both calls return HTTP 200 and the same items. The serving header changes with no gateway restart. Repeat the first switch for a read rollback. The commands assume a Bash-compatible shell such as Git Bash on Windows.

### Stop and restore legacy

Leave inventory set to `modern`.

```bash
docker compose stop legacy
curl -i --max-time 4 http://127.0.0.1:8080/api/users
curl -i --max-time 4 http://127.0.0.1:8080/api/inventory
docker compose start legacy
```

Users return HTTP 502 with a JSON error. Inventory returns HTTP 200 from the modern backend. Select **Run all requests** during the outage to see both legacy routes fail while inventory stays green. The browser may log the expected failed HTTP resources during this test.

### Run automated QA

```bash
python3 qa/check.py
docker compose down
```

The QA runner builds and starts Compose, checks routing and rollback, stops the legacy container, then restores the routing setting and starts legacy again. Use `python3 qa/check.py --local` to test the same handlers as independent Python processes. GitHub Actions runs the Compose suite and a Chromium browser check.

## QA results

| Check | Result |
| --- | --- |
| Transparent routing | Local process test passed. Users and orders returned 200 with the legacy header. Inventory returned 200 and version 2 from the modern backend. |
| Cutover and rollback | Local process test passed. All 24 inventory requests issued across the toggle returned 200 and the same data. The rollback restored the legacy header. This is a prototype smoke test. |
| Fault isolation | Local process test passed. Stopping the legacy process yielded a bounded JSON 502 while inventory returned 10 of 10 successful modern responses with identical data. |
| Desktop 1920×1080 and mobile 390×844 | Chromium CI check passed at both sizes, with correct service labels and no horizontal overflow. Run these sizes again in DevTools for the recording. |
| Gateway origin and Console | Chromium CI check passed. All requests used the same gateway origin, and no unhandled JavaScript exceptions occurred during normal operation or the simulated outage. |
| Docker Compose | Configuration parsed locally. Runtime verification is part of CI because Docker is unavailable in the local development environment. |

## AI disclosure and audit

**AI tool used:** ChatGPT / Codex. It drafted the architecture, migration plan, gateway, dashboard, and QA suite. The implementation was exercised with the checks above. The student-facing video should describe the audit and observed behavior without claiming unaided authorship.

| Draft decision reviewed | Correction in the implementation or plan |
| --- | --- |
| Legacy and modern services coexist behind one gateway. | Retained. Users and orders stay on the monolith through the inventory extraction. |
| A first-pass path split can prove coexistence by adding a modern-only inventory URL. That leaves client migration and rollback untested. | Keep inventory on `/api/inventory` before and after cutover. Use a live routing toggle and compare the complete response body across both backends. |
| A copied stock snapshot proves runtime isolation but can become stale after legacy writes. | Explicitly bound the prototype to read-only fixtures. Add snapshot-plus-CDC, single writer ownership, replay, reconciliation, and rollback gates to the production plan. |
| The initial gateway can forward to a selected upstream without defining outage behavior. | Set an upstream timeout, return JSON 502 on upstream failure, and prove modern requests still work when legacy is stopped. |

See the [AI prompt record](AI-PROMPTS.md) and [recording guide with the LMS submission template](VIDEO-GUIDE.md).
