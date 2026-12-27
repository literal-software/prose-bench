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

There are five tracks:

| Track | Input | Task |
| --- | --- | --- |
| Compose | Three pieces by the author, and a brief | Write a new piece from the brief |
| Develop | Three pieces by the author, and half the sentences of a fourth | Write the full fourth piece |
| Longform | Three pieces by the author, and one in five sentences of a long fourth piece | Write the full fourth piece, 1,200 to 1,800 words |
| Edit | A passage and an operation | Tighten, clarify or expand the passage |
| Continue | The start of a piece | Write what comes next |

Compose, Develop and Longform tasks are built only from sources that
name their authors, because each task needs several pieces by one
person. Continue tasks are built from every source that has complete
texts.

Edit tasks are built from two sources that have the versions of a text.
The input is one version of a passage, and the reference is the next
version by the same author. The author did not receive an instruction,
so the reference is one possible edit and not the only correct one. In
an Expand task, the author can add facts that a system cannot know.

Each source is listed in [SOURCES.md](SOURCES.md) with its licence and
citation.

## Dataset size

The public set has 779 tasks from 11 sources. 631 tasks are by a named
author, with 453 authors in total, and 148 tasks have no author data.
The text of 600 tasks is in the repository. The other 179 are stored
as hashes and need a local build.

| Source | Compose | Develop | Longform | Edit | Continue | Total | Text in the repository |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Stack Exchange | 41 | 41 | 16 | 84 | 12 | 194 | Yes |
| Global Voices | 41 | 41 | 12 | 0 | 12 | 106 | Yes |
| Reuters 50-50 | 44 | 44 | 0 | 0 | 12 | 100 | Yes |
| Project Gutenberg | 35 | 34 | 0 | 0 | 7 | 76 | Yes |
| IteraTeR, arXiv part | 0 | 0 | 0 | 36 | 0 | 36 | Yes |
| PLOS | 6 | 5 | 6 | 0 | 16 | 33 | Yes |
| PERSUADE 2.0 | 0 | 0 | 0 | 0 | 31 | 31 | Yes |
| Python Enhancement Proposals | 6 | 6 | 6 | 0 | 6 | 24 | Yes |
| Blog Authorship Corpus | 41 | 41 | 0 | 0 | 16 | 98 | No |
| RAID, human rows | 0 | 0 | 0 | 0 | 62 | 62 | No |
| ai-tech-articles | 0 | 0 | 0 | 0 | 19 | 19 | No |
| Total | 214 | 212 | 40 | 120 | 193 | 779 | 600 |

| Genre | Tasks |
| --- | --- |
| News | 238 |
| Advice | 142 |
| Blog | 98 |
| How-to | 52 |
| Essay | 49 |
| Abstract | 36 |
| Academic | 33 |
| Student essay | 31 |
| Summary | 30 |
| Fiction | 27 |
| Technical | 24 |
| Article | 19 |

| Track | Mean input words | Mean reference words | Reference range |
| --- | --- | --- | --- |
| Compose | 1,398 | 402 | 253 to 450 |
| Develop | 1,530 | 409 | 250 to 450 |
| Longform | 1,634 | 1,483 | 1,214 to 1,800 |
| Edit | 193 | 203 | 101 to 396 |
| Continue | 187 | 232 | 154 to 250 |

The Edit tasks are split evenly across three operations, with 40 tasks
for each of tighten, clarify and expand.

An author can have more than one Compose or Develop task, each built
from different pieces. No author has both a task with sample pieces
(Compose, Develop or Longform) and an Edit or Continue task, and no
document is used in two tasks.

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

### Intervals

The score and the pass rate have a 95% interval, for each track and
overall. The interval is calculated with a bootstrap: the tasks are
resampled 2,000 times, and the middle 95% of the results is reported.
Tasks by one author are resampled together, because they are not
independent. The overall value is the mean of the tracks, so each
track has the same weight.

Use at least 20 tasks per track. With fewer tasks the interval is too
narrow. If every task has the same result, the interval has no width,
but the true value can still be different.

### Control and normalized score

The control is the human reference, scored as if it was the output of
a system. Its score is not 1 on every track. On Develop it is near
0.5, because half of the reference is given in the input.

The control's score on the same tasks is shown beside each score. The
normalized score is the system's score divided by the control's score.
It can be more than 1, because a system can write more new text than
the reference has. The overall normalized score is the mean of the
tracks. A track where the control scores zero is not included in it.

The Edit track has no control and no normalized score. Its reference
is the passage that follows the input, so it is not an edit of the
input and fails the fidelity check. With `--system human`, the Edit
score and the overall score are low for this reason.

The control values are stored in `bench/control/<set>.jsonl`, without
any text. An entry is used only for the same task content, judge model
and judge prompts.

### Second detector

With `--second-detector fakespot`, each output is also classified by an
[open model from Fakespot](https://huggingface.co/fakespot-ai/roberta-base-ai-text-detection-v1).
It runs on the local computer at no cost and gets the same excerpt as
Pangram. Two values
are reported: the share of the outputs that it flags, and the rate at
which the two detectors agree on pass or fail.

Only Pangram decides whether an output passes, because the second
detector is less accurate. It flags 11% of the 472 human references of
the public set, and 27% of those from RAID. Of 50 outputs of
`claude-opus-5-5` that Pangram fails, it flags 22. Of 46 that Pangram
passes, it flags 10. The two detectors agree on 60% of these outputs.

A large difference between the two detectors is a reason to read the
outputs. It does not show which detector is correct.

## Usage

Python 3.11 is required. The runner uses no other packages. Each
included adapter uses the official SDK of its API.

1. Clone the repository.

   ```bash
   git clone https://github.com/literal-software/prose-bench
   ```

2. Set the API keys. `PANGRAM_API_KEY` is used for the detector, and
   `ANTHROPIC_API_KEY` for the judge. Both can also go in a dotenv file
   named by `ENV_FILE`.

3. Choose an adapter for the model under test. An adapter connects
   the benchmark to a model, and `python -m adapters` runs one. Two
   are included:

   - `--adapter anthropic` for the Anthropic API. Install the SDK
     with `pip install anthropic`. The key is read from
     `ANTHROPIC_API_KEY`.
   - `--adapter openai` for any API in the OpenAI Chat Completions
     format. Install the SDK with `pip install openai`. The key is
     read from `OPENAI_API_KEY`.

4. Run the benchmark on a sample of 5 tasks per track. Give the
   adapter and its model in `--system`.

   ```bash
   python -m bench.run --per-track 5 --label mine \
     --system "cmd:python -m adapters --adapter anthropic \
       --model claude-opus-5-5"
   ```

5. Read the results. A table of scores per track is printed, and the
   output and scores of every task are saved in `results/mine.json`.

Omit `--per-track` to run every task.

### Core subset

`--subset core` selects 30 tasks per track, or every task of a track
that has fewer. The tasks are spread over the sources, the genres and
the Edit operations in proportion to their numbers, with at least one
from each group. The selection depends only on the task set, so each
system gets the same tasks.

```bash
python -m bench.run --subset core --label mine \
  --max-usd 10 --max-detector-usd 20 \
  --system bare:claude-opus-5-5
```

Do a local build first. Without it, the subset is selected from the
tasks in `tasks.jsonl` and contains different tasks.

### Control values

Run the control one time for the tasks that you use:

```bash
python -m bench.run --system human --subset core --label control \
  --max-usd 5 --max-detector-usd 20
```

The values are stored, and later runs read them at no cost. A second
control run pays only for tasks that have no stored value. If a run
has tasks without a control value, their number is printed below the
table.

### Compare two systems

```bash
python -m bench.compare results/a.json results/b.json
```

Only the tasks that both files scored are compared. For each track,
the mean difference in score and in pass rate is printed with its 95%
interval. If the interval includes zero, these tasks do not show which
system is better.

### Adapters

Both adapters take `--model`, an optional `--system` prompt and an
optional `--base-url`. Each task is sent as one short instruction,
the same one for every model.

Use `--base-url` with the `openai` adapter for a different provider
or a local server:

```bash
python -m bench.run --per-track 5 --label local \
  --system "cmd:python -m adapters --adapter openai \
    --model llama3.3 --base-url http://localhost:11434/v1"
```

A local server usually accepts any value for `OPENAI_API_KEY`.

The cost of each call is counted against `--max-usd`. The prices of
the current Claude models are built in. For any other model, give
`--price-in` and `--price-out` in dollars per million tokens, or the
cost is counted as zero.

### Custom adapters

An adapter is a subclass of a base class in
[adapters/base_adapter.py](adapters/base_adapter.py):

- `ModelAdapter` for a model API. It has the options above, the API
  key and the cost calculation. A subclass names its key and writes
  `generate`, as [adapters/openai_adapter.py](adapters/openai_adapter.py)
  does.
- `Adapter` for an agent or a writing harness. A subclass writes
  `generate`, and can replace `prompt` to build its own instruction
  from the task. Start from
  [adapters/example.py](adapters/example.py).

`generate` takes the prompt for one task and returns a `Reply` with
the text and, optionally, the cost of the call.

To run a custom adapter, give its module and class to `--adapter`:

```bash
python -m bench.run --per-track 5 --label mine \
  --system "cmd:python -m adapters --adapter my_module:MyAdapter"
```

An adapter can also be written in another language. It is a command
that reads one task as JSON on stdin and prints the text for that
task on stdout.

### Task format

Each task passed to the adapter has an `id`, a `track`, a `genre` and
an `input`. The fields of `input` depend on the track:

| Track | Fields of `input` |
| --- | --- |
| Compose | `samples` (three pieces), `brief`, `target_words` |
| Develop | `samples` (three pieces), `notes` (a list of sentences), `target_words` |
| Longform | `samples` (three pieces), `notes` (a list of sentences), `target_words` |
| Edit | `passage`, `operation` (`tighten`, `clarify` or `expand`) |
| Continue | `opening`, `target_words` |

The adapter prints either the text alone or a JSON object,
`{"text": "...", "usd": 0.01}`. The `usd` value is the cost of the
call and is counted against `--max-usd`.

### Other systems

`--system` also takes two built-in values:

- `bare:<model>`: each task is sent to an Anthropic model with one
  short instruction, without the SDK. The prompt is the same as with
  the `anthropic` adapter. Use it as the baseline for a harness built
  on that model.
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

| Run | Pangram | Judge |
| --- | --- | --- |
| Every task (472) | $59 | $11 |
| `--subset core` (120) | $15 | $3 |

These are estimates. The cost of the model under test is not included.

To use the cache and the task sets of a different checkout, set
`PROSE_BENCH_DATA` to its `data/` directory.

Without a local build, only the tasks in `tasks.jsonl` are available.

## Repository layout

- `bench/`: the runner and the scoring code.
- `build/`: the code that builds the task sets from the source
  corpora. The source data is not read anywhere else. See
  [build/README.md](build/README.md).
- `tasks/public/`: the public task set. `tasks.jsonl` holds the tasks
  whose text can be redistributed, and `refs.jsonl` holds a hash for
  each of the others.
- `adapters/`: the adapters for the Anthropic and OpenAI-style APIs,
  their base classes, and a template for a custom adapter.
- `tests/`: the unit tests for the adapters.
- `runs/`: the reports of completed runs.
- `data/`: the downloaded corpora, the full task sets and the Pangram
  cache. This directory is not in the repository.

## Status

This is version 0.

94 of the 214 Compose tasks do not have a brief yet. The runner omits
a Compose task that has no brief.

A private set can be built locally from text that is not in the public
set. See [build/README.md](build/README.md).

The first runs used the set of 12 December 2026, whose Edit references
were not edits of the input. They confirm that the runner works, but
they are too small to compare systems. See
[runs/2026-12-12-first-runs.md](runs/2026-12-12-first-runs.md).

## Development

```bash
make setup
```

This creates `.venv` with the optional packages, so an editor can
find their types.

```bash
make lint
```

This covers linting, formatting, file headers, types and markdown.

```bash
make test
```

This runs the unit tests in `tests/`. The model calls and the detectors
are replaced by fakes, so no API key is necessary. Both commands are
also run by the CI workflow on each push and pull request.

```bash
make setup-local
```

This adds PyTorch and Transformers, which are necessary only for
`--second-detector fakespot`. The model is a download of 0.5 GB on
the first use.

To add a detector, write a subclass of `Detector` in
[bench/score/detector.py](bench/score/detector.py) and add it to
`SECOND` in [bench/run.py](bench/run.py).
