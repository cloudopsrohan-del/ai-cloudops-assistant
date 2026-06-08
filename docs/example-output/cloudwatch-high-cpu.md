# Example: CloudWatch "high CPU" alarm → AI triage

**Input alert** (`sample-alerts/cloudwatch-high-cpu.json`):
> ALARM: checkout-api EC2 fleet average CPU at 94.2% (threshold: 85%) for 3 consecutive 5-minute periods, AutoScalingGroup `checkout-api-asg-prod`, ap-south-1

**AI-generated triage (live output, Claude Sonnet 4.5, ~11 seconds):**

```
LIKELY ROOT CAUSE:
The checkout-api AutoScaling Group is not scaling out despite sustained high CPU
(88-94% over 15 minutes), indicating either the ASG has hit its maximum instance
count, scaling policies are misconfigured/disabled, or there's an underlying
capacity issue preventing new instances from launching in ap-south-1.

CONFIDENCE: Medium — check current instance count against ASG max capacity and
recent scaling activity

IMMEDIATE ACTIONS (in priority order):
1. Check ASG capacity and scaling status:
   aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names \
     checkout-api-asg-prod --region ap-south-1 \
     | jq '.AutoScalingGroups[0] | {DesiredCapacity, MinSize, MaxSize, Instances: .Instances | length}'

2. Force scale-out immediately if below max:
   aws autoscaling set-desired-capacity --auto-scaling-group-name \
     checkout-api-asg-prod --desired-capacity <current+2> --region ap-south-1

3. Check for instance launch failures or capacity issues:
   aws autoscaling describe-scaling-activities --auto-scaling-group-name \
     checkout-api-asg-prod --max-records 10 --region ap-south-1 \
     | jq '.Activities[] | {Time: .StartTime, Status: .StatusCode, Cause: .Cause}'

IF THAT DOESN'T RESOLVE IT:
If ASG is already at max capacity or scaling successfully but CPU remains high,
there's likely a sudden traffic spike or a code/query regression causing
inefficient processing. Check CloudWatch metrics for request rate anomalies and
recent deployments:
   aws deploy list-deployments --application-name checkout-api \
     --create-time-range start=$(date -u -d '2 hours ago' +%s),end=$(date -u +%s) \
     --region ap-south-1
```

**What this demonstrates:** the model didn't just restate "CPU is high" — it
reasoned about *why* an autoscaled fleet would stay pegged (scaling not keeping
up), gave copy-pasteable AWS CLI commands referencing the *actual* resource
names from the alert, ranked them by leverage, and pre-loaded a second
hypothesis with its own investigation path.
