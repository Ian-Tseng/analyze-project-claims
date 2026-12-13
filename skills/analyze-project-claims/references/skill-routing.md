# Route next actions to specialist skills

An audit ends with a recommended next action. When another installed skill is
built for that action, hand the action to it instead of doing the work ad hoc
or stopping at a recommendation. This guide says when to route, how to choose
the skill, what to pass, and what comes back.

## When to route

Route after the audit has produced its conclusion, inconsistency table and
recommended next action. Do not route before the claims are classified: the
handoff needs the claim IDs, evidence and success signal the audit produced.

For each recommended action, decide one of:

- **invoke:** the user asked for the work to be done (fix, repair, continue,
  review, check, ship), or project or user instructions say to invoke a
  matching skill (for example a `CLAUDE.md` routing rule such as "when in
  doubt, invoke the skill"), and the action is within current authority;
- **recommend:** the audit was read-only or the action needs authority the user
  has not given. Name the skill and the exact request in the return so the user
  can start it in one step;
- **none:** no available skill matches. Do the work directly when authorized,
  or report it as a plain next action.

Routing never widens authority. A read-only audit stays read-only: recommend,
do not invoke, a skill that edits, deploys, publishes, pushes, posts or spends.
Skills that ship, merge, deploy, publish or send messages still need the
user's explicit approval for that specific action.

## Choose the skill

Use the host's list of available skills; never invoke a name that is not
listed. Match on the action the audit recommends, not on keywords in the
project. Prefer the narrowest skill that owns the action, and pick one primary
skill per action.

| Recommended action | Skill to look for (examples) |
| --- | --- |
| Find the root cause of a failure, error or contradicted behaviour claim | a debugging/investigation skill (`investigate`, `gstack-investigate`) |
| Check a diff or pull request before it lands | a code-review skill (`review`, `gstack-review`, `code-review`) |
| Security, secrets or trust-boundary claim | a security review skill (`cso`, `security-review`) |
| Verify user-facing behaviour of a site or app | a QA skill (`qa`, `qa-only`; `run` to launch the app) |
| Re-examine architecture, plan or scope | a plan review skill (`plan-eng-review`, `plan-ceo-review`, `autoplan`, `spec`) |
| Visual or design inconsistency | a design review skill (`design-review`, `plan-design-review`) |
| Start, monitor or resume experiments, sweeps or long runs | a research monitoring skill (`monitor-research-architecture`) |
| Manuscript, abstract or supplement claims and consistency | a manuscript skill (`manuscript-check-workflow`, `effective-paper-writing`, `natural-wording`) |
| Chart or figure that must show the evidence | a visualization skill (`dataviz`) |
| Missing or stale documentation of an established claim | a documentation skill (`document-generate`, `document-release`) |
| Ship an accepted, verified change | a ship/deploy skill (`ship`, `land-and-deploy`), with explicit approval |
| Save or resume audit state across sessions | a context skill (`context-save`, `context-restore`) |
| Performance or regression claim | a benchmark or health skill (`benchmark`, `health`) |

Skill names differ between hosts and installations (for example a `gstack-`
prefix). Match the purpose; the examples are not a required list.

When two skills fit, prefer the one the project's own instructions name for
that action, then the more specific one. When no project rule exists and the
choice changes the outcome, name both in the return and let the user choose.

## What to pass

Give the specialist skill a short handoff brief:

```text
action: <the recommended next action, one sentence>
claims: <claim and objective IDs affected>
evidence: <paths, commands, run IDs, line references>
success signal: <what would support the claim>
failure signal: <what would contradict it>
authority: <read-only | edit in <scope> | approval needed for <action>>
do not: <historical evidence or files that must not be rewritten>
```

Keep the brief bounded to the action. Do not pass the whole audit.

## What comes back

The specialist skill's result is new evidence, not acceptance. After it
returns:

1. record which skill ran, its inputs and its outcome in the existing project
   record;
2. reclassify the affected claims from the new evidence, and recheck dependent
   risks and decisions;
3. report what changed and what remains unresolved.

A specialist skill reporting "done", "fixed" or "passed" does not by itself
promote a claim. Apply the same evidence rules as any other source.

## Limits

- One hop: a skill invoked from this one must not invoke
  `analyze-project-claims` again for the same handoff. Review its result here.
- Routing does not continue the repair loop. The repair-cycle limits,
  quality-receipt limits and the rule against recursive skill invocation in
  the repair section still apply.
- Route each recommended action at most once per audit. If the routed skill
  fails or stops without evidence, report that and stop; do not route the same
  action to a second skill without a new reason.
- Do not route lifecycle receipts, quality receipts, analytics, update
  maintenance or evidence nomination. Those have their own sections and
  authorities.

## Report routing in the return

Add one row per recommended action:

```text
next action | skill | invoked or recommended | reason | result or request to run
```

Use `none` in the skill column when nothing matched.
