# Example: Kubernetes pod crash-loop alert → AI triage

**Input alert** (`sample-alerts/alertmanager-pod-crashloop.json`):
> 2 pods of `payment-webhook-handler` in namespace `payments` restarting
> ~30 times in 50 minutes, last termination reason `OOMKilled (exit code 137)`

**AI-generated triage (live output, Claude Sonnet 4.5, ~10 seconds):**

```
LIKELY ROOT CAUSE:
The payment-webhook-handler containers are hitting their memory limit and
being OOMKilled. This is affecting multiple pods in the same deployment,
suggesting either a memory leak was introduced in a recent deployment, a
sudden change in webhook payload size/volume, or the memory limits are set
too low for current traffic patterns.

CONFIDENCE: High — memory metrics showing actual usage vs limits and recent
deployment history will confirm

IMMEDIATE ACTIONS (in priority order):
1. Check current memory limits and usage:
   kubectl describe pod -n payments payment-webhook-handler-7d8f9c6b5-x2k9p \
     | grep -A 10 "Limits:\|Requests:\|Last State:"
   kubectl top pods -n payments -l app=payment-webhook-handler

2. Increase memory limits immediately to stop the crash loop:
   kubectl set resources deployment/payment-webhook-handler -n payments \
     --limits=memory=2Gi
   (adjust based on current limit seen in step 1 — double it as starting point)

3. Check when this deployment was last updated and roll back if recent:
   kubectl rollout history deployment/payment-webhook-handler -n payments
   kubectl rollout undo deployment/payment-webhook-handler -n payments

IF THAT DOESN'T RESOLVE IT:
Check if there's a traffic spike or webhook payload change causing legitimate
memory growth:
   kubectl logs -n payments payment-webhook-handler-7d8f9c6b5-x2k9p --previous | tail -100
...then query your webhook source metrics for volume/payload size changes in
the last hour.
```

**What this demonstrates:** the model correctly inferred OOMKilled → memory
pressure (not a generic "pod is crashing"), gave three *meaningfully different*
remediation angles (raise limits / rollback / inspect logs) ranked by how fast
they stop the bleeding, and referenced the actual pod and namespace names from
the alert payload — exactly what an on-call engineer needs in the first
30 seconds of being paged.
