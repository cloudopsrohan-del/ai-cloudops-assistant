"""
AI CloudOps Assistant — webhook service.

Receives raw alerts from CloudWatch (via SNS) or Prometheus Alertmanager,
normalizes them, asks Claude for a root-cause hypothesis + remediation
steps, and pushes the result to Slack/Telegram (or the console, by default).

Run locally:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=...      # or set via .env, see docs/runbook.md
    python app/main.py

Then fire a sample alert at it:
    ./scripts/fire-alert.sh sample-alerts/cloudwatch-high-cpu.json cloudwatch
"""

import logging
import os
import time

from dotenv import load_dotenv
from flask import Flask, jsonify, request

load_dotenv()  # picks up .env for local development — see docs/runbook.md

from app.alerts.parsers import parse_alert
from app.llm.client import build_llm_client
from app.llm.prompts import build_incident_prompt
from app.notifiers.notifiers import build_notifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("ai-cloudops-assistant")

app = Flask(__name__)

# Built once at startup — both the LLM client and notifier read their config
# (API keys, webhook URLs, provider choice) from the environment exactly once.
_llm_client = None
_notifier = None


def _get_llm_client():
    global _llm_client
    if _llm_client is None:
        _llm_client = build_llm_client()
    return _llm_client


def _get_notifier():
    global _notifier
    if _notifier is None:
        _notifier = build_notifier()
    return _notifier


@app.get("/health")
def health():
    return jsonify(status="healthy", service="ai-cloudops-assistant")


def _handle_alert(source: str):
    payload = request.get_json(force=True, silent=False)
    started = time.monotonic()

    log.info("Received %s alert", source)
    alert_summary = parse_alert(source, payload)

    log.info("Sending alert summary to LLM for analysis...")
    prompt = build_incident_prompt(alert_summary)
    analysis = _get_llm_client().analyze_incident(prompt)

    elapsed = time.monotonic() - started
    log.info("Analysis complete in %.1fs — dispatching notification", elapsed)

    title = f"Incident detected ({source})"
    _get_notifier().send(title=title, analysis=analysis, alert_summary=alert_summary)

    return jsonify(
        status="analyzed",
        source=source,
        elapsed_seconds=round(elapsed, 1),
        alert_summary=alert_summary,
        analysis=analysis,
    )


@app.post("/alerts/cloudwatch")
def cloudwatch_alert():
    return _handle_alert("cloudwatch")


@app.post("/alerts/alertmanager")
def alertmanager_alert():
    return _handle_alert("alertmanager")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)
