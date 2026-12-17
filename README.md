# Speculative decoding on a single RTX 4090

Does a draft model improve request-level throughput, and do the answers change? In this local experiment, **DFlash 2 raised the median completion rate by 44.8%**. A second run showed a 43.7% gain. Both runs were faster than baseline on every matched request, but not every response matched the baseline text.

![Median completion tokens per second: no draft 93.5, DFlash 2 135.4, repeat 134.4](throughput.svg)

## What changed in the answers?

| Compared with no draft | Faster requests | Text matches: normal stop | Text matches: hit token cap |
| --- | ---: | ---: | ---: |
| DFlash 2 | 12/12 | 6/6 | 4/6 |
| DFlash 2 repeat | 12/12 | 6/6 | 4/6 |

Both mismatches were repetitions of the same prompt (`p3-r1` and `p3-r2`). The two draft runs agreed with each other on all 12 responses. A token limit can leave an answer incomplete. These comparisons establish exact text agreement, not correctness, and do not establish why the answers differed.

**Decision:** Keep speculative decoding as a candidate for further testing. Before relying on it for this workload, rerun the affected prompt with a higher cap in both configurations, compare against repeated baseline runs and score completed answers against a task-specific rubric.

## Replay the analysis

Python 3.10+ with the standard library. No GPU, network, model download or API key required.

```sh
python3 -B lab.py
python3 -B -m unittest -v
```

The CLI analyzes historical measurements, not a new inference run. `measurements.json` contains case ID, run, rate, finish reason and a case-local integer identifying equal responses. Labels have no meaning across cases. Prompts, answers and original logs are excluded. The tests check the reported results and the exact cases that differed.

## Method and limits

- Six prompts in a fixed order, repeated twice per run, one request at a time. One warm-up excluded per run. Pairing assumes the same prompt order across runs.
- Same logged target model identifier, 64K configured context window (not prompt length), temperature zero, low reasoning effort, 512 completion-token cap.
- Rate = completion tokens divided by elapsed request seconds, including prompt processing. Recorded rates and medians are rounded to one decimal. Gain = 100 × (run median / baseline median − 1), using displayed medians.
- A single baseline and a small, repeated prompt set cannot establish a general speedup. This does not measure concurrent serving capacity, time to first token or isolated decoding speed. Private inputs and model configuration are not distributed; only the analysis is reproducible from this package.

## Collect a separate workload

Supply an adapter `call(prompt)` returning `(completion_tokens, wall_seconds, finish, answer)` with `finish` equal to `stop` or `length`. Run `measure(call, prompts)` for each configuration using the same ordered list. Keep the returned records private: they contain answers. Pass the records together to `anonymize` under `baseline`, `draft` and optionally `repeat`, then pass the sanitized rows to `compare`. Use nonidentifying case IDs. Review any export before sharing.

Independent project · AI-assisted development and documentation.
