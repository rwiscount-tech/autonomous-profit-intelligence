# Executive demonstration

Use the fictional Meridian Retail Group dataset and [start the application locally](local-development.md). Select **Deterministic Investigation Demo** throughout the standard walkthrough. It runs the real analytical tools using a programmed policy and needs no external model. **Live AI Investigation** uses the configured model to select tools. Use it only with authorization for the scoped synthetic evidence to be sent to the provider.

## 60–90 seconds

Have one completed margin investigation and one verified opportunity ready so the presentation can continue if a new run takes longer than expected.

1. Open **Executive Overview**. Compare the sales and contribution changes. Open **Inspect the reconciled calculations** beneath the bridge. Gross COGS is an observed driver that warrants investigation.
2. Select **Investigate margin decline**. Leave the dates blank for the seeded enterprise scope, select **Deterministic Investigation Demo**, and choose **Start investigation**. Watch persisted analytical activity in the timeline. A completed report can also be reopened from **Investigation history**.
3. In the **Investigation report**, expand a supported **Promotion Discount** finding and inspect **Supporting evidence**. Expand a separate legitimate fulfillment or promotion finding and inspect **Contradictory evidence** to show how legitimate spending is distinguished.
4. Choose **Verify this candidate → Verify candidate → Inspect verified opportunity**. Compare the candidate and reconstructed classifications and amounts. Explain that this amount is an observation and that a corrective action requires a separate scenario and approval.

## Extended scenario and approval

1. In a verified **Promotion Discount** opportunity, open **Model a corrective action**. Use **base**, a 0.25 eliminable proportion, a six-month horizon, a $75 implementation cost, and $25 additional costs. Acknowledge the fixed-volume basis.
2. For a deliberately adverse example, use $9,000 as the assumed demand contribution loss on a promotion opportunity with under $36,400 in observed policy variance. These are illustrative assumptions. On the recorded Phase 6 opportunity with $13,707.54 in variance, the calculation produced $3,426.89 gross improvement and **−$5,673.11** net improvement. The simulation would record the scenario without causing an actual financial effect. [Recorded workflow](phase-6-validation.md)
3. Choose **Create remediation proposal → Open remediation proposal**. Provide a reason, select **Submit for approval**, then enter an approval reason and select **Approve proposal → Confirm local approval**.
4. Choose **Simulate approved proposal → Confirm simulation**. Review the approval history and simulated outcome, then reload to show that they persist. For an opportunity already simulated, open its existing proposal history because execution is idempotent.
