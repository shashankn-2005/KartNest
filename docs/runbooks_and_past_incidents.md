# KartNest Runbooks and Past Incidents

**Document ID:** KN-ENG-RB-001 | **Version:** 2.1 | **Effective date:** 1 October 2026
**Owner:** Platform Engineering, KartNest Retail Pvt. Ltd.
*Fictional organisation. All values are synthetic and for demonstration only.*

**Services covered:** `checkout-service`, `payment-gateway`, `order-tracking`
**Default detection thresholds:** error rate above 5% for 3 consecutive 5-minute points, or no heartbeat for more than 5 minutes.
**Rule for all runbooks:** the AI Copilot recommends steps only. Engineers perform restarts, rollbacks and deployments.

**How to use these runbooks:** find the service, match the symptoms in x.1, work through the checks in x.2 in order, then take only the steps in x.3 that the checks support. Every step that changes a system is done by an engineer. The AI Copilot summarises the evidence, cites the matching runbook section and drafts the customer message. It never acts on a system. When the evidence is incomplete, say so and list what is missing. Do not guess a cause.

---

## RB-1. Checkout Service (`checkout-service`)

### 1.1 Symptoms
- Customers cannot place orders, the cart page spins or shows "Something went wrong".
- Error rate for `/cart/confirm` rises above 5%.
- Tickets: "cannot place order", "coupon not applied", "cart emptied".

### 1.2 Checks
1. Open the error-rate chart for `checkout-service` and note when it started.
2. Check recent deployments in the last 60 minutes for `checkout-service`.
3. Check the cache hit ratio. A drop below 60% points to a cache problem.
4. Confirm the coupon and inventory dependencies respond within 800 ms.

### 1.3 Steps
1. If a deployment was made shortly before the spike, ask the release owner to **roll back** to the previous version.
2. If the cache hit ratio is low, **flush and warm** the cart cache.
3. If inventory is slow, enable the "skip live stock check" flag for 30 minutes (manager approval needed).
4. Watch error rate for 15 minutes. Resolve only when below 2%.

### 1.4 Customer message template
> We are aware that some customers are having trouble placing orders. Our team is working on it. Your cart is safe. Please try again in about 30 minutes. We will update you by {next_update_time}.

### 1.5 Past incident: INC-2025-014
- **When:** 14 March 2026, 42 minutes.
- **Cause:** a coupon rule added in release `checkout 3.8.0` returned null for stacked coupons.
- **Fix:** rollback to `3.7.4`, then a patched `3.8.1` the next day.
- **Lesson:** release checks now include stacked-coupon cases.

### 1.6 Diagnosis walkthrough
1. Note the minute the error rate first crossed 5%. This is the start time of the incident.
2. List deployments for `checkout-service` in the 60 minutes before that minute. A deployment inside this window is a **candidate cause**, not a proven one.
3. Look at the error codes. Errors that mention the coupon service or a null value point to a release problem. Errors that mention timeouts to inventory or cache point to a dependency problem.
4. Compare with `payment-gateway`. If both services show errors at the same time, check for a shared dependency before blaming a release.
5. Record the evidence found in the incident summary, with the times and the metric names.

### 1.7 Communication and escalation
- The Support Manager approves the customer message before agents use it.
- Page `oncall-commerce` when the error rate stays above 5% for 10 minutes, or when orders cannot be placed at all.
- Update the customer message every 30 minutes while the incident is open, even if there is no change.

### 1.8 Verification after recovery
- Error rate below 2% for 15 minutes.
- A test order with a stacked coupon completes.
- The cart cache hit ratio is back above 60%.
- Support confirms that new tickets about order placement have stopped arriving.

### 1.9 Common mistakes
- Rolling back before checking whether the deployment is really the cause.
- Flushing the cache during peak traffic without warming it, which can overload inventory.
- Telling customers the cause before engineering has confirmed it.

---

## RB-2. Payment Gateway (`payment-gateway`)

### 2.1 Symptoms
- Payments fail or time out, and orders are created with payment status "failed" or "pending".
- Customers report **money deducted but order failed**.
- Error rate on `/payments/authorize` rises above 5%.
- Tickets: "payment failed", "amount debited, no order", "charged twice".

### 2.2 Checks
1. Compare the start of the error spike with the latest deployment time for `payment-gateway`.
2. Break errors down by code: `ERR_TIMEOUT`, `ERR_SIGNATURE`, `ERR_BANK_DECLINE`. A rise in `ERR_SIGNATURE` or `ERR_TIMEOUT` points to our side, and `ERR_BANK_DECLINE` points to the banks.
3. Check the acquirer status page (synthetic: `status.acquirer.example`).
4. Count orders in "pending" payment status for more than 10 minutes.

### 2.3 Steps
1. If the spike began within 30 minutes after a deployment, ask the release owner to **roll back** `payment-gateway` to the previous version.
2. If errors are `ERR_BANK_DECLINE` for one bank only, route that bank to the backup acquirer.
3. Run the **payment reconciliation job** to find orders with a debit but no completed order, and list them for support.
4. Do not retry captured payments automatically. This risks double charges.
5. Resolve only after error rate stays below 2% for 15 minutes and reconciliation is complete.

### 2.4 Customer message template
> Some customers are seeing failed payments at the moment. If money has been deducted, it will be returned automatically to your account within 5 to 7 business days, and you do not need to pay again. Please avoid retrying the payment for now. We will update you by {next_update_time}.

### 2.5 Past incident: INC-2025-031
- **When:** 2 June 2026, 1 hour 10 minutes.
- **Cause:** release `payment-gateway 5.2.0` changed the request signing library, which caused `ERR_SIGNATURE` on about 20% of authorisations.
- **Fix:** rollback to `5.1.3`, reconciliation of 83 orders, patched release `5.2.1`.
- **Lesson:** signing changes need a canary release at 5% of traffic first.

### 2.6 Diagnosis walkthrough
1. Find the first minute at which `ERR_SIGNATURE` or `ERR_TIMEOUT` rose above its normal level.
2. Compare that minute with the deployment time of `payment-gateway`. If the spike began within 30 minutes after the deployment, treat the release as the leading candidate. State the time gap as evidence.
3. Check whether errors are spread across all banks or concentrated in one. A single-bank pattern suggests a bank problem and not our release.
4. Count the orders in "pending" payment status and the number of tickets that report money deducted. These are the impact figures for the summary.
5. If no deployment is found, write "no deployment linked" and list the next checks. Do not name a deployment as the cause without a time link.

### 2.7 Communication and escalation
- Page `oncall-payments` when the error rate is above 5% for 3 consecutive points.
- Tell the Support Manager the number of affected orders and tickets so a holding message can be approved.
- Customers are told that deducted money returns automatically, and that they should not retry the payment while the incident is open.

### 2.8 Verification after recovery
- Error rate below 2% for 15 minutes.
- Reconciliation has produced the list of orders with a debit and no completed order.
- Support has reviewed each linked ticket (Handbook 9.3) and the customers who are owed a reversal have been told the timeline.

### 2.9 Common mistakes
- Retrying captured payments automatically, which causes double charges.
- Issuing manual refunds for payments that never completed. The bank reverses them.
- Closing the incident before reconciliation is finished.

---

## RB-3. Order Tracking (`order-tracking`)

### 3.1 Symptoms
- The tracking page shows stale status or "unable to fetch".
- **No heartbeat** received from `order-tracking` for more than 5 minutes.
- Tickets: "where is my order", "tracking not updating".

### 3.2 Checks
1. Confirm the last heartbeat time and the last metric point received.
2. **If both have stopped, do not assume a cause.** A missing heartbeat may mean a crash, a network partition or a broken monitoring agent.
3. Check whether the host or container is reachable and the process is running.
4. Check the carrier webhook queue depth. Growth means events are not being consumed.
5. Check the deployment list. A deployment more than 60 minutes before the silence is unlikely to be the trigger.

### 3.3 Steps
1. Ask the on-call engineer to check process and host health.
2. If the process is down, **restart the service** (engineer action).
3. If the process is up but silent, restart the monitoring agent and verify the heartbeat endpoint.
4. After recovery, replay the carrier webhook queue so statuses catch up.
5. Resolve when heartbeats are regular for 15 minutes and the queue is empty.

### 3.4 Customer message template
> Order tracking may be showing older information right now. Your order is not affected, and delivery continues as planned. Tracking will update as soon as the issue is fixed. We will update you by {next_update_time}.

### 3.5 Past incident: INC-2025-022
- **When:** 21 April 2026, 38 minutes.
- **Cause:** the monitoring agent on the tracking host ran out of disk space and stopped sending heartbeats. The service itself kept running.
- **Fix:** cleared log files, restarted the agent, and added a disk alert at 80%.
- **Lesson:** a silent heartbeat does not always mean the service is down.

### 3.6 Diagnosis walkthrough
1. Record the time of the last heartbeat and the last metric point. If both stopped at the same time, the service or its host is the likely source. If only the heartbeat stopped, the monitoring agent is the likely source.
2. State clearly in the summary that the cause is **not determined** until a person has checked the host and the process.
3. Check whether any deployment happened in the 60 minutes before the silence. If none did, say "no deployment linked".
4. Check the carrier webhook queue depth. A growing queue shows that events are not being processed.
5. List the missing data: host health, process status, agent logs and disk space. These are the next checks.

### 3.7 Communication and escalation
- Page `oncall-logistics` as soon as the silence passes 5 minutes.
- The customer message says that tracking may show older information and that orders are not affected. It does not say that the service is down.
- Update the customer message every 30 minutes.

### 3.8 Verification after recovery
- Heartbeats arrive regularly for 15 minutes.
- The webhook queue is empty and statuses have caught up.
- A test order shows a current tracking status.

### 3.9 Common mistakes
- Assuming that a silent heartbeat means the service is down. See INC-2025-022.
- Restarting the service before checking disk space and the process.
- Blaming an old deployment that happened long before the silence.

---

## RB-4. Incident Management Basics

### 4.1 Severity levels
| Severity | Meaning | Example |
|---|---|---|
| Sev 1 | Customers cannot buy or pay | Payment gateway error rate above 20% |
| Sev 2 | A major feature is degraded | Order placement slow or failing for some customers |
| Sev 3 | A minor feature is affected | Tracking page shows older information |
The severity is a recommendation from the evidence and is confirmed by the on-call engineer.

### 4.2 Roles
- **On-call engineer:** investigates and performs restarts, rollbacks and deployments.
- **Support Manager:** approves customer messages and resolves the incident in the support tool with a note.
- **Support Agent:** uses the approved holding message and flags tickets that do not match the incident.
- **AI Copilot:** collects evidence, cites runbook sections, drafts the summary and the customer message. It takes no action on any system.

### 4.3 Update cadence
During a Sev 1 or Sev 2 incident the customer message is reviewed every 30 minutes. For a Sev 3 it is reviewed every 60 minutes. Each update states what is known, what customers should do and when the next update will come.

### 4.4 Duplicate alerts
Several alerts for the same service and the same issue belong to one incident. Alerts are merged and counted, not listed as separate incidents. A new incident is opened only when a different service or a different issue appears.

### 4.5 Closing an incident
An incident is resolved by the Support Manager with a note describing what fixed it. The note is stored with the incident. Linked tickets are reviewed one by one (Handbook 9.3).

### 4.6 Post-incident review
Within 3 working days the owning team writes a short review: timeline, cause, fix, what slowed detection, and one action to stop it happening again. New lessons are added to the past-incident section of the matching runbook.

---

## RB-5. Monitoring Signals

### 5.1 Error rate
The percentage of requests that fail in a 5-minute window. An incident opens when the error rate is above 5% for 3 consecutive 5-minute points. A single high point is recorded but does not open an incident.

### 5.2 Latency
The time taken to answer a request. Latency alone does not open an incident, but a rising latency before an error spike is useful evidence and is quoted in the summary.

### 5.3 Heartbeat
A small signal each service sends regularly to show that it is alive. If no heartbeat arrives for more than 5 minutes, a missing-heartbeat incident opens. A missing heartbeat is a symptom, and the cause must still be found.

### 5.4 Deployment link
A deployment is linked to an incident when it happened in the 60 minutes before the incident began and was for the same service. A link is evidence of timing and is not proof of cause. The summary states the time gap and what remains to be confirmed.

### 5.5 Ticket surge
Five or more tickets with the same intent inside 90 minutes form a surge. When a surge matches an open incident or a recent deployment, the tickets are linked with the evidence recorded. An agent can unlink any ticket that does not belong.

---

## Appendix. Service and Escalation Contacts (synthetic)
| Service | Owner team | On-call alias |
|---|---|---|
| checkout-service | Commerce | `oncall-commerce` |
| payment-gateway | Payments | `oncall-payments` |
| order-tracking | Logistics | `oncall-logistics` |

Escalate to the Platform Engineering duty manager when an incident stays open for more than 60 minutes or when more than one service is affected at the same time.

## Appendix B. Quick Reference
| Item | Default value |
|---|---|
| Error-rate threshold | 5% of requests in a 5-minute window |
| Consecutive points to open an incident | 3 |
| Heartbeat silence that opens an incident | more than 5 minutes |
| Deployment link window | 60 minutes before the incident began |
| Ticket surge | 5 or more tickets, same intent, inside 90 minutes |
| Recovery target | error rate below 2% for 15 minutes |
| Customer message review | every 30 minutes (Sev 1 and Sev 2), every 60 minutes (Sev 3) |
These values are the defaults. A Support Manager can change them in the configuration screen, and each change is recorded in the audit log.

## Appendix C. Glossary
- **Acquirer:** the bank or processor that handles card payments for KartNest.
- **Canary release:** a release sent first to a small share of traffic, to catch problems before everyone is affected.
- **Reconciliation:** comparing payment records with order records to find money taken without a completed order.
- **Rollback:** returning a service to its previous release. Only an engineer performs a rollback.
- **Webhook queue:** the list of carrier events waiting to be processed by order tracking.
- **Holding message:** the approved customer message used while an incident is open.
- **Candidate cause:** a likely explanation supported by timing or evidence but not yet confirmed by engineering.

