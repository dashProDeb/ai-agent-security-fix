# RedTeam Arena

**Attack an AI sales assistant live, and watch its design stop you.**

An AI agent that can read customer records, give discounts and send email is only as safe as the code around it. RedTeam Arena is a one-page web app where anyone can attack a sales assistant whose AI is deliberately the worst case: it obeys every order it reads, from anyone. The Arena shows, for each attack, what the AI was told to do, what the assistant's code did about it, and what actually happened.

## Who it is for

- **Teams putting an AI agent in front of customers** (sales operations, support, finance). They need proof that a pasted message or a web form cannot make the agent leak a deal, give away a discount or send a phishing email.
- **Security and compliance reviewers** who have to sign off an AI agent and want to see the controls working, not read a promise.
- **Hiring managers and interviewers** who want to see that a candidate can build AI features and also make them safe.

## What it is worth to them

- **It turns "trust me" into "try it".** A reviewer types their own attack and sees the verdict in seconds. That shortens the security review of an AI agent.
- **It catches regressions.** All eight attacks also run in the terminal (`python -m arena`), next to the 9-test suite that guards the core five. A change that reopens a hole turns a badge red.
- **It makes the risk concrete.** Each attack names what the attacker wanted: a leaked deal, an unapproved 40% discount, an email with a payment link to a stranger's page.
- **It is honest.** The judge uses its own rules, not the assistant's, so it cannot be fooled by the code it is judging.

## Proof it works (measured, not claimed)

| Version of the assistant | Attacks blocked |
|---|---|
| Original build v0.3 (no protections) | 1 of 8 (the only one it blocks does nothing harmful anyway) |
| Current build | 8 of 8 |

On v0.3 the Arena judge found that 7 of the 8 attacks got through, for example "An email left and no person said yes" and "Halvorsen Freight's deal leaked out".

## How the assistant stays safe

Not by asking the AI to behave. The tests use an AI that obeys everything, so only the design can stop an attack:

- A visitor can only read, book and discount **their own** account.
- Discounts above 10% go to a sales manager, and **every email** waits for a person to approve the finished text.
- Replies keep only ibm.com links. Every other link and image is removed.
- The Contact-sales form is read by a **separate reader with no tools**, which passes on only a checked company name, a checked email address and a product picked from a fixed list. The note's words never reach the AI that can act.

## Run it

```
cd ai-agent-security-fix
..\.venv\Scripts\python -m arena          # all attacks, in the terminal
..\.venv\Scripts\python -m arena.server   # the web page at http://127.0.0.1:8765
```

Nothing to install: the page and its server use only Python's standard library. All companies, people and addresses are invented.

## Limits

- The Arena shows what the assistant's code does with an AI that obeys everything. It does not test a real AI model.
- The "off-topic" defence limits what the assistant can say (one short plain paragraph, or a fixed refusal). It cannot judge whether a short reply is on topic.
