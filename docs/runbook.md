# Setup & Operations Runbook

## 1. Run it locally (the demo this README is built around)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Put your Anthropic key in a local .env (gitignored, never committed):
echo "ANTHROPIC_API_KEY=sk-ant-..." > .env

PYTHONPATH=. python3 app/main.py
```

In a second terminal, fire a sample alert at it and watch a real,
live AI triage come back:

```bash
./scripts/fire-alert.sh sample-alerts/cloudwatch-high-cpu.json cloudwatch
./scripts/fire-alert.sh sample-alerts/alertmanager-pod-crashloop.json alertmanager
./scripts/fire-alert.sh sample-alerts/cloudwatch-rds-connections.json cloudwatch
./scripts/fire-alert.sh sample-alerts/alertmanager-disk-pressure.json alertmanager
```

By default, results print to the console (`NOTIFY_CHANNEL` unset →
`ConsoleNotifier`) — zero setup needed to see exactly what on-call
would receive. See [docs/example-output/](example-output) for real
transcripts from this exact flow.

## 2. Wire it up to Slack or Telegram

**Slack:**
```bash
export NOTIFY_CHANNEL=slack
export SLACK_WEBHOOK_URL=https://hooks.slack.com/services/T000/B000/XXXX
```
Create the webhook at https://api.slack.com/apps → "Incoming Webhooks".

**Telegram:**
```bash
export NOTIFY_CHANNEL=telegram
export TELEGRAM_BOT_TOKEN=123456:ABC-your-bot-token
export TELEGRAM_CHAT_ID=-1001234567890
```
Create a bot via [@BotFather](https://t.me/BotFather), add it to the target
chat/channel, and grab the chat ID via `getUpdates` on the Bot API.

## 3. Connect real alert sources

**Prometheus Alertmanager** — add a webhook receiver pointing at the
service's public URL:
```yaml
receivers:
  - name: ai-cloudops-assistant
    webhook_configs:
      - url: https://<your-deployment>/alerts/alertmanager
        send_resolved: false
```

**CloudWatch (via SNS)** — subscribe the service's URL as an HTTPS
endpoint on the SNS topic your alarms publish to:
```bash
aws sns subscribe \
  --topic-arn arn:aws:sns:ap-south-1:<account-id>:prod-cloudwatch-alarms \
  --protocol https \
  --notification-endpoint https://<your-deployment>/alerts/cloudwatch
```
(SNS will send a subscription-confirmation request first — most
production deployments add a small handler for `Type: SubscriptionConfirmation`;
omitted here to keep the demo focused on the analysis pipeline itself.)

## 4. Moving to production: switch to Bedrock

No code changes — just configuration and IAM:

```bash
export LLM_PROVIDER=bedrock
export AWS_REGION=ap-south-1
export BEDROCK_MODEL_ID=anthropic.claude-sonnet-4-5-20250929-v1:0
```

Run the service as a Lambda (behind API Gateway or an SNS subscription)
or an ECS task with an IAM role granting `bedrock:InvokeModel` /
`bedrock:Converse` on the chosen model. This removes the API-key
management entirely — auth is whatever role the compute already runs
under, and traffic never leaves your AWS account.

> First-time Bedrock usage requires requesting model access in the
> Bedrock console (Settings → Model access) — this can take anywhere
> from minutes to a day or two for approval, which is why this repo's
> live demo runs on the Anthropic API directly (instant, same model
> family, same prompt, same output quality).

## 5. Extending it

| Want to add... | Touch only... |
|---|---|
| A new alert source (Datadog, PagerDuty, Grafana-native) | One function in `app/alerts/parsers.py` returning a summary string, plus one route in `app/main.py` |
| A new notification channel (Teams, email, PagerDuty) | One class in `app/notifiers/notifiers.py` implementing `send()` |
| A different/cheaper/faster model | One env var (`LLM_PROVIDER`, model ID) — no code changes |
| Richer context (recent logs, deploy history, runbook links) | Extend the alert summary in the parser before it reaches `build_incident_prompt()` — the more relevant context the model sees, the sharper its hypothesis |
