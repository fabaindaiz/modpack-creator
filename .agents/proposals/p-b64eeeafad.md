---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-b64eeeafad
bundle: agent-guides
carrier: r-7985ee
base: 0.0.43
digest: 6a21de0143e9
kind: knowledge
action: new
target: api-text-for-a-reader-who-cannot-ask
lacks: a second project applying it, and the home's review of its countable checks
seen: "2026-12-08"
---

# Proposal: api-text-for-a-reader-who-cannot-ask

An API read by programs and by AI agents is documented for a reader who cannot ask a follow-up question, so each text answers in advance the questions that reader would have asked. Concretely: (1) every operation description states what it does, the permission it needs, what it never changes, the order a list comes in and how to get the next page; (2) every state-changing request ends with one sentence saying whether it is safe to repeat after a lost answer, and when it is not, what to read before asking again; (3) every response property has a one-sentence description that says what it is, its unit or format, when it is null, empty or zero and what that means, and which other field it must be read with; (4) every error names the exact thing missing or in the way (the permission, the entry that holds a key), so the next step is obvious; (5) every response example uses values the published schema accepts, checked against the published schema rather than the model; (6) the top-level guide for agents explains the workflow (paging, what never changes in a version, how removals are announced, what may be repeated) with a literal example per rule, and every operation it names exists. The countable parts (a minimum of sentences per operation, the repeat sentence on every state-changing request, a description per property, examples inside the published enums) are tests; the rest is review. The standard is kept as a living section of the project's writing guide: a better phrasing found later is added there with its example, rather than fixed in one place.

## Evidence

One project applied it to a versioned HTTP API made ready for AI agents: about 370 property descriptions and the operation, parameter, error and guide texts, written by agents unattended and reviewed in two isolated rounds. The project owner approved all of it without a single change and asked for it to become the standard for every later text, to be improved over time. The reviews found what the standard guards against: a request marked repeatable whose job, once finished, ran again on a retry (the repeat sentence must cover the time after the work ends, not only while it runs); an example value outside the published enum that a model-only check let through; a null with no stated meaning. Related practice: RFC 6750 section 3 (name the missing scope in the challenge), RFC 9745 (announce deprecation with a header), the llms.txt convention for an agent-facing guide.
