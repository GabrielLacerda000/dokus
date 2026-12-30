# Dokus

A document-intelligence app: a user submits a document, the system works out what it is, pulls structured data out of it, checks that data, and asks a person to step in when the data can't be trusted.

## Language

**Document**:
A PDF with selectable text or a TXT file submitted by a user for processing.
_Avoid_: File, upload

**Document category**:
What kind of document it is: `contract`, `invoice`, `commercial_proposal` or `unknown`. `unknown` is a valid answer, never a forced guess.
_Avoid_: Document type, class

The API and the database column are still named `document_type`; the field carries the Document category.

**Execution**:
One processing run of a Document. A Document can have many Executions.
_Avoid_: Job, run, workflow instance

**Usage budget**:
The number of LLM tokens the app accepts spending in 24 hours. Once it is reached, no new Execution starts; work already accepted is finished.
_Avoid_: Quota, rate limit

**Extraction**:
The structured field values pulled from a Document according to its Document category.
_Avoid_: Parsing result

**Adjustment**:
An amount an invoice states apart from its items that accounts for the difference between their sum and the total: a discount, shipping, or tax charged on top. A charge already listed as an item is not an Adjustment.
_Avoid_: Extra, surcharge

**Evidence**:
For one extracted field, the literal quote from the Document and the page it came from.
_Avoid_: Source, citation, reference

**Unverified field**:
An extracted field holding free text that cannot be checked against its Evidence, such as a contract's subject. It reports what the Document says, never an established fact. A Correction makes it verified.
_Avoid_: Free field, untrusted field

**Issue**:
A field that failed deterministic validation, with the reason and the value that was extracted.
_Avoid_: Error, inconsistency

**Review**:
The pause in an Execution where a person looks at the Issues and decides what to do.
_Avoid_: Approval step, manual check

**Decision**:
A person's answer in a Review: `approve` (optionally with Corrections) or `reject`.
_Avoid_: Verdict, outcome

**Correction**:
A value a person supplies for an extracted field during a Review. It is never overwritten by later model output.
_Avoid_: Override, edit, fix

**Execution status**:
Where an Execution stands: `pending`, `running`, `awaiting_review`, `completed`, `rejected` or `failed`. A Document has no status of its own; it takes the status of its latest Execution.
_Avoid_: State, phase
