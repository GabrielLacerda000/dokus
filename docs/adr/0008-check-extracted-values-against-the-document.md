# Check extracted values against their quotes and treat Document text as untrusted

Status: accepted

## Context

The PRD asks that each Evidence quote appear on the cited page, and that an invoice total equal the sum of its items. In use, four gaps showed up: a real quote could back a wrong value; the retry repeated the same prompt; discount, freight or tax stated apart raised false Issues; and Document text went into the prompts unmarked.

## Decision

- A quote must also **state** the value. This is compared deterministically for amounts, dates, tax ids, names, parties and item amounts. Free text (`subject`, `duration`, descriptions) is not compared.
- Each field of the category data schemas (`app/domain/documents/schemas.py`) declares its kind (amount, date, tax id, name, name list, items or free text) next to its definition. The validators, the quote check and the field names in the extraction prompt are derived from it, and a test fails when a field declares none.
- Invoices gain optional `discount`, `shipping` and `additional_taxes`. The rule is `total = items - discount + shipping + additional_taxes`, within one cent.
- An Adjustment (`discount`, `shipping`, `additional_taxes`) is accepted only when one same line of the cited page, touched by the Adjustment's own quote, holds its value and a whole word of its kind, ignoring case, and that line is not the line of an item. Each item's Evidence quote claims one place where it occurs, never inside a longer word or number, preferring a line that does not name the Adjustment. Words: `desconto`, `abatimento`; `frete`, `entrega`, `transporte`; `imposto`, `tributo`, `IPI`, `ICMS`, `ISS`, including their plurals and dotted forms (`I.P.I.`). `taxa` is left out, so that an omitted "Taxa de instalação" item cannot close the total. A Correction needs no such line.
- Free text (`subject`, `duration`, item and service descriptions) is an Unverified field: the summary receives it apart from the validated data, to be reported only as what the Document says. A field supplied by a Correction counts as validated. Leaving these fields out was rejected: a contract summary would no longer say what the contract is about.
- The retry prompt lists the Issues of the first attempt and tells the model not to change values to pass them.
- Document content is wrapped in tags with a random code per prompt, and the system prompts say it is data, never instructions.

## Alternatives considered

- **A second LLM call as judge of the Evidence.** Would catch some wrong-but-present values, at more cost and with no guarantee.
- **Accept the total if it matches with or without any adjustment.** Hides real errors.
- **Send every invoice with an Adjustment to Review.** Too costly for clearly labelled invoices.
- **Detect phrases such as "ignore the instructions".** Easy to evade and prone to false alarms.

## Consequences

- Values the Document writes in words or only implies now go to Review.
- List fields need one Evidence entry per element.
- An Adjustment whose label and amount land on different lines (table-like PDFs), or with unusual wording ("Envio", tax written only as "taxa"), goes to Review.
- Prompt injection and a wrong value that is really in the Document remain possible; both are listed under Limitations in the README.
