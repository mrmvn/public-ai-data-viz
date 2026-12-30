# Data

Which AI models were trained on which named datasets. These CSV files are the source of truth for the visualisation, under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).

| File | One row per | Main columns |
|---|---|---|
| `models.csv` | model or model family | `developer`, `publication_date`, `gpai_summary_url` (AI Act public summary), `based_on` |
| `datasets.csv` | dataset | `modality`, `curator`, `hf_id`, `edition_of` (merged with its parent in the graph), `based_on`, `has_part` (separated by `;`) |
| `organisations.csv` | developer or curator | `wikidata` |
| `trained_on.csv` | model-dataset link | `model`, `dataset`, `stage`, `source_url` |

Links between files use the `id` columns. Empty means unknown or not recorded. `wikibase_id` is the item's former id in the Wikibase this data came from.

## Curation rules

- Link only datasets **named** by the provider, in its public summary or in the model or dataset card. Generic descriptions and platforms (GitHub, Hugging Face) are not linked.
- Give a `source_url` for every new link. Links imported from the Wikibase do not have one yet.
- Set `stage` (`pre-training` or `post-training`) only when the source makes it clear.
- Set `knowledge_cutoff` only when the source calls it that. The "latest date of data acquisition" in the AI Act template is something else.
- Dates are `YYYY-MM-DD`, or `YYYY-MM` when the day is unknown.

A summary being listed does not mean it complies with the AI Act, and a missing one does not prove non-compliance.

## Editing

Edit the CSV files, then run this from the repository root (Python 3, no dependencies):

```
python build_graph.py && python prep_viz.py
```

The build stops if an id, URL or date is invalid.

`archive/wikibase-2026-12-30.json` is the full export of the original Wikibase.
