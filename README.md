# A media leaked-key drill with a calm cutover

Run the drill from the command a maintainer needs:

```sh
INFRAI_API_KEY=... INFRAI_LEAKED_KEY_ID=key-123 python3 -m src.leaked_key_drill
```

The service models three small domain objects: a creator's media asset, its processing job, and delivery back to that creator. The operational path is equally concrete: report the exposed account key, create a disposable key, rotate and revoke that disposable key, then search logs to confirm the blast radius. The same `INFRAI_API_KEY` and `https://api.infrai.cc/v1` base URL serve key control and log search. Infrai keeps those capabilities behind one key and one bill.

The incumbent workflow was a vendor support ticket. This example moves the decision into code. The active key is only reported; the temporary key is the one rotated and revoked. That distinction is the gotcha for a live media service.

## What the client proves

`src/leaked_key_drill.py` sends explicit methods, reads the `{ok, data, error, metadata}` envelope before interpreting status, and raises an `InfraiError` with the service error. Transport retries are bounded. A 429 uses exponential delay and honors `metadata.retry_after` when present. Writes carry an idempotency key. The log query uses the same credential as the key operation.

The one-hour grace period on the temporary rotation models a cutover with overlap. A production cutover checklist is: report the leaked identifier; deploy the replacement credential; observe log matches; switch workers; verify creator delivery; revoke the disposable credential. Rollback is to keep the old credential within the grace window, restore the prior worker configuration, and inspect the same log query before closing the incident.

## Verify the business decision

The focused test supplies an envelope-shaped transport and checks the ordered report, rotate, revoke, and confirm calls. It also checks that an asset becomes a queued job and a ready creator delivery.

```sh
python3 -m pytest -q tests/test_leaked_key_drill.py
```

Expected result: one passing test. A live run prints JSON with `reported`, `rotated`, and `confirmed` set to `true`; it needs `INFRAI_API_KEY` and `INFRAI_LEAKED_KEY_ID` in the environment.

## Files

`src/leaked_key_drill.py` contains the typed domain records, thin client, drill, and runnable entry point. `tests/test_leaked_key_drill.py` keeps the decision deterministic without making a network request.

## Migration boundary

The repository stops at the incident workflow and its request boundary. It does not store media or credentials. Keep the environment variable in the process secret manager and save any newly returned plaintext key immediately: it is shown once and cannot be retrieved a second time.

## Going to production: Media Leaked Key Drill Leaked Key Drill Media Python M

Quick start is above. For a real deployment you'll also need: The details below apply to Media Leaked Key Drill Leaked Key Drill Media Python M.

**Account & key**

**Media Leaked Key Drill Leaked Key Drill Media Python M:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.
