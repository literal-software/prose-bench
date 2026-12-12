# Sources

Every text in the benchmark was written by a person. A source is only
used if its text is older than 2022 or is in the public domain, so none
of the text was written by a chat model.

A source's text is only in the repository if its licence permits
redistribution. The tasks from other sources are listed as references
in `tasks/<set>/refs.jsonl` and must be rebuilt locally with the code
in `build/`.

| Source | Type of writing | Authors | Licence | Text in the repository |
| --- | --- | --- | --- | --- |
| Reuters 50-50 | News, 1996 to 1997 | 50, with names | CC BY 4.0 | Yes |
| Project Gutenberg | Essays and short fiction, before 1929 | 22, with names | Public domain (US) | Yes |
| Blog Authorship Corpus | Personal blogs, 2004 | 19,320, with ids | Non-commercial research | No |
| RAID, human rows | News, book summaries, reviews, forum posts | No author data | MIT for the compilation | No |
| ai-tech-articles | Technology articles, 2000 to 2021 | No author data | MIT for the dataset | No |

## Citations

- **Reuters 50-50.** Liu, Z. (2006). _Reuter_50_50_. UCI Machine
  Learning Repository. <https://doi.org/10.24432/C5DS42>. This dataset
  is a subset of the Reuters Corpus Volume 1.
- **Project Gutenberg.** <https://www.gutenberg.org>. The file
  `build/gutenberg_books.toml` gives the id of each of the 27 books.
  This paper describes the corpus: Gerlach, M. and Font-Clos, F. (2018),
  "A standardized Project Gutenberg corpus for statistical analysis of
  natural language and quantitative linguistics", arXiv:1812.08092.
- **Blog Authorship Corpus.** Schler, J., Koppel, M., Argamon, S. and
  Pennebaker, J. (2006). "Effects of age and gender on blogging." _AAAI
  Spring Symposium: Computational Approaches to Analyzing Weblogs_,
  199 to 205. <https://huggingface.co/datasets/barilan/blog_authorship_corpus>.
- **RAID.** Dugan, L., Hwang, A., Trhlík, F., Zhu, A., Ludan, J. M., Xu,
  H., Ippolito, D. and Callison-Burch, C. (2024). "RAID: A Shared
  Benchmark for Robust Evaluation of Machine-Generated Text Detectors."
  _ACL 2024_, 12463 to 12492. <https://github.com/liamdugan/raid>. The
  human rows of RAID are from older datasets. Appendix E.1 of the paper
  names them: book summaries (Bamman and Smith, 2013), BBC news (Greene
  and Cunningham, 2006), Reddit posts (Völske et al., 2017) and IMDb
  reviews (Maas et al., 2011).
- **ai-tech-articles.** siavava (2023). _AI/Technology Articles_.
  Hugging Face. <https://doi.org/10.57967/hf/1324>.

## Excluded data

- **The abstracts and Wikipedia domains of RAID.** According to the
  RAID paper, only these two domains contain documents from after 2021.
- **The poetry and recipes domains of RAID.** These texts are not
  continuous prose, and tasks are cut at the end of a sentence.
- **Rows of ai-tech-articles from after 2021.** Only the first shard
  is read, and only rows with a `year` of 2021 or before are kept.
- **PERSUADE 2.0** (Crossley et al., 2024, CC BY 4.0). This corpus
  contains student essays, a type of writing missing from the
  benchmark. Its files are on Google Drive and cannot be downloaded
  reliably, so there is no loader for it yet.
- **PAN20 fan fiction, M4, MAGE, HC3, WritingPrompts, Enron and Yelp.**
  Each one lacks at least one of these: a clear licence, author ids, a
  loader that works.

## Limitations

- **Models know the text.** Models were probably trained on all of it.
  That can raise scores on the Continue track, because a model can
  recall the text that follows. A private set must use text that was
  never published.
- **The text is old.** Half of the text with author data is 100 years
  old or more. The other half is from 1996 to 2004. No recent text
  with author data and a clear licence was found.
- **The text is English only.**
