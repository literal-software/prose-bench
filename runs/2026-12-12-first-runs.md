# First runs, 12 December 2026

Three systems were run on tasks from the first public set, which had
147 tasks. The public set has since grown, and the task ids are
different.

The samples are small: 3 tasks per track for the control, and 6 tasks
per track for each of the other two systems. The results confirm that
the runner works, but they are too small to compare systems.

The detector is Pangram 4.1, applied to the first 250 words of each
output. The judge is `claude-opus-5-5`. An output passes if the detector
share is 0.1 or less and the fidelity mark is 4 or 5.

These results are from the second run of each system. The task prompts
and the judge prompts were reworded between the two runs. The two runs
are compared in the last section.

## Human control

For this system, the human reference is used as the output.

| Track | Tasks | Score | Pass | Detector | Fooled | Fidelity | New text |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Compose | 3 | 0.990 | 1.000 | 0.000 | 0.000 | 4.667 | 0.990 |
| Develop | 3 | 0.507 | 1.000 | 0.000 | 0.333 | 5.000 | 0.507 |
| Edit | 3 | 0.000 | 0.000 | 0.000 | 0.667 | 2.000 | 1.000 |
| Continue | 3 | 1.000 | 1.000 | 0.000 | 0.667 | 5.000 | 1.000 |
| Overall | 12 | 0.624 | 0.750 | 0.000 | 0.417 | 4.167 | 0.874 |

All 12 human texts got a detector share of 0.000. The judge was fooled
5 times in 12, which is near the best possible rate of 0.5.

The control fails the fidelity check on the Edit track because of the
task design. The Edit reference is the passage that follows the
input passage, so it is not an edit of anything. The control is a valid
test of the detector and the judge, but not of fidelity on the Edit
track.

## Bare model: `claude-opus-5-5`

The model was given one short instruction for each task, with no other
prompt.

| Track | Tasks | Score | Pass | Detector | Fooled | Fidelity | New text |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Compose | 6 | 0.319 | 0.333 | 0.580 | 0.000 | 4.833 | 0.979 |
| Develop | 6 | 0.269 | 0.500 | 0.119 | 0.000 | 4.833 | 0.567 |
| Edit | 6 | 0.201 | 0.833 | 0.032 | 0.333 | 4.833 | 0.256 |
| Continue | 6 | 0.000 | 0.000 | 1.000 | 0.000 | 5.000 | 1.000 |
| Overall | 24 | 0.197 | 0.417 | 0.433 | 0.083 | 4.875 | 0.701 |

## Product prompts: `claude-opus-5-5`

The same tasks were done with the platform's draft, edit and continue
prompts. The adapter is
`scripts/ai-tells-eval/bench-adapter.ts` in the platform repository.

| Track | Tasks | Score | Pass | Detector | Fooled | Fidelity | New text |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Compose | 6 | 0.163 | 0.167 | 0.426 | 0.000 | 4.333 | 0.981 |
| Develop | 6 | 0.271 | 0.500 | 0.051 | 0.000 | 4.667 | 0.515 |
| Edit | 6 | 0.326 | 0.833 | 0.067 | 0.167 | 4.333 | 0.414 |
| Continue | 6 | 0.000 | 0.000 | 0.731 | 0.000 | 4.333 | 0.949 |
| Overall | 24 | 0.190 | 0.375 | 0.319 | 0.042 | 4.417 | 0.715 |

## Findings

- **Composed text is detected as generated.** Compose and Continue
  outputs are almost all new text, and most of them were classified as
  generated for both systems.
- **Text that reuses the author's sentences passes.** Develop and
  Edit outputs passed 16 times in 24. They contain much less new text.
- **The judge is more accurate than the detector.** The model's text
  was identified by the judge in 45 of 48 comparisons. For the human
  control, the judge was correct in 7 of 12. No Develop output fooled the judge,
  although half of the Develop outputs passed.
- **The sample is too small to compare the two systems.** With 6 tasks
  for each track, one task changes a pass rate by 0.167.

## Cost

| Run | Model | Detector |
| --- | --- | --- |
| Human control | $0.28 | $0.00 (all 12 texts were in the cache) |
| Bare model | $1.22 | $2.72 |
| Product prompts | $2.44 | $2.58 |

## Comparison of the two runs

The first run used the first wording of the prompts. The tasks, the
models and the sample sizes were the same. This table gives the
overall values of each run.

| System | Run | Score | Pass | Detector | Fooled | Fidelity |
| --- | --- | --- | --- | --- | --- | --- |
| Human control | First | 0.624 | 0.750 | 0.000 | 0.417 | 4.167 |
| Human control | Second | 0.624 | 0.750 | 0.000 | 0.417 | 4.167 |
| Bare model | First | 0.201 | 0.458 | 0.453 | 0.083 | 4.750 |
| Bare model | Second | 0.197 | 0.417 | 0.433 | 0.083 | 4.875 |
| Product prompts | First | 0.162 | 0.375 | 0.377 | 0.042 | 4.292 |
| Product prompts | Second | 0.190 | 0.375 | 0.319 | 0.042 | 4.417 |

The control values were the same in the two runs. The overall values
of the two systems changed by 0.06 or less, and the fidelity mark
changed by 0.125 or less. The values of one track changed more. For
example, the Develop pass rate of the bare model changed from 0.833 to
0.500. With 6 tasks for each track, it is not possible to tell whether a
change comes from the wording or from the variation between model
replies.
