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

The public set has 472 tasks from 5 sources. 310 tasks are by a named
author, with 184 authors in total, and 162 tasks have no author data.
The text of 196 tasks is in the repository. The other 276 are stored
as hashes and need a local build.

| Source | Compose | Develop | Edit | Continue | Total | Text in the repository |
| --- | --- | --- | --- | --- | --- | --- |
| Reuters 50-50 | 44 | 44 | 12 | 12 | 112 | Yes |
| Project Gutenberg | 35 | 34 | 8 | 7 | 84 | Yes |
| Blog Authorship Corpus | 41 | 41 | 16 | 16 | 114 | No |
| RAID, human rows | 0 | 0 | 62 | 62 | 124 | No |
| ai-tech-articles | 0 | 0 | 19 | 19 | 38 | No |
| Total | 120 | 119 | 117 | 116 | 472 | 196 |

| Genre | Tasks |
| --- | --- |
| News | 144 |
| Blog | 114 |
| Review | 62 |
| Essay | 52 |
| Article | 38 |
| Fiction | 32 |
| Summary | 30 |

| Track | Mean input words | Mean reference words | Reference range |
| --- | --- | --- | --- |
| Compose | 1,501 | 413 | 259 to 463 |
| Develop | 1,560 | 419 | 298 to 458 |
| Edit | 236 | 226 | 148 to 254 |
| Continue | 189 | 231 | 154 to 252 |

The Edit tasks are split across three operations: 41 tighten, 39
clarify and 37 expand.

An author can have more than one Compose or Develop task, each built
from different pieces. No author has both a Compose or Develop task
and an Edit or Continue task, and no document is used in two tasks.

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

1. Clone the repository.

   ```bash
   git clone https://github.com/literal-software/prose-bench
   ```

2. Set the API keys. `PANGRAM_API_KEY` is used for the detector, and
   `ANTHROPIC_API_KEY` for the judge. Both can also go in a dotenv file
   named by `ENV_FILE`.

3. Write an adapter for the model or agent under test. An adapter is
   any command that reads one task as JSON on stdin and prints the
   text for that task on stdout. Start from
   [examples/adapter.py](examples/adapter.py).

4. Run the benchmark on a sample of 5 tasks per track.

   ```bash
   python -m bench.run --system "cmd:python -m examples.adapter" \
     --per-track 5 --label mine
   ```

5. Read the results. A table of scores per track is printed, and the
   output and scores of every task are saved in `results/mine.json`.

Omit `--per-track` to run every task.

### Task format

Each task passed to the adapter has an `id`, a `track`, a `genre` and
an `input`. The fields of `input` depend on the track:

| Track | Fields of `input` |
| --- | --- |
| Compose | `samples` (three pieces), `brief`, `target_words` |
| Develop | `samples` (three pieces), `notes` (a list of sentences), `target_words` |
| Edit | `passage`, `operation` (`tighten`, `clarify` or `expand`) |
| Continue | `opening`, `target_words` |

The adapter prints either the text alone or a JSON object,
`{"text": "...", "usd": 0.01}`. The `usd` value is the cost of the
call and is counted against `--max-usd`.

### Other systems

`--system` also takes two built-in values:

- `bare:<model>`: each task is sent to an Anthropic model with one
  short instruction. Use it as the baseline for a harness built on
  that model.
- `human`: the reference is returned as the output. This is the
  control.

```bash
python -m bench.run --system bare:claude-opus-5-5 --label opus
```

### Cost

Each run costs money, capped by `--max-usd` for the model API and
`--max-detector-usd` for Pangram. Both default to $5. Pangram charges
$0.05 per 100 words. To keep that low, only the first 250 words of an
output are sent, and results are cached in `data/cache/` so no text is
sent twice.

Without a local build, only the tasks in `tasks.jsonl` are available.

## Repository layout

- `bench/`: the runner and the scoring code.
- `build/`: the code that builds the task sets from the source
  corpora. The source data is not read anywhere else. See
  [build/README.md](build/README.md).
- `tasks/public/`: the public task set. `tasks.jsonl` holds the tasks
  whose text can be redistributed, and `refs.jsonl` holds a hash for
  each of the others.
- `examples/`: an example adapter.
- `runs/`: the reports of completed runs.
- `data/`: the downloaded corpora, the full task sets and the Pangram
  cache. This directory is not in the repository.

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
