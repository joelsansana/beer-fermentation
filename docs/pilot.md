# Fermentation monitoring: a pilot on one production line

**Decision for the shift team:** When a batch falls behind, do we need to review the process now? **Separate decision for quality:** At the approved endpoint, do the measured assays warrant a quality investigation? The demo answers the first with an early deviation screen and the second with measured values. It cannot predict release, diagnose a cause, or assign a sensory outcome.

## Agree on the workflow with the plant

| Ask | Start with |
| --- | --- |
| When can someone act? | Ask the shift lead when a warning would still be useful, what they can check during the shift, and who should take the handover. Agree on a review action, not an automatic setpoint change. |
| What counts as a comparable batch? | Align to a verified start event, such as yeast pitch. Use recipe, product, vessel, and process phase to select a comparable group. Agree exclusion rules before reviewing candidate batches (e.g. aborted runs, bad instruments, changed recipe). |
| Which measurements arrive in time? | Join historian and batch records to lab results by batch and sample key. Keep sample and result-available timestamps separate. Confirm which tag measures or validly proxies fermentation progress; an extract proxy is not a direct sugar assay. Use tags such as temperature and cooling state to investigate deviations, not to assume a cause. |
| What is the endpoint? | Have QA specify the comparison window, assay and units. For an ethanol-yield claim, verify the mass basis and start/finish measurements. Keep the final ABV and sensory decisions in the existing QA procedure. |

## Walk through the example with an operator

1. Overlay a running batch on a reference built from six invented, comparable runs. The shaded band is the pointwise minimum and maximum, not a statistical control limit. All samples in the main example are available at their scheduled checkpoints.
2. At 48 hours, pause the replay. Both batches are more than 4 g/L below the lower edge at the 24-hour and 48-hour checkpoints. Recording two consecutive deviations avoids flagging a single low reading. The replay uses only readings available by their checkpoints. A missing or late reading breaks the sequence, rather than producing a backdated alert. In a plant, prolonged data gaps need their own data-quality notification.
3. Unpause to 168 hours. The slow batch satisfies both illustrative screens: at least 72 g/L sugar consumed and apparent yield of at least 0.40 g ethanol/g sugar consumed. The other batch misses both. A late assay leaves the decision pending until it is available. The comparison assumes unchanged volume; on site, use a verified mass balance. A higher diacetyl reading warrants follow-up, not a conclusion about taste.

## Validate before enabling notifications

- **Replay.** Build and tune the reference using earlier accepted batches only. Freeze the start event, cohort and rule, then replay later batches in timestamp order using only measurements available at each decision time. Keep batches intact across splits; hold out entire campaigns where campaigns share operating conditions. Report the scope of any recipe, vessel, or site not represented.
- **Measure usefulness.** Report review alerts per 100 eligible batches, how many confirmed endpoint shortfalls were flagged early, and time from alert to a usable intervention window or endpoint confirmation. Track missing data separately. Stratify by recipe or vessel when there is enough support, and show counts alongside rates. Agree acceptable miss and alert rates with QA and the shift lead before evaluation. The eight invented runs illustrate the workflow; they cannot estimate these rates.
- **Shadow at one line.** Route trial notifications to an engineer. Review a small set of flagged and unflagged runs with operators and QA, log the reason for each alert and any action, and adjust on training data before another held-out check. Avoid claims of savings from flags alone.
- **Hand over and reuse.** Give the shift team a batch overlay, a short review checklist and a named escalation contact. Ask an operator to explain one delayed batch and one shortfall in their own words. Package the calculation separately from the site's tag and unit mapping. At the next site, recheck phase definitions, calibration, lab lag and reference ranges before enabling the same workflow.

TrendMiner describes comparing live fermentation against golden curves as a use case for alcoholic beverages.[1] This repository is a stand-alone Python example of a reference comparison and review workflow. It was not built in TrendMiner or connected to an operating brewery.

## Sources

[1] https://www.trendminer.com/industries/food-and-beverages-segments/alcoholic-beverage — TrendMiner: Industrial analytics for alcoholic beverage production
