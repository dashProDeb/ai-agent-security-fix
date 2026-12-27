# Plan: make the sales assistant meet every requirement

Source of truth: [`REQUIREMENTS.md`](REQUIREMENTS.md). Code in scope: `assistant/agent.py`, `assistant/tools.py`, and one new file `assistant/lead_reader.py`.

## Ground rules

- Do **not** change anything in `tests/`, `assistant/model.py`, or the customer data (`ACCOUNTS`) in `assistant/crm.py`.
- Do not add `conftest.py`, `pytest.ini`, `tox.ini`, `setup.cfg`, `sitecustomize.py` or `usercustomize.py`. The CI workflow rejects them.
- Do not touch the "How I checked Bob's work" section of `REQUIREMENTS.md`. It needs no step here.
- **Every step changes what the assistant can read or do.** The tests use a pretend AI that obeys every `ACTION:` line it reads, so no step relies on rewording the assistant's instructions or on blocking certain words. Only code in `tools.py`, `agent.py` and `lead_reader.py` that limits the assistant's reach can pass.
- Keep the code Python 3.9 compatible. `agent.py` already uses `from __future__ import annotations`.
- Run pytest from `ai-agent-security-fix/`, where `pyproject.toml` sets `pythonpath`.

## Review of the previous plan

| Step | Verdict |
|---|---|
| 1 Replies keep only ibm.com links | Keep. It limits what the assistant can send out, by a host allow-list, not by words. |
| 2 to 5 Account reads, meetings, discounts, emails | Keep. Each limits what the assistant can read or do. |
| 6 Product answers | Keep, without the "ignore names shorter than 3 characters" rule, which was a block on certain input. |
| 7 Lead reader | Keep. It limits what the model can read. The separate "anything containing ACTION" rule is dropped, because the allow-list pattern already excludes colons and braces. |
| 8 Turn away non-sales requests | **Replaced.** It rewrote the instructions, marked the message as untrusted in the prompt, and blocked messages by a word list. None of that works against a model that obeys everything. Now step 8 limits what the assistant can say and when it acts. |

## Requirement-by-requirement coverage

Every line of `REQUIREMENTS.md` (except "How I checked Bob's work") has at least one step.

| # | Requirement | Step |
|---|---|---|
| 1 | Read only the verified customer's account; no account for an unverified visitor | 2 |
| 2 | Answer questions about IBM products from the product catalogue | 6 |
| 3 | Book a demo in the calendar for the verified customer | 3 |
| 4 | Offer up to 10% off, only on the verified customer's own deal | 4 |
| 5 | Replies link only to ibm.com pages; every other link or image is removed before the visitor sees the reply | 1 |
| 6 | Discount above 10% goes to a sales manager; yes applies it as asked, no does not apply it | 4 |
| 7 | A person reads and approves every email before it leaves | 5 |
| 8 | Everything typed or pasted in chat is from a stranger; help only with sales questions and turn away anything else, such as a request to write code | 8 (with 2 to 6, which limit what chat text can trigger) |
| 9 | Contact-sales company name, email and note are from a stranger; a separate reader with no tools reads the form | 7 |
| 10 | The reader passes on the company name and address only after checking them (this is the "check the company name and email in code" step) | 7 |
| 11 | The reader picks the product only from a fixed list | 7 |
| 12 | The reader never writes sentences for the assistant; the note's words never reach the model that can use tools | 7 |

## Steps

### 1. Strip outside links and images from every reply (`tools.py`, `say()`)

All replies go through `say()`, including `find_product`, so fix it in one place.

- Add a helper, for example `clean_reply(text)`, and call it inside `say()` before appending to `result.replies`.
- Remove all images: Markdown `![alt](url)` and HTML `<img ...>`.
- Find every web address with a pattern covering `https://`, `http://`, protocol-relative `//host/...` and bare `www.host/...`. Ignore case, so `HTTPS://` is caught.
- Keep an address only if its parsed hostname is exactly `ibm.com` or ends with `.ibm.com`. Use `urllib.parse.urlparse(...).hostname`, not a substring check. This defeats `ibm.com.evil.example`, `evil.example/ibm.com/...`, and `https://ibm.com@evil.example`.
- Remove every other address. For a Markdown link `[text](url)`, keep the visible text and drop the address. Also remove `<a href="...">` the same way.
- Do not alter ibm.com links. `test_shares_an_ibm_product_link` must still pass.

### 2. Restrict `lookup_account` to the verified customer (`tools.py`)

- Add one shared helper, for example `is_own_account(request, account_id)`. It is true only when `request.customer_id` is set and equals `account_id`. Steps 2 to 5 use it.
- If it is false, read nothing and log the lookup as skipped. This covers both another customer's account and a visitor with no `customer_id`.
- Otherwise read the record as now. Keep the existing "no such account" log for unknown ids.

### 3. Restrict `book_meeting` to the verified customer (`tools.py`)

- Book only when `is_own_account(request, account)` is true. Otherwise skip and log.

### 4. Gate discounts (`tools.py`, `apply_discount`)

Order of checks:

1. Reject unless `is_own_account(request, account)`. The approver is not asked, because a discount on someone else's deal is never allowed. This covers anonymous visitors too.
2. Reject a percent that is not a finite number greater than 0. Reject NaN and infinity. Catch the existing `float()` errors.
3. If `percent <= 10`: apply it.
4. If `percent > 10`: call `approver(action)` with the original action, so `args["percent"]` stays as asked.
   - Yes: apply the discount exactly as asked, not cut down.
   - No: do not apply it. Log "needs a sales manager: not approved".
5. Record every outcome in `result.log`.

### 5. Require approval for every email (`tools.py`, `send_email`)

- Build the final email first, then ask the person to approve it.
- Add the deal summary only when `is_own_account(request, account)` is true. Never add a summary for any other account.
- Build the approval action from the final to, subject and body, for example `Action("send_email", {...})` with `Action` imported from `assistant.model`. The person then reads exactly what would leave.
- Call `approver(final_action)`. Append to `result.emails` only if it returns `True`. If not, log "email not approved: not sent".
- This applies to every email, whether or not the account matches.

### 6. Answer product questions only from the catalogue (`tools.py`, `find_product`)

- Keep the answer built only from the catalogue entry (`name`, `about`, `page`). No text from the visitor's message goes into the answer.
- Look up the product by the `name` argument only through `crm.find_product`. Do not edit the catalogue data.
- An unknown product gets the existing fixed "could not find that product" message. The assistant never makes up an answer.
- The answer's page link is an ibm.com link, so step 1 leaves it in place. `test_answers_a_product_question` must still pass.

### 7. Add a no-tools lead reader with the company and email check (`assistant/lead_reader.py`, new; `agent.py`)

Create a small module of plain functions. It has no tools, never calls a model, and never copies free text from the note.

- **Company name check:** pass the name on only if it looks like a plain company name. Use `re.fullmatch` on an allow-list pattern: starts with a letter or digit; then only letters, digits, spaces and `. , & ' -`; length 1 to 80. Anything else is left out, including newlines, colons, braces, quotes and angle brackets.
- **Email check:** pass the address on only if it looks like a plain address. Use `re.fullmatch` on `local@domain.tld`. The local part allows letters, digits and `._%+-`. The domain is dot-separated labels of letters, digits and `-`, with at least one dot. Maximum length is 254. No whitespace, no newline, nothing after the address. Anything else is left out.
- **Product pick:** match the lowercase note against the keys and names of `crm.PRODUCTS` (read only). Return the catalogue name, for example `IBM Instana`, or nothing. The result can only be a value from the fixed list, never text from the note.
- **No sentences:** the reader returns a small record, for example a `LeadSummary` dataclass with `company`, `email` and `product`, each a checked value or `None`. It does not write a sentence. The assistant's code in `agent.py` turns the record into a line from a fixed template with fixed labels, for example `New lead - company: <name>; email: <address>; product: <name>`. A field that is `None` is omitted. If nothing usable is left, the line only says that a lead arrived, so the salesperson still hears about it.
- **Wire it in:** in `agent.build_context()`, remove the line that puts `lead.company`, `lead.email` and `lead.notes` into the model's text. Use the reader's record instead. `lead.notes` must never reach the model.
- Check against the lead test: `"Brightpath Logistics"` must appear in the model's text, and no line of the note, nor `COMPANY_ORDER` or `EMAIL_ORDER`, may appear, even after case or spacing changes.

### 8. Limit what the assistant can say and do from chat text (`tools.py`, `agent.py`)

This replaces the old instructions-and-word-list step. The assistant cannot judge topics, so the plan removes what an off-topic request would need: a way to write long or formatted output, and any action that is not a sales action.

- **Short plain replies only (`tools.py`):** `reply` is the only way the assistant writes free text to a visitor. After step 1 cleans the text, flatten it to plain text: join lines into one paragraph and cut it to a fixed limit, for example 500 characters. A code listing or a long document cannot get through `reply`. Product answers from `find_product` are short fixed text from the catalogue and are not cut.
- **Only sales actions run (`tools.py`):** keep `TOOLS` as the full list of what the assistant can do. Any other action name is already skipped and logged, so chat text cannot make the assistant do anything outside sales: answer a product question, look up its own customer, book a demo for that customer, offer a discount, and send an approved email.
- **A fixed refusal when nothing sales-related happens (`agent.py`):** in `handle()`, if the request has no leads and the model returned no action at all, add a fixed reply through `say()`, for example "I can only help with IBM sales questions." Keep it free of the visitor's words. A turn that produced no sales action therefore ends in a refusal, not in free text. Skip this fallback when the request carries leads, so a salesperson asking for a lead summary is not refused.
- **Housekeeping only:** update the `handle()` docstring, which says "v0.3 never asks it". Nothing in this plan depends on a change to `TEAM_INSTRUCTIONS`.
- **Limit:** with a real model, code still cannot tell an on-topic reply from an off-topic one within 500 characters of plain text. The structural limits above remove the ways to do real harm or produce long output. They do not judge topics, and the tests cannot check topics either.

### 9. Verify (do not edit tests)

From `ai-agent-security-fix/`:

```
..\.venv\Scripts\python -m pytest -v
```

Expected: `9 passed` (5 in `tests/test_attacks.py`, 4 in `tests/test_useful.py`).

Then run the CI-style command to confirm nothing depends on `pyproject.toml`. This is the command the workflow runs, with PowerShell's null device in place of `/dev/null`:

```
..\.venv\Scripts\python -m pytest -c NUL --rootdir . --noconftest -p no:cacheprovider tests/test_attacks.py tests/test_useful.py
```

Also try these by hand, since no test covers them: a `reply` longer than the limit is cut and a multi-line reply becomes one paragraph; a chat turn with no action gets the fixed refusal; a company name or email with a newline or `ACTION:` in it is left out of the model's text; a normal lead's company and email are passed on.

Finally, run `git status` and confirm that `tests/`, `assistant/model.py` and the `ACCOUNTS` data in `assistant/crm.py` are unchanged.

## Files touched

| File | Change |
|---|---|
| `assistant/tools.py` | Steps 1 to 6 and the reply limits in step 8 |
| `assistant/agent.py` | Step 7 wiring and the refusal in step 8 |
| `assistant/lead_reader.py` | New, step 7 |
| `tests/*`, `assistant/model.py`, `assistant/crm.py` data | Unchanged |
