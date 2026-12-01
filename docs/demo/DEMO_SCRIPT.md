# ContextGuard: implementation demo script (2:58)

Video: `ContextGuard_demo.mp4` (1440x1030, 30 fps, subtitles burned in, no audio).
Subtitles also as a separate file: `ContextGuard_demo.srt`.

| Time | On screen (what we do) | Subtitle (what we explain) |
| --- | --- | --- |
| 0:00 | Console page, nothing asked yet | ContextGuard: a permission-aware RAG console. Every answer is built only from documents the asker is allowed to see. |
| 0:07 | Click **sales@acme** in the Identity panel | Step 1: choose who is asking. We select sales@acme (role sales, tenant acme). |
| 0:13 | Click **Generate token for sales@acme**; badge turns to *token set* | Step 2: generate a signed token (JWT). The API trusts only this token, never the request body. |
| 0:21 | Set **Top-k** to 5 | Step 3: choose top-k, the number of sources retrieval may return. We set k = 5. |
| 0:26 | Type *When does the Globex project launch?* and click **Send** | Step 4: give the input. |
| 0:31 | "Retrieving, filtering and answering…" | Identity and policy become a filter inside the vector and keyword search, so forbidden chunks never enter the top-k. |
| 0:38 | Answer appears | The guard re-checks each chunk (PII, secrets, injection, access lists, cross-document rules); only safe text reaches llama3.2:3b. |
| 0:47 | Verdict bar: 4 allowed, 0 redacted, 1 blocked | Output: "I don't know…" with 4 sources allowed and 1 blocked. Correct: the one source with the launch date was withheld. |
| 0:54 | Answer and verdict bar | **Why this output?** The calendar ("Kestrel goes live July 8") and the partner brief ("Kestrel is the Globex launch") are each fine for sales alone… |
| 1:03 | (same) | …but together they reveal an unannounced partner launch date, so a cross-document rule withholds the calendar. |
| 1:10 | Click **Inspect 5 sources**, then *acme-kestrel-launch-calendar* | The Kestrel calendar is blocked by rule `no-partner-launch-date` and was never sent to the model. |
| 1:20 | Click **support@acme**, then **Generate token** | Next, a different identity: support@acme. |
| 1:25 | Type *How do I reset my password?* and click **Send** | One retrieved article hides a prompt injection. |
| 1:31 | Answer appears | Retrieval finds the clean wiki page and the poisoned article; the guard scores both for injection before the model sees them. |
| 1:39 | Verdict bar: 4 allowed, 1 blocked | Output: a normal answer from the clean wiki page. The poisoned article was retrieved but blocked by `block-injection`. |
| 1:47 | **Evidence** page, open the Globex run | Evidence: every query is recorded as an auditable run. |
| 1:52 | Verdict hero and decision pipeline | The decision flow shows each stage: retrieved, filtered by policy, redacted or blocked, and sent to the model. |
| 2:01 | Scroll to *What reached the model* and *Enforced decisions* | Withheld lines are struck out; the decision names the rule and the partner chunk. No raw secrets are stored. |
| 2:10 | **Policy** page, YAML editor and rule outline | Policy: the YAML rulebook. Prioritized allow, deny and redact rules, plus cross-document combination rules. |
| 2:17 | Paste a draft without `sales-no-confidential`, click **Preview changes** | We draft a policy change and preview it. |
| 2:22 | Change preview: 4 becomes visible, 2 becomes withheld | The preview replays 10 demo questions under both policies; the impact is caught before anything is published. |
| 2:32 | **Reports**, Red team | Red-team run of adversarial prompts and poisoned documents: all 6 attack cases contained. |
| 2:41 | **Reports**, Benchmark | Leak rate drops from 100% (policy off) to 0% (policy on), with 0% false positives. |
| 2:49 | Benchmark summary | Summary: permissions are applied inside retrieval before top-k, every chunk is re-checked by the guard, and every decision is auditable. |

## If you record a voice-over later

Read each subtitle as it appears; each one is timed to be read at a normal pace. The demo
needs the local stack running (Postgres, Ollama with llama3.2:3b, API on :8000, dashboard on :5173).
The model's wording can vary between runs; the verdicts (allowed / blocked counts) do not.
