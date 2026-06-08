"""
Alert parsers.

Real monitoring stacks speak very different JSON dialects — a CloudWatch
alarm-via-SNS payload looks nothing like a Prometheus Alertmanager webhook.
The assistant shouldn't need a different brain for each; these parsers
normalize both into one plain-text "alert summary" that the prompt template
in app/llm/prompts.py can reason about consistently.

Add a new source (Datadog, PagerDuty, Grafana...) by writing one function
here that returns a summary string — nothing else in the pipeline changes.
"""

import json


def parse_cloudwatch_sns(payload: dict) -> str:
    """
    CloudWatch alarms delivered via SNS arrive as an SNS envelope whose
    `Message` field is itself a JSON string describing the alarm state change.
    """
    raw_message = payload.get("Message", "{}")
    alarm = json.loads(raw_message) if isinstance(raw_message, str) else raw_message

    trigger = alarm.get("Trigger", {})
    dimensions = ", ".join(
        f"{d.get('name')}={d.get('value')}" for d in trigger.get("Dimensions", [])
    )

    lines = [
        "Source: Amazon CloudWatch Alarm",
        f"Alarm name: {alarm.get('AlarmName', 'unknown')}",
        f"Description: {alarm.get('AlarmDescription', 'n/a')}",
        f"Region: {alarm.get('Region', 'unknown')}",
        f"New state: {alarm.get('NewStateValue', 'unknown')} "
        f"(was: {alarm.get('OldStateValue', 'unknown')})",
        f"Reason for state change: {alarm.get('NewStateReason', 'n/a')}",
        f"Metric: {trigger.get('Namespace', '')}/{trigger.get('MetricName', 'unknown')} "
        f"({trigger.get('Statistic', 'n/a')})",
        f"Threshold: {trigger.get('ComparisonOperator', '')} {trigger.get('Threshold', 'n/a')} "
        f"over {trigger.get('EvaluationPeriods', 'n/a')} period(s) "
        f"of {trigger.get('Period', 'n/a')}s",
    ]
    if dimensions:
        lines.append(f"Dimensions: {dimensions}")

    return "\n".join(lines)


def parse_alertmanager(payload: dict) -> str:
    """
    Prometheus Alertmanager webhook payloads contain a batch of alerts
    sharing common labels — typically all firing for the same root condition,
    occasionally a mix of `firing` and `resolved`.
    """
    common_labels = payload.get("commonLabels", {})
    alerts = payload.get("alerts", [])

    lines = [
        "Source: Prometheus Alertmanager",
        f"Status: {payload.get('status', 'unknown')}",
        f"Common labels: {_format_kv(common_labels)}",
        f"Number of alerts in this group: {len(alerts)}",
        "",
        "Individual alerts:",
    ]

    for i, alert in enumerate(alerts, start=1):
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})
        lines.append(
            f"  {i}. [{alert.get('status', 'unknown').upper()}] "
            f"{labels.get('alertname', 'unknown')} "
            f"on {labels.get('instance') or labels.get('pod') or labels.get('job', 'unknown')}"
        )
        if annotations.get("summary"):
            lines.append(f"     Summary: {annotations['summary']}")
        if annotations.get("description"):
            lines.append(f"     Description: {annotations['description']}")
        lines.append(f"     Severity: {labels.get('severity', 'unknown')}")
        lines.append(f"     Started: {alert.get('startsAt', 'unknown')}")

    return "\n".join(lines)


def _format_kv(d: dict) -> str:
    return ", ".join(f"{k}={v}" for k, v in d.items()) or "(none)"


PARSERS = {
    "cloudwatch": parse_cloudwatch_sns,
    "alertmanager": parse_alertmanager,
}


def parse_alert(source: str, payload: dict) -> str:
    try:
        parser = PARSERS[source]
    except KeyError:
        raise ValueError(f"Unknown alert source '{source}' — expected one of {list(PARSERS)}")
    return parser(payload)
