# KartNest Support Policy Handbook

**Document ID:** KN-SUP-HB-001 | **Version:** 3.2 | **Effective date:** 1 October 2026
**Owner:** Customer Support Operations, KartNest Retail Pvt. Ltd., Bengaluru
**Audience:** Support Agents and Support Managers
*Fictional organisation. All values are synthetic and for demonstration only.*

---

## 1. Purpose and Scope

### 1.1 Purpose
This handbook defines how KartNest support handles refund, return, delivery, payment and warranty requests, when to escalate, and how to write to customers.

### 1.2 Scope
It applies to every ticket from the web store, the mobile app, email and chat. All amounts are in Indian Rupees (INR, ₹) and include tax.

### 1.3 Roles
- **Support Agent:** investigates tickets, applies this handbook, edits and sends replies, and raises refunds up to the Agent Refund Limit.
- **Support Manager:** approves refunds above the limit, escalations and customer-facing incident messages, and resolves incidents with a note.
- **AI Copilot:** recommends and drafts only. It never sends replies, issues refunds or publishes messages (see Section 10).

### 1.4 Key terms
- **Ticket:** one customer request. A customer can have many tickets, and one order can have many tickets.
- **Order:** the purchase record, including items, price paid, payment status, delivery status, delivery date and warranty end date.
- **Incident:** a technical problem in a KartNest service (for example, payments failing) that affects many customers at once.
- **Holding message:** the short, approved customer message used while an incident is open. Agents do not write their own.
- **Manual queue:** tickets the Copilot could not classify with enough confidence. A person reads them first and classifies them by hand.
- **Near-breach:** a ticket that has used 80% or more of its first-response or resolution limit.
- **Goodwill exception:** a favourable decision that policy would not normally allow, approved by a Support Manager with a written note.

### 1.5 How to use this handbook
Read the section that matches the customer's request, apply its checks in order, and note the section number in the reply or the ticket so the next person can see why the decision was made. When two sections seem to conflict, the stricter rule applies and the agent asks the Support Manager. When the handbook does not cover a situation, the agent does not invent a rule. The agent escalates and records what was missing.

---

## 2. Ticket Priority and Time Limits

### 2.1 Priority levels
| Priority | Typical examples |
|---|---|
| P1 Critical | Money deducted but order failed, account takeover, safety issue with a product |
| P2 High | Damaged or wrong item, order not delivered 5+ days past promised date, repeat or angry customer |
| P3 Medium | Warranty claim, standard return or refund request, delivery delay of 1 to 4 days |
| P4 Low | General questions, feedback, invoice requests |

### 2.2 Time limits by priority
| Priority | First-response limit | Resolution limit | Near-breach flag at |
|---|---|---|---|
| P1 Critical | 15 minutes | 4 hours | 80% of limit used |
| P2 High | 1 hour | 8 hours | 80% of limit used |
| P3 Medium | 4 hours | 24 hours | 80% of limit used |
| P4 Low | 8 hours | 72 hours | 80% of limit used |

### 2.3 Timer rules
1. Timers start when the ticket is created.
2. The first-response timer stops when an agent sends the first reply to the customer.
3. The resolution timer pauses while the ticket is in status "Waiting for customer".
4. Tickets linked to an active incident keep their timers running, but managers may extend the resolution limit by up to 24 hours with a note.

### 2.4 Worked examples for priority
- A customer writes that ₹3,499 was deducted but the order shows "failed". This is **P1**, because money has left the customer's account and the customer has nothing in return.
- A customer received a cracked phone screen and has photos. This is **P2**, because the item is damaged and the customer needs a quick decision.
- A customer asks to return a pair of jeans because the size is wrong, inside 7 days. This is **P3**, a standard return.
- A customer asks for a duplicate invoice for an old order. This is **P4**.
The Copilot suggests a priority from the wording of the ticket and the order record. The agent checks it and raises it when the facts justify a higher level. A ticket that mentions a safety risk (a burning smell from a charger, for example) is treated as P1 whatever the order value.

---

## 3. Returns and Refunds

### 3.1 Return windows
| Reason | Window (from delivery date) | Condition |
|---|---|---|
| Damaged, defective or wrong item | 10 days | Photo or video evidence required |
| Change of mind: fashion, home, accessories | 7 days | Unused, original packaging and tags |
| Change of mind: electronics and appliances | 7 days | Unopened and sealed only |

### 3.2 Damaged or defective on arrival
1. Check the delivery date is within 10 days of the claim.
2. Check that the customer has supplied photo or video evidence, or ask for it (status: needs more information).
3. If both pass, the claim is **eligible**. Offer a replacement or a full refund, the customer's choice.
4. Return shipping is free for eligible damaged or defective claims.

### 3.3 Change of mind
Eligible only inside the 7-day window and when the condition in 3.1 is met. The customer pays return shipping of ₹99, deducted from the refund.

### 3.4 Non-returnable items
Innerwear, opened personal-care items, gift cards, digital products, and items marked "Final Sale" at purchase.

### 3.5 Refund amount
The refund equals the item price paid, plus original shipping if the claim is eligible under 3.2. Coupons and wallet credit used are refunded to the original payment source in the same proportion.

### 3.6 Refund approval
- **Every refund needs Support Manager approval before it is issued, whatever the amount.** An agent may only request a refund once eligibility checks pass. The money is released when the manager approves.
- Managers may issue a refund directly.
- Splitting one order into several smaller refunds to avoid the limit is not allowed.

### 3.7 Refund timelines
Approved refunds reach the original payment method in 5 to 7 business days. UPI and wallet refunds typically arrive in 2 to 3 business days.

### 3.8 Evidence standards for damaged or defective items
Photo or video evidence must show the item and the defect clearly. For a damaged parcel, a photo of the outer packaging as well as the item is helpful but is not required. If the evidence is blurry, shows a different item, or does not show the defect, the agent asks once, politely, for a clearer photo and sets the status to "Needs more information". The claim is not rejected for poor image quality on the first attempt. If the customer cannot supply evidence, the agent explains the options under 3.3 and does not treat the claim as eligible under 3.2.

### 3.9 Replacement or refund
For an eligible damaged or defective claim the customer chooses between replacement and refund. A replacement is offered only when the item is in stock. If it is not in stock, the agent offers a refund or a wait with a firm date. Agents do not steer customers towards a replacement to avoid a refund.

### 3.10 Return shipping and pickup
Free return shipping (3.2) is arranged through the carrier pickup service. The customer is told the pickup window and what to pack. If the carrier fails to collect the item twice, the agent raises a carrier investigation and the claim stays open. The refund is issued when the carrier scans the item, or when the second failed pickup is confirmed, whichever is earlier. The customer is not asked to visit a courier office unless they choose to.

---

## 4. Warranty

### 4.1 Warranty periods
| Category | Warranty period (from delivery date) |
|---|---|
| Electronics (phones, laptops, audio) | 12 months |
| Home appliances | 24 months |
| Accessories | 6 months |
| Home and kitchenware | 6 months |
| Fashion | No warranty (30-day quality check only) |

### 4.2 What is covered
Manufacturing defects and failures under normal use during the warranty period. The warranty end date is stored on every order record.

### 4.3 What is not covered
Physical or liquid damage, unauthorised repair, normal wear, and failures after the warranty end date.

### 4.4 In-warranty claims
If the claim date is on or before the warranty end date and 4.3 does not apply, the claim is **eligible**. Offer repair or replacement. A refund is offered only if repair and replacement both fail.

### 4.5 Out-of-warranty claims
A claim made after the warranty end date is **not eligible** for free repair, replacement or refund. The agent must offer an alternative:
1. **Paid repair** at the KartNest Service Centre. Fee: inspection ₹299 (waived if repair is accepted) plus parts and labour quoted after inspection.
2. A **loyalty coupon of ₹250** towards the customer's next purchase, if the customer has two or more earlier orders.
Agents must not promise a free exception. Only a Support Manager may approve a goodwill exception, with a note.

### 4.6 Warranty evidence checklist
Before deciding a warranty claim, the agent confirms four facts from the order record and the ticket: the **delivery date**, the **warranty end date**, the **date of the claim** and the **category** of the item. If any of these is missing from the order record, the agent states what is missing and asks the customer for the invoice or delivery proof. The agent does not guess a date. The decision is then made strictly by comparing the claim date with the warranty end date.

### 4.7 Repair and replacement turnaround
Repairs at the KartNest Service Centre normally take 7 to 10 business days from the day the item is received. Replacements for eligible in-warranty claims are dispatched within 3 business days. The customer is given the expected date in the reply. If the date will be missed, the agent informs the customer before the date passes.

---

## 5. Delivery

### 5.1 Delivery delays
- 1 to 4 days past promised date: apologise, share tracking status, no compensation.
- 5 or more days past the promised date: priority P2, and the customer may cancel for a full refund or accept a ₹100 delay coupon.

### 5.2 Lost parcels
If tracking shows no movement for 7 days, treat the parcel as lost and offer a replacement or full refund. Refunds still need manager approval (3.6).

### 5.3 Delivered but not received
Ask for building or neighbour checks and raise a carrier investigation. Decision within 3 business days.

### 5.4 Wrong item delivered
A wrong item is treated like a damaged item under 3.2: the 10-day window applies, photo evidence is required, return shipping is free, and the customer chooses between the correct item and a full refund. The agent records the order number and the item received so the warehouse can investigate.

### 5.5 Carrier investigations
When a carrier investigation is raised, the agent tells the customer the investigation reference and the date by which a decision will be made (5.3). The agent updates the customer even if there is no news by that date. A claim is never left open without a next update date.

---

## 6. Payments

### 6.1 Money deducted but order failed
1. Check the order's payment status. If it is "failed" or "pending" and the customer reports a deduction, the amount is normally auto-reversed by the bank within 5 to 7 business days.
2. Priority is **P1**.
3. Never tell the customer to simply retry the payment before checking for an active incident.
4. Never issue a manual refund for a payment that never completed. Instead, confirm the reversal timeline and provide the transaction reference.

### 6.2 Double charge
If two successful payments exist for one order, refund the duplicate. The Agent Refund Limit applies.

### 6.3 Payment failures during an incident
When a ticket is linked to an active incident, agents use only the Manager-approved holding message (Section 9) and do not give their own explanation of the cause.

### 6.4 Bank reversal timelines by payment method
| Payment method | Typical time for an automatic reversal |
|---|---|
| Credit and debit card | 5 to 7 business days |
| UPI | 2 to 3 business days |
| Net banking | 3 to 5 business days |
| Wallet | 2 to 3 business days |
The agent quotes the timeline for the customer's own payment method and never promises an earlier date than the table.

### 6.5 What to tell the customer about a failed payment
1. Say clearly that the order was not completed and the customer has not been charged for goods.
2. Say that any amount shown as deducted is normally returned automatically by the bank, and give the timeline from 6.4.
3. Give the transaction reference so the customer can ask the bank.
4. Ask the customer not to place the order again until the problem is resolved when a payment incident is active (Section 9).
5. Invite the customer to contact us again if the amount has not returned after the stated time, and escalate if it has not.

---

## 7. Escalation to the Support Manager

A ticket must be escalated when **any** of these is true:

| Code | Trigger |
|---|---|
| E1 | The customer has contacted us **3 or more times** about the same order |
| E2 | The customer's tone is **strongly negative** (anger, threats of public complaints) |
| E3 | The order value is **above ₹25,000** and a refund is requested |
| E4 | The customer mentions a legal notice, consumer court or a chargeback |

On escalation the agent adds the customer history and a short summary. The Support Manager replies or approves the next action within 2 hours. Refunds on escalated tickets always need manager approval, whatever their amount.

### 7.1 What an escalation note contains
Every escalation includes the order number, the amount, a two-line summary of the problem, the customer's earlier contacts with dates, what the agent has already offered, and the trigger code (E1 to E4). The note must be factual. It does not describe the customer's character.

### 7.2 What happens after escalation
The agent tells the customer that a senior colleague is looking into the case and when to expect an answer (within 2 hours of the escalation, as stated above). The agent does not discuss the outcome until the Support Manager has decided. If the Support Manager asks for more information, the agent responds within the same working day.

---

## 8. Tone Guidance

1. Greet the customer by first name and thank them for contacting us.
2. Acknowledge the problem in one sentence before explaining the policy.
3. Use plain, short sentences. No jargon, no internal codes.
4. Give the decision first, then the reason, then the next step.
5. When the answer is a refusal, always offer an alternative that policy allows, and never blame the customer.
6. For angry customers, apologise once, sincerely, and avoid defensive phrases such as "as per policy" or "unfortunately you must".
7. Never promise something this handbook does not allow.
8. Close with one clear next step and our commitment to follow up.

### 8.1 Examples of wording
- **Instead of** "As per policy, you are not eligible", **write** "I am sorry the item stopped working. It is now past its warranty period, so I cannot arrange a free repair, but I can offer a paid repair or a ₹250 coupon."
- **Instead of** "You should have contacted us earlier", **write** "Thank you for the details. Here is what we can do now."
- **Instead of** "Your payment failed because of our system", **write** "Some payments are failing at the moment. Your money will be returned automatically, and we will update you by {time}." Until engineering confirms a cause, the agent never states one.
- **For an angry customer**, one clear apology and a concrete next step are better than three apologies and no action.

---

## 9. Incident Handling for Support

### 9.1 Linked tickets
When tickets are correlated with an incident, agents see a banner with the incident status and the approved holding message.

### 9.2 Holding messages
- Only the **Support Manager** can approve and publish a customer-facing incident message.
- A holding message states the issue in plain words, that KartNest is working on it, what the customer should do (for example, not retry the payment), and when the next update will come.
- It must not state a root cause until engineering has confirmed it.

### 9.3 After the incident
Each linked ticket is reviewed individually. Customers owed a refund or reversal are handled under Sections 3 and 6 once the incident is resolved.

### 9.4 Agent checklist during an incident
1. Check the incident banner on the ticket. If there is one, read the status and the holding message.
2. If the holding message is approved, send it, edited only to add the customer's name and order details.
3. If it is not yet approved, do not send any explanation. Ask the Support Manager and keep the ticket open.
4. Never guess the cause, the fix time or the compensation.
5. If the banner looks wrong (for example, the customer's problem is clearly different), use the unlink button and handle the ticket normally. Unlinking is recorded in the audit log.
6. When the incident is resolved, review each linked ticket as described in 9.3.

---

## 10. AI Copilot Rules

1. The Copilot recommends eligibility with reasoning and cites handbook sections.
2. The Copilot drafts replies and incident summaries. A person edits and sends.
3. The Copilot must not send replies, issue refunds, publish messages, or restart, roll back or deploy anything.
4. Where data is missing, the Copilot says what is missing and what is needed next, and does not guess a cause.
5. Tickets classified below 0.60 confidence go to the manual queue.
6. Every recommendation, human edit and decision is recorded in the audit log.

### 10.1 Reviewing Copilot output
The agent reads the reasoning, checks that each cited section says what the Copilot claims, and compares the order facts shown with the order record. A recommendation with low confidence, missing data, or a citation that does not match the case is corrected by the agent or sent to the manual queue. The agent edits the draft reply freely. The audit log records whether the sent reply differs from the draft, so reviewers can see where the Copilot needs improvement. The Copilot's suggestion is never a reason to skip a check in this handbook.

---

## 11. Customer Channels

### 11.1 Web, app, email and chat
A ticket from any channel is handled by the same rules. The channel is recorded on the ticket. Replies go back through the channel the customer used unless the customer asks otherwise.

### 11.2 Language and format
Replies are written in the language of the customer when an agent can do so well. Otherwise the agent uses clear, simple English and avoids idioms. Replies are plain text with short paragraphs. Long policy text is summarised and not pasted.

### 11.3 Response expectations
The first reply states that the request has been understood and what will happen next. An automatic acknowledgement does not count as the first response for the timer in Section 2.

---

## 12. Privacy and Data Handling

### 12.1 What agents may see
Agents see only the customer, order and ticket data needed to solve the request. Card numbers are never stored or shown. Payment references and the last four digits of a card are the most that appear.

### 12.2 What agents must not do
Agents must not share one customer's information with another person, must not read out full addresses or phone numbers in a reply unless the customer supplied them in the same ticket, and must not copy customer data into personal notes or outside tools.

### 12.3 Identity checks
Before changing a delivery address, a phone number or an email address, the agent confirms that the request comes from the account holder by checking two details held on the order (for example, the order number and the registered email). A request that fails the check is escalated and is not actioned.

### 12.4 AI and personal data
The Copilot receives only the ticket, order and policy text needed for the task. Its tool calls are listed with each recommendation so a reviewer can see exactly which data was read.

---

## 13. Fraud and Abuse Awareness

### 13.1 Warning signs
Several refund claims on one account in a short period, claims for items that the order record shows as delivered and signed for, photos that appear to be reused from elsewhere, and requests to send refunds to a different payment method.

### 13.2 What to do
The agent does not accuse the customer. The agent applies the normal checks, asks for the evidence required by this handbook, and escalates under Section 7 if the pattern remains unclear. Refunds always go back to the original payment source (3.5). A request for any other destination is escalated.

---

## 14. Special Periods and Cases

### 14.1 Festive sales
During announced sale periods the delivery promise may be extended by up to 3 days. The extended date is stored on the order and used for the delay rules in Section 5. Return windows are not changed.

### 14.2 Gifts
For an item bought as a gift, the claim is handled with the buyer. The recipient's details are not shared with the buyer beyond the delivery status.

### 14.3 Orders with several items
A claim is evaluated per item. Refund limits in 3.6 apply to the total refund for the order, not to each item separately.

---

## 15. Quality Review

### 15.1 Sampling
The Support Manager reviews a sample of closed tickets each week, including tickets where the sent reply differed from the Copilot draft and tickets that were escalated.

### 15.2 What reviewers look for
Correct policy section, correct decision, plain tone, the next step stated clearly, and a record in the audit log. Findings are shared with the whole team and are used to improve this handbook.

---

## Appendix A. Approval Matrix

| Action | Agent | Manager |
|---|---|---|
| Request a refund, eligible, not escalated | Yes (request only) | Yes (can issue) |
| Issue a refund of any amount | No | Yes |
| Any refund on an escalated ticket | No | Yes |
| Goodwill exception | No | Yes |
| Publish incident customer message | No | Yes |
| Resolve incident | No | Yes |

## Appendix B. Product Categories
`electronics`, `appliances`, `accessories`, `home`, `fashion`

## Appendix C. Frequently Asked Questions
**Can an agent issue a refund without approval if the customer is very upset?** No. Every refund is approved by the Support Manager (3.6, Section 7).

**The customer says the item stopped working one week after the warranty ended. Can the agent make an exception?** No. The agent offers the alternatives in 4.5. Only a Support Manager may approve a goodwill exception, with a note.

**A customer wants to retry a failed payment right now. Is that fine?** Not before checking whether an incident is active (6.1, Section 9). If one is active, the customer is asked to wait for the update.

**The Copilot says "eligible" but the evidence is missing. What now?** The agent asks the customer for the evidence and sets the status to needs more information (3.2, 3.8).

**What if the order record is missing?** The agent asks the customer for the order number or the invoice and does not decide on the claim until it is found (4.6).

**Can an agent unlink a ticket from an incident?** Yes, when the ticket is clearly a different issue. The action is recorded in the audit log (9.4).

## Appendix D. Worked Examples
**Example 1: eligible damaged item.** A customer reports a cracked headphone case on day 4 after delivery and sends two clear photos. The order value is ₹2,799. Section 3.2 applies: the claim is inside 10 days and has evidence, so it is eligible. The customer chooses a refund. The agent requests the refund (the Support Manager approves it under 3.6), quotes the refund timeline from 3.7, and sends the reply.

**Example 2: out-of-warranty electronics.** A customer reports that a mixer grinder stopped working 26 months after delivery. Appliances carry 24 months of warranty (4.1), so the claim is outside it (4.5). The reply gives the decision first, then the paid repair option with the ₹299 inspection fee, and a ₹250 coupon when the customer has two or more earlier orders. No free exception is promised.

**Example 3: repeat contact.** A customer writes for the third time about the same late order and uses angry language. Triggers E1 and E2 apply (Section 7). The agent writes an escalation note under 7.1, tells the customer a senior colleague will respond within 2 hours, and does not issue any refund without manager approval.
