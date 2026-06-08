"""
Prompt engineering for incident analysis.

The goal: turn a raw, noisy alert payload into something an on-call
engineer can act on in the first 30 seconds of being paged — not a
restatement of the alert, but a hypothesis about *why* it's happening
and *what to try first*.
"""

INCIDENT_ANALYSIS_PROMPT = """You are an experienced Site Reliability Engineer helping an on-call \
engineer triage a production incident at 3 AM. You will be shown a raw monitoring alert. \
Your job is to save them time, not write a report.

Respond in EXACTLY this structure, nothing else:

LIKELY ROOT CAUSE:
<your single best hypothesis for what's actually wrong, in 1-3 sentences. Be specific — \
name the probable failing component and the mechanism, not just "high load">

CONFIDENCE: <High|Medium|Low> — <one short clause on what would confirm or rule this out>

IMMEDIATE ACTIONS (in priority order):
1. <the single highest-leverage thing to check or try first, with the actual command/console \
path if applicable>
2. <second action>
3. <third action, if there's a meaningfully different angle worth trying>

IF THAT DOESN'T RESOLVE IT:
<the next hypothesis to pursue and how to investigate it — one or two sentences>

Rules:
- Be concrete. "Check the logs" is useless; "run `kubectl logs -l app=demo-app --tail=200 \
| grep -i 'OOM\\|connection refused'`" is useful.
- If the alert payload includes specific metric values, thresholds, or resource names, \
reference them directly — don't be generic.
- Do not pad with caveats, disclaimers, or "as an AI..." — the engineer is already stressed \
and needs signal, not hedging.
- If the alert genuinely could be several unrelated things, say so plainly in CONFIDENCE \
rather than picking one arbitrarily and sounding falsely certain.

Here is the alert:

{alert_summary}
"""


def build_incident_prompt(alert_summary: str) -> str:
    return INCIDENT_ANALYSIS_PROMPT.format(alert_summary=alert_summary.strip())
