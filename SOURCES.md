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
| Global Voices | News reports, 2018 to 2021 | 157, with names | CC BY 3.0 | Yes |
| Stack Exchange | How-to and advice posts, 2010 to 2021 | 688, with display names | CC BY-SA 2.5, 3.0 and 4.0 | Yes |
| PLOS | Essays and opinion articles by scientists, 2004 to 2021 | 768, with names | CC BY 4.0 | Yes |
| Python Enhancement Proposals | Technical documents, 2000 to 2021 | 118, with names | Public domain | Yes |
| PERSUADE 2.0 | Argumentative essays by students in grades 6 to 12 | No author data | CC BY 4.0 | Yes |
| IteraTeR, arXiv part | Abstracts of papers, with their revisions | No author data | CC0 1.0 | Yes |
| Blog Authorship Corpus | Personal blogs, 2004 | 19,320, with ids | Non-commercial research | No |
| RAID, human rows | News, book summaries, reviews, forum posts | No author data | MIT for the compilation | No |
| ai-tech-articles | Technology articles, 2000 to 2021 | No author data | MIT for the dataset | No |

The number of authors is the number whose text passes the filters of
the loader.

## Attribution

A task from Global Voices, Stack Exchange, PLOS, arXiv or the Python
Enhancement Proposals has a `credits` field in `tasks.jsonl`. It gives
the author, the address and, where there is one, the licence of each
document in the task.

The text was changed. Markup, quotations, captions, citation marks and
lists were removed, and each piece was cut at the end of a sentence.
The tasks from Stack Exchange are distributed under the licence in
their `licence` field and `credits` field, which is the licence of the
original posts.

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
- **Global Voices.** <https://globalvoices.org>. The attribution policy
  is at
  <https://globalvoices.org/about/global-voices-attribution-policy/>.
- **Stack Exchange.** _Stack Exchange Data Dump_, April 2024.
  <https://archive.org/details/stackexchange>. The seven sites are
  Cooking, Gardening, The Great Outdoors, Parenting, Woodworking, The
  Workplace and Writing.
- **PLOS.** <https://plos.org>. The articles are read from the search
  API at <https://api.plos.org>.
- **Python Enhancement Proposals.** <https://github.com/python/peps>, at
  commit `f2f542d`, the last one of 2021.
- **PERSUADE 2.0.** Crossley, S. A., Baffour, P., Tian, Y., Franklin, A.,
  Benner, M. and Boser, U. (2024). "A large-scale corpus for assessing
  written argumentation: PERSUADE 2.0." _Assessing Writing_, 61.
  <https://github.com/scrosseye/persuade_corpus_2.0>.
- **IteraTeR.** Du, W., Raheja, V., Kumar, D., Kim, Z. M., Lopez, M. and
  Kang, D. (2022). "Understanding Iterative Revision from Human-Written
  Text." _ACL 2022_, 3573 to 3590.
  <https://github.com/vipulraheja/IteraTeR>. The abstracts are part of
  the arXiv metadata, which arXiv releases under CC0 1.0.
- **ai-tech-articles.** siavava (2023). _AI/Technology Articles_.
  Hugging Face. <https://doi.org/10.57967/hf/1324>.

## Excluded data

- **The abstracts and Wikipedia domains of RAID.** According to the
  RAID paper, only these two domains contain documents from after 2021.
- **The poetry and recipes domains of RAID.** These texts are not
  continuous prose, and tasks are cut at the end of a sentence.
- **Rows of ai-tech-articles from after 2021.** Only the first shard
  is read, and only rows with a `year` of 2021 or before are kept.
- **The test part of PERSUADE 2.0.** It is in a zip file with a
  password. Its text was first published after 2021.
- **The Wikipedia and Wikinews parts of IteraTeR.** An article there has
  many authors, so the input and the reference can be by different
  people.
- **ArgRewrite V.2** (Kashefi et al., 2022). It has three drafts of each
  of 86 student essays, but the download needs a request to its authors.
- **Email.** No email corpus with a clear licence was found. The Enron
  corpus has no licence from the people who wrote the messages, and it
  has personal data. Avocado needs a paid licence.
- **Posts of Global Voices from other organisations.** Some posts were
  first published on a different site, and its licence can apply to
  them. Translations are also not used.
- **Stack Exchange posts that another person edited.** Only the versions
  from before that edit are used.
- **PAN20 fan fiction, M4, MAGE, HC3, WritingPrompts and Yelp.** Each
  one lacks at least one of these: a clear licence, author ids, a loader
  that works.

## Private set

The private set uses text that is not in the public set, and none of it
is in the repository. See [build/README.md](build/README.md).

- **Library of Congress transcriptions.** Diaries and letterbooks of
  five people: Benajah Jay Antrim (1849), Louis M. Goldsborough (1853 to
  1867), and Alice Stone, Elizabeth and Henry Browne Blackwell. The By
  the People volunteers transcribed the handwritten pages. The datasets
  are <https://www.loc.gov/item/2023514955/>,
  <https://www.loc.gov/item/2025474267/> and
  <https://www.loc.gov/item/2023527889/>, released from 2024 to 2026.
- **Your own text.** Files that you put in `data/raw/own/`.

## Limitations

- **Models know the text.** Models were probably trained on all of the
  public set. That can raise scores on the Continue track, because a
  model can recall the text that follows. The private set has text that
  is less likely to be in training data, but only text that was never
  published is certain to be new.
- **Some authors did not write in their first language.** This applies
  to Global Voices, Stack Exchange and arXiv.
- **An Edit reference is one possible edit.** The author did not receive
  an instruction, so an expanded passage can have facts that are not in
  the input. For the rules that give the operation, see
  [build/README.md](build/README.md).
- **An abstract can have several authors.** The input and the reference
  are by the same group of authors.
- **The text is English only.**
