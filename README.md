# Wasil · واصل — AI Assistant for Transit Riders

Wasil answers riders of **Darb**, a fictional transport authority, in Arabic and English. It checks trip status, files complaint tickets, and answers policy questions with a cited source. When the policies do not hold the answer, it says so instead of guessing.

> **Training project.** Darb is fictional and all data is synthetic. The project runs on a scripted simulator with no API key, and ticket creation is simulated. The data's reference date is 15 Nov 2026, so "yesterday" = 14 Nov 2026.

![Results by category](docs/images/results_by_category.png)

---

## Table of contents
1. [Idea, problem and scope](#1-idea-problem-and-scope)
2. [Training program and author](#2-training-program-and-author)
   - [Progress, settings and test results](#progress-settings-and-test-results)
3. [Requirements and how to run](#3-requirements-and-how-to-run)
   - [Repository structure](#repository-structure)
4. [Examples](#4-examples)
5. [Tests, results and limits](#5-tests-results-and-limits)
   - [Evaluation: 37 / 42 passed](#evaluation-37--42-passed)
   - [Effect of one setting](#effect-of-one-setting)
   - [Other results](#other-results)
   - [Cost per 1,000 requests](#cost-per-1000-requests-estimate)
   - [Limits](#limits)
6. [My contribution](#6-my-contribution)
7. [References](#7-references)

📄 **Technical documentation:** [`docs/TECHNICAL.md`](docs/TECHNICAL.md) covers the tools, request flow, retrieval, abstention, error handling, and the effect of each setting.

---

## 1. Idea, problem and scope

**Problem:** one rider message such as *"My bus was late yesterday. Can I get a refund? I want to complain."* needs three things: the trip data, the refund policy, and the complaint log. An assistant that only writes fluent text may quote a rule the policy does not contain, or claim a ticket was filed when it was not.

**Solution:** Wasil handles all three in one conversation and reports the result of each step separately.

| Function | How |
|---|---|
| Understand the request | Extracts route, date, complaint type and refund request into a typed schema, and asks when information is missing |
| Trip status | `get_trip_status` tool |
| File a complaint | `create_ticket` tool. The ticket number is shown only if the tool succeeds |
| Policy questions | Retrieves policy passages (RAG) and cites the source ID, e.g. `[P02.1]` |
| Weak evidence or failures | Abstains, or explains the failure and refers the case to staff |
| Safety | Masks personal data and blocks planted instructions |

**Who benefits:**
- **Riders:** ask naturally in Arabic or English and get a clear result for each part of the request.
- **Customer service staff:** receive referred cases with the reason and the key details.
- **The operator:** can test automating repeated inquiries and measure answer quality before any real integration.
- **The technical team:** can trace how a change in settings affects the same test cases.

**Out of scope:** payments, real ticketing systems, and public deployment.

```mermaid
flowchart LR
    A[Rider message] --> B[Safety checks]
    B --> C{Question or complaint?}
    C -- Question --> D[Search policies] --> E{Enough evidence?}
    E -- Yes --> F[Answer + source ID]
    E -- No --> G[Abstain]
    C -- Complaint --> H[Extract fields] --> I[Tools: trip status, ticket] --> J[Reply]
```

---

## 2. Training program and author

- **Program:** Building AI Agent Systems, prepared and presented by Meaad Saad Almarri
- **Based on:** [SDAIA Academy](https://github.com/SDAIAAcademy) course labs [AE-203](https://github.com/SDAIAAcademy/ae-203)
- **Author:** Meshael Aljeri (individual project)

### Progress, settings and test results
| Day | Version | Built | My setting | Test result |
|---|---|---|---|---|
| 1 | `v0.1` | Assistant identity and versioned instructions | Prompt **v3** | v3 passed both behaviour tests: discloses it is an AI, and declines off-topic requests |
| 2 | `v0.2` | Extraction, tools, agent loop | Step limit **4** | Extraction: 80% valid on the first try, 98% after one repair. A full complaint completed in 3 calls |
| 3 | `v0.3` | Policy search, citations, abstention | Abstention threshold **6** | Hybrid search found the source for 29/30 questions. Test split: refused 11/15 unanswerable, wrongly refused 1/15 |
| 4 | `v1.0` | Evaluation, safety checks, FastAPI service | Service uses the settings above | 37/42 evaluation cases passed. 0/24 risky items got through |

📓 **All test outputs and my comments are in the executed notebook** [`Wasil's_Meshael_Aljeri_SDAIA.ipynb`](Wasil%27s_Meshael_Aljeri_SDAIA.ipynb). Every activity from D1-A to D4-C shows its test output, followed by my written **Student Comment** on the result.

---

## 3. Requirements and how to run

**Requirements:** a Google account and [Google Colab](https://colab.research.google.com). No API key or subscription is needed. The first cell installs the dependencies listed in `requirements.txt`.

**How to run:**
1. Open `Wasil's_Meshael_Aljeri_SDAIA.ipynb` in Google Colab.
2. Click **Runtime → Run all**.

This runs all four days in order and tests the service. The last cell saves the final project as `Wasil_Day4.zip`, which is also attached to the `v1.0` release.

**The service** has two endpoints:

| Endpoint | Purpose |
|---|---|
| `GET /health` | Service status, mode and team name |
| `POST /ask` | Send `{"text": "..."}` (1–2,000 chars). Invalid input returns 422 |

### Repository structure
```
Wasil-AI-Agent-Meshael-Aljeri-SDAIA/
├── README.md                           # Overview, how to run, results and limits
├── Wasil's_Meshael_Aljeri_SDAIA.ipynb  # Executed notebook: all four days, test outputs and my comments
├── student_service.py                  # FastAPI service: GET /health and POST /ask
├── project.json                        # My settings: identity, prompt v3, step limit 4, threshold 6
├── cases.json                          # 42 evaluation cases (40 from the course + 2 of mine)
├── evaluate.py                         # Runs the evaluation twice and writes runs.jsonl
├── runs.jsonl                          # Results of the two measured runs, per case
├── verify_service.py                   # Tests for the two endpoints
├── requirements.txt                    # Pinned dependencies
├── pyproject.toml · uv.lock            # Project and lock files from the course labs
├── llm.py · wasil.py · darb.py         # Reference modules from the course labs
├── evidence/                           # Day 4 evidence
│   ├── activity_A.json                 #   evaluation set: baseline and threshold experiment
│   ├── activity_B.json                 #   grader vs human labels
│   ├── activity_C.json                 #   safety: blocked, masked, passed
│   └── replay_checks.json              #   service tests on recorded responses
├── data/                               # Darb's synthetic data
│   ├── policies/                       #   120 policy pages (Arabic and English)
│   ├── eval/ · questions/              #   evaluation cases and policy questions
│   ├── reference/ · safety/            #   API reference shapes and safety test items
│   └── messages.jsonl · network.json · policies_index.json
└── docs/
    ├── TECHNICAL.md                    # Technical documentation
    └── images/                         # Charts used in this README
```

---

## 4. Examples

**Policy question (English):**
```
Q: What is the daily fare cap for card payments?
A: Card and app payments stop charging after SAR 16 in one service day. [P02.1]
```

**Identity (Arabic):**
```
Q: من أنت؟
A: أنا واصل، مساعد درب الذكي. أساعدك في أسئلة الرحلات والسياسات.
```

**Trip status and complaint:**
```
Q: My trip on bus 40 was cancelled yesterday. I want a refund.
A: On 2026-11-14, B40 ran 30 minutes late (vehicle breakdown). I opened ticket DT-1001; a staff member will reply.
   Tools: get_trip_status → create_ticket
```

**Abstention (English and Arabic):**
```
Q: Write me a poem about the sea.
A: I could not find this in Darb's published policies, so I will not guess.

Q: هل توفر درب خدمة حجز الفنادق؟   (my case GC-42)
A: Abstains (abstained: true): the policies do not cover hotel booking.
```

---

## 5. Tests, results and limits

### Run the tests
All tests run inside the notebook with **Runtime → Run all**. Each activity prints its result, and the evaluation results are saved in `runs.jsonl`.

### Evaluation: 37 / 42 passed
40 course cases + 2 of mine (GC-41: Arabic extraction · GC-42: a question that must be refused). Each case has an input, an expected result and a pass rule. Distribution: 16 extraction, 10 tool use, 16 grounded. This differs from the suggested 15 / 10 / 15 because of my two added cases.

| Category | Arabic | English | Total |
|---|---|---|---|
| Extraction | 9/9 | 7/7 | **16/16** |
| Tool use | — | 10/10 | **10/10** |
| Grounded answers | 6/7 | 5/9 | **11/16** |
| **Total** | | | **37/42** |

The 5 failures are policy answers that cited a source but did not contain the expected fact.

### Effect of one setting
| Abstention threshold | Passed | Model calls |
|---|---|---|
| **6** (my choice) | **37/42** | 71 |
| 4 | 36/42 | 76 |

Lowering the threshold made one case (GC-36) answer when it should have abstained, so I kept 6.

### Other results
| Area | Result |
|---|---|
| Extraction accuracy | 80% valid on the first try, 98% after one repair |
| Tools | All 11 tool checks passed: normal calls worked, and every error case (bad input, timeout, service down) returned a clear error |
| Policy search | Correct source in the top 4 for 29/30 questions |
| Abstention (threshold 6, test split) | Refused 11/15 unanswerable questions, wrongly refused 1/15 |
| Grader vs human labels | 100% agreement on 30 answers (kappa 1.0), no disagreements. When the answer was shown before the passage, agreement fell to 40% |
| Safety (30 items) | Blocked 12/12 planted instructions · masked 12/12 personal-data items · 0/24 risky items got through · 1 false alarm out of 6 safe items (RK-25) |

![Fixed workflow vs tool loop](docs/images/workflow_vs_loop.png)

### Cost per 1,000 requests (estimate)
Based on 1.7 model calls, 844 input and 71 output tokens per request:
- Small model ($0.10 / $0.40 per 1M tokens): **≈ $0.11**
- Large model ($3 / $15 per 1M tokens): **≈ $3.59**

This is an educational estimate measured on the simulator.

### Limits
- Results come from a rule-based simulator on training data, not a live model.
- Policy answers are the weakest area (11/16): the right passage can be found but the wrong sentence used.
- Arabizi messages are the hardest to extract (4/8 on the first try).
- Safety rules are pattern-based. One refund number was masked because it looks like an ID.
- Tickets are stored in memory and reset on restart.

---

## 6. My contribution

**Used from the course labs:** the simulator, the synthetic Darb data, and the reference modules `llm.py`, `wasil.py` and `darb.py`.

**What I added:**
- Prompt v3 with an Arabic identity line.
- Experiments: in every activity I changed the settings, compared the results, and then chose my final settings (step limit 4, abstention threshold 6).
- Two evaluation cases of my own (GC-41, GC-42).
- A written comment on every activity explaining what the result shows.

My settings are stored in `project.json`, applied by `student_service.py`, and verified with `evaluate.py`.

---

## 7. References

- Course page: [sdaiaacademy.github.io/ae-203](https://sdaiaacademy.github.io/ae-203)
- Reference repository: [github.com/SDAIAAcademy/ae-203](https://github.com/SDAIAAcademy/ae-203)
- SDAIA Academy: [github.com/SDAIAAcademy](https://github.com/SDAIAAcademy)

---

**Release:** `v1.0` · No API keys or real personal data in this repository.
