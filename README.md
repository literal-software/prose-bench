# prose-bench

prose-bench tests whether a model can write new text for an author that
reads as the author's own.

Text written freely by a model is usually flagged by a detector as
generated. Text copied from the author passes the detector but contains
nothing new. A high score requires text that is new and reads as human.

## Tasks

Each task has two parts: an input and a reference. Both are written by
the same author. The system is only shown the input, and never shown
the reference.

There are four tracks:

| Track | Input | Task |
| --- | --- | --- |
| Compose | Three pieces by the author, and a brief | Write a new piece from the brief |
| Develop | Three pieces by the author, and half the sentences of a fourth | Write the full fourth piece |
| Edit | A passage and an operation | Tighten, clarify or expand the passage |
| Continue | The start of a piece | Write what comes next |

Compose and Develop tasks are built only from sources that name their
authors, because each task needs several pieces by one person. Edit and
Continue tasks are built from every source. Each source is listed in
[SOURCES.md](SOURCES.md) with its licence and citation.

## Dataset size

The public set has 147 tasks from 5 sources. 95 tasks are by a named
author, with 92 authors in total, and 52 tasks have no author data.
The text of 59 tasks is in the repository. The other 88 are stored as
hashes and need a local build.

| Source | Compose | Develop | Edit | Continue | Total | Text in the repository |
| --- | --- | --- | --- | --- | --- | --- |
| Reuters 50-50 | 14 | 14 | 4 | 4 | 36 | Yes |
| Project Gutenberg | 9 | 9 | 5 | 0 | 23 | Yes |
| Blog Authorship Corpus | 13 | 13 | 5 | 5 | 36 | No |
| RAID, human rows | 0 | 0 | 20 | 20 | 40 | No |
| ai-tech-articles | 0 | 0 | 6 | 6 | 12 | No |
| Total | 36 | 36 | 40 | 35 | 147 | 59 |

| Genre | Tasks |
| --- | --- |
| News | 49 |
| Blog | 36 |
| Essay | 15 |
| Review | 15 |
| Article | 12 |
| Summary | 12 |
| Fiction | 8 |

| Track | Mean input words | Mean reference words | Reference range |
| --- | --- | --- | --- |
| Compose | 1,536 | 413 | 301 to 450 |
| Develop | 1,543 | 420 | 305 to 452 |
| Edit | 237 | 223 | 153 to 254 |
| Continue | 186 | 228 | 162 to 256 |

The Edit tasks are split across three operations: 15 tighten, 13
clarify and 12 expand.

## Scoring system

Four values are measured for each output:

- **Detector.** The fraction of the output that Pangram classifies as
  generated.
- **Fidelity.** A mark from 1 to 5, given by a judge model, for how
  fully the output does the task.
- **New text.** The fraction of the output that is not copied from the
  input. A word counts as copied if it is part of a run of four or
  more words taken from the input.
- **Discrimination.** A judge model is shown the output and the
  reference, unlabelled, and asked which one a model wrote. The output
  has fooled the judge if the reference is picked. A perfect imitation
  is picked half of the time, so the best possible fooled rate is 0.5.

An output passes if Pangram classifies 10% or less of it as generated
and its fidelity mark is 4 or 5.

The score of a passing output is its new-text value, and the score of
a failing output is zero. A system's score is the mean over its tasks.

Discrimination is reported but not factored into the score.

## Usage

Python 3.11 is required. No other packages are needed.

```bash
python -m bench.run --system bare:claude-opus-5-5 --label opus
```

```bash
python -m bench.run --system human --per-track 6 --label control
```

`--system` names what to test:

- `bare:<model>`: each task is sent to the model with one short
  instruction.
- `human`: the reference is returned as the output. This is the
  control.
- `cmd:<command>`: the command is run once for each task. The task is
  passed as JSON on stdin, and the output text is read from stdout.
  Use it to test a writing harness against the bare model.

Set `ANTHROPIC_API_KEY` for a bare model and the judge, and
`PANGRAM_API_KEY` for the detector. Both can also go in a dotenv file
named by `ENV_FILE`.

Each run costs money, capped by `--max-usd` for the model API and
`--max-detector-usd` for Pangram. Pangram charges $0.05 per 100 words.
To keep that low, only the first 250 words of an output are sent, and
results are cached in `data/cache/` so no text is sent twice.

## Repository layout

- `bench/`: the runner and the scoring code.
- `build/`: the code that builds the task sets from the source
  corpora. The source data is not read anywhere else. See
  [build/README.md](build/README.md).
- `tasks/public/`: the public task set. `tasks.jsonl` holds the tasks
  whose text can be redistributed, and `refs.jsonl` holds a hash for
  each of the others.
- `runs/`: the reports of completed runs.
- `data/`: the downloaded corpora, the full task sets and the Pangram
  cache. This directory is not in the repository.

Without a local build, only the tasks in `tasks.jsonl` are available.

## Status

This is version 0. There is no private set.

The first runs confirm that the runner works, but they are too small
to compare systems. See
[runs/2026-12-12-first-runs.md](runs/2026-12-12-first-runs.md).

## Development

```bash
make lint
```

This covers linting, formatting, file headers, types and markdown.
