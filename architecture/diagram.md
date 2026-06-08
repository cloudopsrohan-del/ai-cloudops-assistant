# Architecture

```mermaid
flowchart TB
    CW[CloudWatch Alarm] -- SNS --> WH
    AM[Prometheus / Grafana\nAlertmanager] -- webhook --> WH

    subgraph Service["AI CloudOps Assistant (Flask service)"]
        WH[/POST /alerts/cloudwatch\nPOST /alerts/alertmanager/]
        Parse[Alert Parsers\nnormalize CloudWatch + Alertmanager\ninto one plain-text summary]
        Prompt[Prompt Builder\nengineered for: root cause +\nconfidence + ranked remediation]
        LLM[LLM Client\nClaude API today\nBedrock-ready for production]
        Notify[Notifier\nSlack / Telegram / Console]

        WH --> Parse --> Prompt --> LLM --> Notify
    end

    Notify -- formatted incident card --> Slack([Slack])
    Notify -- formatted incident card --> Telegram([Telegram])

    OnCall([On-call Engineer]) -. reads triage,\nacts in seconds not hours .-> Slack
    OnCall -.-> Telegram
```

## The 30-second-to-action loop this creates

**Before:** Alert fires → engineer wakes up → opens 3 different dashboards →
greps through logs across 2-3 services → forms a hypothesis → tries something →
repeats. Often 30-90 minutes before the *first* remediation attempt.

**After:** Alert fires → assistant has already: normalized it, reasoned about
the likely cause, ranked remediation options by leverage, and posted
copy-pasteable commands to Slack — **before the engineer has finished opening
their laptop**. The first remediation attempt can start in the time it takes
to read three sentences.

## Why this design (and not something flashier)

- **It augments, it doesn't replace** — the assistant proposes a hypothesis
  and ranked actions; a human still decides and executes. This is the
  difference between "a tool that makes on-call faster" (sellable, trustable)
  and "a tool that takes destructive actions on its own" (a liability nobody
  will deploy to production).
- **Provider-agnostic LLM layer** — `app/llm/client.py` exposes one
  `analyze_incident()` interface backed by either the Anthropic API directly
  (what this demo runs on) or Amazon Bedrock (the natural production home —
  no API key to rotate, traffic stays inside your AWS account, IAM-native
  auth). Swapping is a one-line env var change.
- **Source-agnostic alert ingestion** — `app/alerts/parsers.py` normalizes
  wildly different JSON dialects (CloudWatch-via-SNS vs. Alertmanager) into
  one plain-text summary before it ever reaches the prompt. Adding Datadog,
  PagerDuty, or Grafana-native alerts means writing one new parser function —
  nothing else changes.
- **Engineered prompt, not a generic "summarize this" call** — the prompt in
  `app/llm/prompts.py` explicitly asks for a structured, ranked, command-level
  response and explicitly forbids the kind of hedging/padding that makes raw
  LLM output useless at 3 AM. See [docs/example-output/](../docs/example-output)
  for real, unedited responses this produced.
