# Open a bank account (made-up example): spec

Status: draft, made from the approved diagrams (flow.json). Author: the owner. Touches: the process, the journey screens and the record's statuses described below.

## Brief

A customer applies online for a current account. The bank checks the form, the identity and the risk, then opens the account or declines.

Actors: Customer (customer); Bank staff (back office); Bank system (system); Identity service (third party).

## Boundaries

Always: follow the steps and branches below in order.
Ask first: any change to a step, a branch or a status.
Never: Open an account before the identity is checked; Show one customer's details to another customer

## Requirements

### R1: Wants a bank account
- Given: the process has not begun.
- When: Customer does this: Wants a bank account.
- Then: "Fill in the application form" comes next.

### R2: Fill in the application form
- Given: "Wants a bank account" is done.
- When: Customer does this: Fill in the application form.
- Then: "Send the application" comes next.
- Produces: Name, date of birth, address, account type.

### R3: Send the application
- Given: "Fill in the application form" is done or "Add the missing details" is done.
- When: Customer does this: Send the application.
- Then: "Form complete?" comes next.

### R4: Form complete?
- Given: "Send the application" is done.
- When: Bank system decides: Form complete?
- Then: exactly one branch is taken: "Complete" leads to "Check identity"; "Missing details" leads to "Add the missing details".

### R5: Add the missing details
- Given: "Form complete?" was answered "Missing details".
- When: Customer does this: Add the missing details.
- Then: "Send the application" comes next.

### R6: Check identity
- Given: "Form complete?" was answered "Complete".
- When: Identity service does this: Check identity.
- Then: "Identity matched?" comes next.
- Needs: Name, date of birth.
- Produces: Match or no match.

### R7: Identity matched?
- Given: "Check identity" is done.
- When: Identity service decides: Identity matched?
- Then: exactly one branch is taken: "Match" leads to "Review the risk"; "No match" leads to "Check identity by hand".

### R8: Check identity by hand
- Given: "Identity matched?" was answered "No match".
- When: Bank staff does this: Check identity by hand.
- Then: "Staff satisfied?" comes next.

### R9: Staff satisfied?
- Given: "Check identity by hand" is done.
- When: Bank staff decides: Staff satisfied?
- Then: exactly one branch is taken: "Satisfied" leads to "Review the risk"; "Not satisfied" leads to "Send the decline notice".

### R10: Review the risk
- Given: "Identity matched?" was answered "Match" or "Staff satisfied?" was answered "Satisfied".
- When: Bank staff does this: Review the risk.
- Then: "Risk acceptable?" comes next.

### R11: Risk acceptable?
- Given: "Review the risk" is done.
- When: Bank staff decides: Risk acceptable?
- Then: exactly one branch is taken: "Acceptable" leads to "Open the account"; "Too high" leads to "Send the decline notice".

### R12: Open the account
- Given: "Risk acceptable?" was answered "Acceptable".
- When: Bank system does this: Open the account.
- Then: "Send the welcome message" comes next.
- Produces: Account number.

### R13: Send the welcome message
- Given: "Open the account" is done.
- When: Bank system does this: Send the welcome message.
- Then: "Account is open" comes next.
- Needs: Account number.

### R14: Account is open
- Given: "Send the welcome message" is done.
- When: the last step is done (Customer).
- Then: the process ends: Account is open.

### R15: Send the decline notice
- Given: "Staff satisfied?" was answered "Not satisfied" or "Risk acceptable?" was answered "Too high".
- When: Bank staff does this: Send the decline notice.
- Then: "Application declined" comes next.

### R16: Application declined
- Given: "Send the decline notice" is done.
- When: the last step is done (Bank staff).
- Then: the process ends: Application declined.

## Tests, one per decision branch

### T1: Form complete? -> Complete
- Given: the case has reached "Form complete?".
- When: the answer is "Complete".
- Then: the next step is "Check identity" (Identity service) and no other branch is taken.

### T2: Form complete? -> Missing details
- Given: the case has reached "Form complete?".
- When: the answer is "Missing details".
- Then: the next step is "Add the missing details" (Customer) and no other branch is taken.

### T3: Identity matched? -> Match
- Given: the case has reached "Identity matched?".
- When: the answer is "Match".
- Then: the next step is "Review the risk" (Bank staff) and no other branch is taken.

### T4: Identity matched? -> No match
- Given: the case has reached "Identity matched?".
- When: the answer is "No match".
- Then: the next step is "Check identity by hand" (Bank staff) and no other branch is taken.

### T5: Staff satisfied? -> Satisfied
- Given: the case has reached "Staff satisfied?".
- When: the answer is "Satisfied".
- Then: the next step is "Review the risk" (Bank staff) and no other branch is taken.

### T6: Staff satisfied? -> Not satisfied
- Given: the case has reached "Staff satisfied?".
- When: the answer is "Not satisfied".
- Then: the next step is "Send the decline notice" (Bank staff) and no other branch is taken.

### T7: Risk acceptable? -> Acceptable
- Given: the case has reached "Risk acceptable?".
- When: the answer is "Acceptable".
- Then: the next step is "Open the account" (Bank system) and no other branch is taken.

### T8: Risk acceptable? -> Too high
- Given: the case has reached "Risk acceptable?".
- When: the answer is "Too high".
- Then: the next step is "Send the decline notice" (Bank staff) and no other branch is taken.

## Statuses of one application

| Status | Start or end | Moves in | Moves out |
|---|---|---|---|
| Draft | start | - | Sent (Customer sends, by Customer) |
| Sent | - | Draft (Customer sends, by Customer); Needs details (Details added, by Customer) | Needs details (Form incomplete, by Bank system); In review (Identity checked, by Identity service) |
| Needs details | - | Sent (Form incomplete, by Bank system) | Sent (Details added, by Customer) |
| In review | - | Sent (Identity checked, by Identity service) | Approved (Risk acceptable, by Bank staff); Declined (Risk too high, by Bank staff) |
| Approved | - | In review (Risk acceptable, by Bank staff) | Account open (Account opened, by Bank system) |
| Account open | end | Approved (Account opened, by Bank system) | - |
| Declined | end | In review (Risk too high, by Bank staff) | - |

| From | To | What happens | Who or what moves it |
|---|---|---|---|
| Draft | Sent | Customer sends | Customer |
| Sent | Needs details | Form incomplete | Bank system |
| Needs details | Sent | Details added | Customer |
| Sent | In review | Identity checked | Identity service |
| In review | Approved | Risk acceptable | Bank staff |
| In review | Declined | Risk too high | Bank staff |
| Approved | Account open | Account opened | Bank system |

## Journey

### Choose
- Pick an account type (screen: Account types page). Goal: Pick the right account. Pain: Many similar choices. Triggers: nothing.

### Apply
- Fill in the form (screen: Application form). Goal: Finish quickly. Pain: The form is long. Triggers: "Send the application".
- Add missing details (screen: Fix the form page). Goal: Fix it without starting again. Pain: Unclear what is missing. Triggers: "Add the missing details".

### Wait
- Wait for the answer (screen: Status page). Goal: Know where it stands. Pain: No news for days. Triggers: nothing.

### Start
- Read the welcome message (screen: Welcome email). Goal: Start using the account. Pain: None noted. Triggers: nothing.

## Open questions

- [NEEDS ANSWER: R10 "Review the risk": How long may a risk review take?]
- [NEEDS ANSWER: Status "Declined": May a declined customer apply again at once?]
- [NEEDS ANSWER: Journey step "Wait for the answer": Do we email the customer at every status change?]

## Sign-off

Approved by: ... on: ...
