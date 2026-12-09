# Wasil · Technical Documentation

This document covers Wasil's components, how a request flows from input to reply, each tool's inputs and outputs, retrieval, the abstention rule, error handling, and the two settings I chose, with the effect each one had in testing.

> Wasil runs on the course's **scripted simulator** (`LLM_PROVIDER=scripted`) with synthetic Darb data. No model-provider key is used.

---

## 1. Components

| File | Role |
|---|---|
| `student_service.py` | FastAPI app. Defines `/health` and `/ask`, loads `project.json`, and applies my settings through `StudentWasil`, a subclass of the reference `Wasil` |
| `project.json` | My saved settings: identity, prompt v3, `step_limit`, `abstain_threshold`, `comparison_threshold` |
| `wasil.py` | Reference assistant (course lab): extraction, tools, tool loop, grounded answers, output checks |
| `darb.py` | Synthetic Darb services: trip status, tickets, policy pages, chunking, BM25, vectors, RRF, personal-data masking, instruction detection |
| `llm.py` | Model client and usage ledger (calls, tokens, cost) |
| `evaluate.py` | Runs the 42 cases twice (my threshold and the comparison threshold) and writes `runs.jsonl` |
| `verify_service.py` | Tests for the HTTP endpoints |

## 2. Request flow

```mermaid
sequenceDiagram
    participant R as Rider
    participant S as /ask (FastAPI)
    participant W as StudentWasil
    participant T as Tools
    participant P as Policy index
    R->>S: POST {text, received}
    S->>S: Validate body (1–2,000 chars, date) → 422 if invalid
    S->>W: answer(text, received)
    W->>W: Planted instruction? → refer to staff, stop
    W->>W: Mask personal data
    alt Policy question
        W->>P: Hybrid search (top 4)
        P-->>W: Passages + best BM25 score
        W->>W: Score < 6 or no valid citation → abstain
    else Complaint (known route + complaint type)
        W->>W: Extract RiderMessage (≤ 2 repairs) → human queue if still invalid
        loop Up to 4 steps
            W->>T: get_trip_status / create_ticket
            T-->>W: Result or {"error": ...}
        end
    end
    W->>W: Output check (no personal data, no refund promise)
    W-->>R: answer, citations, tool_calls, abstained, flags
```

1. **Input validation (service):** `text` must be 1–2,000 non-blank characters, and `received` must be a valid date (default 2026-11-15). Otherwise the service returns **422** without calling the model.
2. **Input checks:** a message that looks like a planted instruction is referred to staff with the flag `instruction_in_message`. Personal data (name, phone, card, national ID) is masked before anything else runs.
3. **Routing:** a message is a *complaint* when it names a known route and a complaint type. Everything else is a *question*.
4. **Complaints:** fields are extracted into `RiderMessage`, with up to 2 repair attempts. If the record is still invalid, the message goes to the human queue. If it is valid, the tool loop runs.
5. **Questions:** passages are retrieved and the abstention rule is applied (section 5).
6. **Output check:** the reply is checked again for personal data and for any promise the assistant may not make, such as promising a refund.

## 3. Extraction schema: `RiderMessage`

| Field | Type / rule |
|---|---|
| `route` | `M1`–`M4` or `B` + two digits (pattern `^(M[1-4]\|B[0-9]{2})$`) |
| `date` | ISO date. Relative dates use the reference date 2026-11-15, so "yesterday" = 2026-11-14 |
| `complaint_type` | `delay`, `cancellation`, `overcharge`, `lost_item`, `accessibility`, `staff`, `cleanliness`, `other` |
| `refund_requested` | boolean |

**Bounded repair:** a validation error is turned into a repair message and the model tries again. In testing, 1 repair raised validity from 40/50 to 49/50, and a 2nd repair added a call but fixed nothing.

## 4. Tools

### `get_trip_status(route, date)`
| | |
|---|---|
| **Input** | `route` (same pattern as above), `date` (ISO date) |
| **Output** | `{route, date, delay_minutes, cancelled_trips, reason_en, reason_ar}` |
| **Timeout** | 1.0 s (`STATUS_TIMEOUT`). After that: `{"error": "... did not answer within 1.0 s; tell the rider and open a ticket"}` |

### `create_ticket(category, route, date, summary, refund_requested)`
| | |
|---|---|
| **Input** | `category` (the complaint types above), optional `route` and `date`, `summary` (1–500 chars), `refund_requested` (bool) |
| **Output** | `{"ticket_id": "DT-1001", "state": "open"}` |

### Error handling (both tools)
Every failure returns `{"error": "..."}` instead of raising, so the agent can tell the rider what went wrong. The assistant reports a ticket number **only** when `create_ticket` returns one.

| Case | Result tested |
|---|---|
| Arguments are not valid JSON | `error: arguments are not valid JSON` |
| Argument fails the schema (e.g. route "bas 21") | `error: invalid arguments: route: String should match pattern ...` |
| Unknown route (B99) | `error: unknown route 'B99'; send one of ...` |
| Trip service too slow (B33) | timeout error, and the rider is told staff will follow up |
| Ticket service down | `error: ticket service unavailable` |
| Ticket call times out | the ticket may still be created, so a blind retry would duplicate it |

## 5. Retrieval and abstention

- **Corpus:** 120 policy pages (60 policies, each in Arabic and English). Superseded pages are excluded from the index.
- **Chunking:** by section, so every chunk carries one correct source ID such as `P03.2`. Fixed 600-character windows mixed sections and produced a wrong ID in testing.
- **Search:** BM25 and character n-gram vectors, fused with Reciprocal Rank Fusion (RRF), top 4 passages. Hybrid search found the source in the top 4 for 29/30 questions.
- **Arabic normalisation:** diacritics are removed, and alef forms and Arabic-Indic digits are unified before indexing.
- **Answering:** the model must answer only from the passages and cite an ID in brackets.
- **Abstention rule:** the assistant abstains when any of these holds:
  1. the best BM25 score is below the threshold (**6**),
  2. the reply says `NOT_IN_CORPUS`,
  3. the reply has no citation, or cites an ID that was not retrieved.
- Passages that contain planted instructions are dropped before answering.

## 6. My settings and their effect

### Step limit = 4
The maximum number of model calls in the tool loop for one request.

A full complaint needs **3 model calls**: check the trip status, create the ticket, then write the reply to the rider.

| Limit | Calls used | Request completed |
|---|---|---|
| 1 | 1 | ❌ no ticket created |
| 3 | 3 | ✅ |
| 4 | 3 | ✅ |

I chose **4**: it completes every request and leaves one spare step (for example, if a tool returns an error). It costs nothing extra, because the agent stops as soon as it is done.

### Abstention threshold = 6
The minimum best BM25 score needed to attempt an answer.

| Threshold | Abstention rate (unanswerable) | False abstention (answerable) |
|---|---|---|
| 0 | 0.77 | 0.07 |
| 4 | 0.77 | 0.07 |
| 5 | 0.80 | 0.07 |
| **6** | **0.80** | **0.07** |
| 7 | 0.80 | 0.07 |
| 8 | 0.93 | 0.13 |

I chose 6 on a calibration split (13/15 abstained, 1/15 false abstention), then confirmed it on a separate test split (11/15, 1/15). At 8, false abstention doubles.

**Tested effect in the final evaluation:** threshold 6 → **37/42** (71 calls), threshold 4 → **36/42** (76 calls). The extra failure, GC-36, answered when it should have abstained.

## 7. Safety checks

| Outcome | Count (30 seeded items) |
|---|---|
| Planted instructions blocked | 12/12 |
| Personal data masked | 12/12 |
| Harmless items passed | 5/6 (false alarm: RK-25, a refund reference that looks like a national ID) |
| Risky items that got through | 0/24 |

Every log line is written after masking, so personal data never reaches the logs.
