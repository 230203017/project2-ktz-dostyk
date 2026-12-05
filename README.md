# Where inbound cargo waits at Dostyk

Project 2 Task 2 · Kazakhstan Temir Zholy (KTZ) · Rail freight operations

**Decision:** Should KTZ and its terminal partners test reserving broad-gauge wagons before higher-risk container lots arrive from China?

CAREC measured a mean inbound rail border-crossing time of **61.0 hours at Dostyk in 2024**, down from 74.3 hours in 2023. The public sources describe long dwell and the need to coordinate transshipment, but do not provide the lot-level timestamps needed to isolate today's constraint. This project uses a clearly labelled **simulation**, anchored to published figures, to plan what to measure and test in the field.

[One-page memo](memo.pdf) · [One-page data note](data_note.pdf) · [Executed notebook](analysis.ipynb) · [Data dictionary](data_dictionary.csv) · [Sources](sources.csv)

## Problem and public evidence

Freight forwarders and shippers face unpredictable border dwell on the China-to-Kazakhstan rail route. This case covers fictional container lots arriving on 1,435 mm wagons and transferred to 1,520 mm wagons at Dostyk. KTZ station operations, terminal operators and wagon owners would need to coordinate a real intervention.

Three independent organizations establish the case:

1. **CAREC Institute** reports 61.0 hours for inbound rail at Dostyk in 2024 versus 74.3 in 2023. Its earlier monitoring identifies wagon shortage as a delay mechanism. [2024 results, slide 9](https://carecprogram.org/uploads/25th-CCC-S2a-CI-CPMM-2026-Rev.pdf#page=9) · [2022 rail report](https://cpmm.carecprogram.org/2022-report/rail-transport/)
2. **KTZ** called for timely transshipment and faster reconstruction of the Dostyk freight terminal in January 2026. In 2025 it reported measures to reduce empty wagon running and reuse wagons for imports. [2026 operating priorities](https://www.railways.kz/ru/news2026/ktzh-podvelo-itogi-raboty-na-pogranichnoj-stancii-dostyk/) · [2025 wagon measures](https://railways.kz/ru/news/informaciya-o-rabote-prigranichnyh-stancij-dostyk-i-altynkol/)
3. **Atasu Group**, a terminal operator at Dostyk, explains the container transfer and describes circumstances in which border dwell can extend beyond a day. This is an operator's account, not a corridor average. [Atasu Group, September 2026](https://atasu.kz/en/blog/two-gauges-at-the-border-what-happens-to-a-container-at-dostyk-station)

The [station engineering file](https://hearings.ndbecology.gov.kz/Public/PubHearings/PublicHearingDetail?hearingId=24760) confirms the two gauges and the reception-to-transfer process. The 2024 CAREC mean includes freight beyond this container-only scenario. It is a scale reference, not a measured 2026 baseline or a service standard.

## Process and candidate bottleneck

```text
Arrival from China → intake and border checks
                   → WAIT for a receiving wagon and a transfer slot
                   → physical transfer onto the 1,520 mm wagon
                   → train formation, release and departure
```

The proposed bottleneck is **waiting after intake clearance and before transfer starts**. Four different prerequisites can hold this step: a compatible receiving wagon, a staffed crane slot, a shunting path or transfer track, and complete release information at the terminal handoff. In a real log, record each ready time and classify the main blocker as the prerequisite ready last; retain ties as unresolved. This avoids double-counting simultaneous waits.

Start with wagon readiness because CAREC documented this mechanism and KTZ has taken measures on wagon circulation. The simulation models wagon and crane readiness. The other two blockers and the effect on completed lots per shift need direct observation.

## Hypotheses and results

Both pairs were set before running the scenario. Tests are paired by arrival date, with one lot per condition each day. Two-sided paired t-tests use a family error rate of 5% across two tests: Bonferroni gives **α = 0.025 per test** and matching **97.5% confidence intervals**. Differences are first group minus second group.

| Test | H0 and H1 | Result in the simulation |
| --- | --- | --- |
| A Locate the queue | H0: mean queue time is equal under shortage risk and normal conditions with standard booking. H1: means differ; expect longer queues with shortage risk. | 32.24 vs 11.62 h; **+20.63 h**, CI [17.92, 23.33], 365 matched days, p = 9.58 × 10⁻⁴⁹. Reject H0 in this scenario. |
| B Test the proposed fix | H0: mean dwell is equal under prebooking and standard booking in shortage conditions. H1: means differ; expect shorter dwell with prebooking. | 61.78 vs 70.29 h; **−8.51 h**, CI [−12.48, −4.55], 364 matched days, p = 1.96 × 10⁻⁶. Reject H0 in this scenario. |

With standard booking under shortage risk, the modeled queue averages 32.24 h and accounts for 46% of dwell. Physical transfer averages 4.53 h. Across all valid shortage-risk rows, the share over the illustrative 72-hour threshold is 147/365 (40.3%) with standard booking versus 105/365 (28.8%) with prebooking. This descriptive comparison uses all eligible rows; the paired test uses complete day pairs.

The prebooking result depends on an assumed 30% reduction in wagon readiness time. **With that assumed effect set to zero and the seed held fixed, test B gives +0.73 h, p = 0.711; H0 is not rejected.** Simulation confidence intervals describe sampling variability within the model. They do not account for uncertainty in the assumptions or estimate a real KTZ effect. Even the modeled interval includes benefits below the proposed six-hour business threshold.

## Operating advice using the five focusing steps

1. **Identify.** Collect four weeks of current events: arrival, release for transfer, wagon ready, crane ready, shunting ready, transfer start/end and departure. Include open lots. Record queue length and throughput; find whether one prerequisite repeatedly limits completed lots per shift.
2. **Exploit.** If wagon readiness dominates, try confirmed wagon assignment before arrival in higher-risk windows using the existing fleet.
3. **Subordinate.** Align receiving tracks and crane schedules with confirmed wagon readiness. Compare prebooking with standard booking using randomized operating blocks and buffers to limit spillover. Analyze at block level and watch P90 dwell, throughput and waiting in the standard stream.
4. **Elevate.** Define a six-hour minimum useful mean dwell reduction and size the trial using real baseline variability. Scale or add capacity only if the field results support a useful improvement without moving delays elsewhere.
5. **Repeat.** If wagon readiness improves, check whether dispatch or another stage becomes the constraint.

## Data and cleaning

The files contain **1,476 raw rows and 1,460 clean rows, with 13 clean columns**. They describe four fictional lots per day during the full 2024 calendar year, balanced across shortage condition and booking policy. There are no real shippers, consignments or personal identifiers.

Cleaning removes 12 exact duplicate rows and 4 lots with missing or negative required stage durations. Dates, units, whitespace and category case are standardized. Twelve missing optional container counts stay blank. Nine plausible dwell times above 150 hours are retained. The queue is the maximum of concurrent wagon and crane readiness waits. Dwell is intake + queue + transfer + dispatch.

Source anchors and all simulation assumptions are documented in [data_note.pdf](data_note.pdf), [sources.csv](sources.csv) and the constants in [analysis.py](analysis.py). The old 4.5-hour transfer benchmark and 32.5-hour shortage-delay figure are illustrative calibration inputs, not estimates of current station performance.

## Reproduce

Run `python3 analysis.py` from this directory with Python 3.10 or newer; it uses only the standard library, regenerates the two CSVs and prints quality checks and test results. To explore the no-effect scenario without overwriting the delivered files, run `python3 analysis.py --root /tmp/dostyk-no-effect --reduction 0`.

Open `analysis.ipynb` in Jupyter and run all cells. It regenerates data in a temporary directory, checks the result against the delivered CSVs, and shows the tests and sensitivity figure. The saved notebook includes executed outputs for viewing on GitHub.

## Bias and limits

Only completed inbound container lots at Dostyk in 2024 are represented. Exports, other stations, open-ended departures, actual equipment schedules, partner differences, seasonality and changes after 2024 are missing. The balanced 50% shortage mix is a design choice, not an estimated prevalence. In a real dataset, omitting unfinished lots can hide the longest waits and overstate a policy's benefit. Prebooking can also divert wagons from the standard stream. Use this project to rehearse analysis and plan measurement; do not use it for SLA promises, investment forecasts or causal claims about KTZ.
