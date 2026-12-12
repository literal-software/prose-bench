# build

All of the code that builds the task sets is in this directory. The
runner is in `bench/`.

The `pyarrow` package is required for one source. Install it with
`pip install pyarrow`, or install the `build` extra.

## Public task set

Do these steps in order.

1. Download the corpora into `data/raw/`. The download is about 1.3 GB.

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
- `sources/`: one loader for each corpus. Documents are returned as
  `Doc` records, with the licence and whether the text can be
  redistributed.
- `text.py`: the text functions shared by the loaders. Text is split
  into paragraphs and sentences and cut at the end of a sentence.
  Menus and headings are removed, and text that cannot be split into
  sentences is rejected.
- `gutenberg_books.toml`: the id of each Gutenberg book.
- `make_tasks.py`: the task builder. Documents are picked with a seeded
  random generator and made into the four types of task.
- `briefs.py`: the briefs for Compose tasks. Each one is written once,
  by a small model, from the reference. The briefs are saved in
  `briefs.jsonl`, keyed by the hash of the reference.

## Private task set

Use a different `--set` name and a seed that is not in the repository.
Different documents are then picked from the same corpora.

A private set like this protects against a system tuned to the public
tasks, but not against a model trained on the source text. For that,
the private set must use text that was never published.
