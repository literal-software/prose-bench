# build

All of the code that builds the task sets is in this directory. The
runner is in `bench/`.

The `pyarrow` package is required for one source. Install it with
`pip install pyarrow`, or install the `build` extra.

The `bsdtar` command is required for the Stack Exchange archives. It is
a part of macOS. On Debian and Ubuntu, install `libarchive-tools`.

## Public task set

Do these steps in order.

1. Download the corpora into `data/raw/`. The download is about
   2.6 GB. The pages of Global Voices take about 20 minutes, because its
   `robots.txt` file asks for 10 seconds between requests.

   ```bash
   python -m build.fetch all
   ```

2. Build the task set. The full set is written to
   `data/tasks/public.jsonl`, and the files in `tasks/public/` are
   updated.

   ```bash
   python -m build.make_tasks --set public --seed prose-bench-v0
   ```

3. Write the briefs for the Compose tasks.

   ```bash
   python -m build.briefs --set public --max-usd 1
   ```

4. Repeat step 2, so that the briefs are added to the Compose tasks.

5. Check that a new build matches the references in the repository.

   ```bash
   python -m build.make_tasks --set public --seed prose-bench-v0 --check
   ```

## Files

- `fetch.py`: the downloads. Each source is saved in its own directory.
  Archives are read in place and are not unpacked or run.
- `fetch_pages.py`: the downloads from the APIs of Global Voices and
  PLOS, one page at a time.
- `sources/`: one loader for each corpus. Documents are returned as
  `Doc` records, with the licence and whether the text can be
  redistributed. Revisions are returned as `Edit` records, with the text
  before and after.
- `markup.py`: the functions that remove HTML and Markdown.
- `text.py`: the text functions shared by the loaders. Text is split
  into paragraphs and sentences and cut at the end of a sentence.
  Menus and headings are removed, and text that cannot be split into
  sentences is rejected.
- `gutenberg_books.toml`: the id of each Gutenberg book.
- `make_tasks.py`: the task builder. It has the number of tasks from
  each source.
- `picks.py`: the choice of documents and revisions, with a seeded random
  generator.
- `revisions.py`: the rules for a revision that can be an Edit reference.
- `tracks.py`: one function for each type of task.
- `briefs.py`: the briefs for Compose tasks. Each one is written once,
  by a small model, from the reference. The briefs are saved in
  `briefs.jsonl`, keyed by the hash of the reference.

## Edit references

Most revisions are not an edit of the whole passage. They correct a
spelling, or add a note at the end. A revision is only used if all of
these are true:

- The same author wrote the two versions.
- There are at least three separate changes, and at least 10% of the
  words are different.
- No single change has more than 80% of the changed words.
- The revision keeps most of the words of the passage.
- The revision has no remark to a reader, such as "Edit:".

The operation is `tighten` if the revision is 55% to 90% of the length
of the passage, and `expand` if it is 120% to 160%. It is `clarify` if
the length is 85% to 120% and the author's note or the labels of the
annotators say that the change is for clarity.

## Task ids

A task id has the track, the source and a number. The tasks of the five
sources in the first set are drawn as before, so their Compose, Develop
and Continue tasks have the same ids and the same content. The Edit
tasks are new, and their ids have different source names. A change to a
filter or to the number of tasks from a source can change the ids of
that source.

## Private task set

The private set has text that is not in the public set. A set with any
name other than `public` is only written to `data/tasks/`, which is not
in the repository. Do not commit it or publish it.

1. Download the Library of Congress datasets. The download is about
   34 MB.

   ```bash
   python -m build.fetch loc
   ```

2. Optional: add your own unpublished text. Make one folder for each
   author, `data/raw/own/<author>/`, with one `.txt` or `.md` file for
   each piece. An author must have four or more pieces of 300 words or
   more.

3. Make a seed, and keep it private.

   ```bash
   openssl rand -hex 16 > data/private.seed
   ```

4. Build the set. It is written to `data/tasks/private.jsonl`.

   ```bash
   python -m build.make_tasks --set private \
     --seed "$(cat data/private.seed)"
   ```

5. Write the briefs, then do step 4 again. The briefs are saved in
   `data/tasks/private-briefs.jsonl`.

   ```bash
   python -m build.briefs --set private --max-usd 1
   ```

6. Run the benchmark on the set.

   ```bash
   python -m bench.run --set private --label private-control \
     --system human
   ```

The outputs in `results/` contain text from the set. That directory is
also not in the repository.

The Library of Congress text is from handwritten pages that were
transcribed by volunteers, and the datasets were released from 2024 to
2026. A model is less likely to know it than the public set, but this
is not certain, because the library also shows transcriptions on its
website. Only text that was never published is certain to be new.

The private set has no Edit tasks, because these texts have only one
version.
