#!/usr/bin/env python3
"""December 2026 curation batch: generate QuickStatements (V1) for the Wikibase.

QuickStatements can only refer to the item it has just created (`LAST`), so the import is
split in two; batch 2 resolves the ids of the items created by batch 1 through the API.

    python curation/2026_12_models.py batch1    # organisations + datasets
    (import it at https://public-ai-data-sources.wikibase.cloud/tools/quickstatements/)
    python curation/2026_12_models.py batch2    # dataset lineage, models, trained-on links
    (import it, then run pull_kg.py and prep_viz.py)

    python curation/2026_12_models.py preview DIR   # graph.json as it would look, without import

Labels already present in the Wikibase are never created twice.

Curation rules
- `trained on` = a dataset NAMED in the provider's public summary, or in the model/dataset card
  for models without one. Generic descriptions and platforms (GitHub, Hugging Face) are not linked.
- Training stage is only set when the source makes it clear.
- Knowledge cutoff is only set when the source calls it that; the template's "latest date of data
  acquisition" is a different thing and is not recorded.
- Every `trained on` statement carries a `source URL` reference.
"""

import json
import os
import sys

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BASE = "https://public-ai-data-sources.wikibase.cloud"
AIAL = "https://gtt.harshp.com/archive/"      # archived copies, used where the original is gone
HF = "https://huggingface.co/"

TEXT, CODE, IMAGE, AUDIO, MULTI = "Q9", "Q10", "Q11", "Q12", "Q13"
PRE, POST = "Q7", "Q8"

ORGS = ["Aleph Alpha", "Amazon", "Anthropic", "ByteDance", "Cohere", "DeepSeek", "Domyn",
        "Fastweb", "Google", "MiniMax", "Ministry of Digital Affairs of Poland", "Mistral AI",
        "OpenEuroLLM", "OpenLLM France", "Tencent", "Thinking Machines Lab", "xAI"]

# label: (description, modality, Hugging Face dataset id or URL)
DATASETS = {
    "Nemotron-CC": ("Filtered Common Crawl corpus family by NVIDIA.", TEXT, "https://data.commoncrawl.org/contrib/Nemotron/Nemotron-CC/index.html"),
    "Nemotron-CC v2": ("Second version of NVIDIA's filtered Common Crawl corpus.", TEXT, "nvidia/Nemotron-CC-v2"),
    "Nemotron-CC v2.1": ("Version 2.1 of NVIDIA's filtered Common Crawl corpus.", TEXT, "nvidia/Nemotron-CC-v2.1"),
    "Nemotron-Pretraining-SFT-v1": ("Instruction-style pre-training data by NVIDIA.", TEXT, "nvidia/Nemotron-Pretraining-SFT-v1"),
    "Nemotron-Pretraining-Specialized-v1": ("Specialised pre-training data by NVIDIA.", TEXT, "nvidia/Nemotron-Pretraining-Specialized-v1"),
    "Nemotron-Pretraining-Code-v1": ("Curated code corpus by NVIDIA.", CODE, "nvidia/Nemotron-Pretraining-Code-v1"),
    "Nemotron-Post-Training-Dataset-v2": ("Post-training dataset by NVIDIA.", TEXT, "nvidia/Nemotron-Post-Training-Dataset-v2"),
    "OpenMathInstruct-1": ("Math instruction tuning dataset by NVIDIA.", TEXT, "nvidia/OpenMathInstruct-1"),
    "Granary": ("Multilingual speech dataset for European languages by NVIDIA.", AUDIO, "nvidia/Granary"),
    "HPLT": ("Multilingual web corpus family of the HPLT project.", TEXT, "https://hplt-project.org/datasets"),
    "HPLT v3.0": ("Third release of the HPLT multilingual web corpus.", TEXT, "HPLT/HPLT3.0"),
    "FinePDFs": ("Text corpus extracted from web PDFs, by Hugging Face.", TEXT, "HuggingFaceFW/finepdfs"),
    "FinePDFs-Edu": ("Educational subset of FinePDFs.", TEXT, "HuggingFaceFW/finepdfs-edu"),
    "The Stack v3": ("Third generation of The Stack source-code dataset.", CODE, "HuggingFaceCode/stack-v3-train"),
    "MT-Nemotron-CC (MultiSynt)": ("Machine translations of Nemotron-CC by the MultiSynt initiative.", TEXT, "MultiSynt/MT-Nemotron-CC"),
    "Dolma 3 Mix": ("Pre-training mix of Olmo 3 by AI2, mostly derived from Common Crawl.", TEXT, "allenai/dolma3_mix-5.5T-1125"),
    "Dolma 3 Dolmino Mix": ("Mid-training mix of Olmo 3 by AI2.", TEXT, "allenai/dolma3_dolmino_mix-100B-1125"),
    "Dolci": ("Post-training data suite of Olmo 3 by AI2 (SFT, DPO and RL sets).", TEXT, "allenai/Dolci-Think-RL"),
    "TxT360": ("Globally deduplicated pre-training corpus by LLM360.", TEXT, "LLM360/TxT360"),
    "TxT360-Midas": ("Mid-training dataset of K2-V2 by LLM360.", TEXT, "LLM360/TxT360-Midas"),
    "TxT360-3efforts": ("Supervised fine-tuning dataset of K2-V2 by LLM360.", TEXT, "LLM360/TxT360-3efforts"),
    "Common Pile": ("Corpus of openly licensed and public domain text.", TEXT, "https://huggingface.co/common-pile"),
    "Stack Exchange data dump": ("Public dump of the Stack Exchange Q&A sites.", TEXT, "https://archive.org/details/stackexchange"),
    "SYNTH": ("Synthetic generalist dataset by Pleias, seeded mostly from Wikipedia.", TEXT, "PleIAs/SYNTH"),
    "InfiMM-WebMath": ("Mathematical web corpus.", TEXT, None),
    "MathPile Commercial": ("Mathematical corpus, commercially usable version.", TEXT, "GAIR/MathPile_Commercial"),
    "OpenThoughts3-1.2M": ("Reasoning dataset by the OpenThoughts project.", TEXT, "open-thoughts/OpenThoughts3-1.2M"),
    "Claire dialogue corpora": ("French and English dialogue corpora by OpenLLM France.", TEXT, "OpenLLM-France/Claire-Dialogue-French-CC-BY-SA"),
    "CroissantAligned": ("French-English parallel corpus.", TEXT, None),
    "ParaDocs": ("Document-level parallel corpus.", TEXT, "jhu-clsp/paradocs"),
    "Project Gutenberg": ("Library of public domain books.", TEXT, "https://www.gutenberg.org"),
    "Gallica": ("Digitised monographs and press of the French national library.", TEXT, "https://gallica.bnf.fr"),
    "HAL": ("French open archive of academic publications.", TEXT, "https://hal.science"),
    "plWordNet (Słowosieć)": ("Polish lexical database.", TEXT, "http://plwordnet.pwr.wroc.pl/wordnet/"),
    "FineTranslations": ("Translated web corpus by Hugging Face.", TEXT, "HuggingFaceFW/finetranslations"),
    "Multi_Legal_Pile": ("Multilingual legal corpus.", TEXT, "joelniklaus/Multi_Legal_Pile"),
    "Common Voice 24": ("Crowdsourced multilingual speech corpus by Mozilla.", AUDIO, "https://commonvoice.mozilla.org"),
    "GigaSpeech": ("English speech recognition corpus.", AUDIO, "speechcolab/gigaspeech"),
    "People's Speech": ("Large speech dataset by MLCommons.", AUDIO, "MLCommons/peoples_speech"),
    "VoxPopuli": ("Speech corpus from European Parliament sessions.", AUDIO, "facebook/voxpopuli"),
    "Libriheavy": ("English read-speech corpus based on LibriVox audiobooks.", AUDIO, "https://github.com/k2-fsa/libriheavy"),
    "Omnilingual ASR Corpus": ("Massively multilingual speech corpus by Meta.", AUDIO, "facebook/omnilingual-asr-corpus"),
    "MINT-1T": ("Interleaved image-text dataset.", MULTI, "https://github.com/mlfoundations/MINT-1T"),
    "Recap-DataComp-1B": ("Recaptioned version of the DataComp-1B image-text dataset.", MULTI, "UCSC-VLAA/Recap-DataComp-1B"),
    "LAION-Aesthetics 12M": ("Aesthetics-filtered subset of LAION.", MULTI, "dclure/laion-aesthetics-12m-umap"),
    "LLaVA-OneVision-1.5-Mid-Training-85M": ("Mid-training dataset for vision-language models.", MULTI, "mvp-lab/LLaVA-OneVision-1.5-Mid-Training-85M"),
    "MedTrinity-25M": ("Medical image-text dataset.", MULTI, "UCSC-VLAA/MedTrinity-25M"),
    "CommonCatalog CC-BY": ("Creative Commons licensed Flickr images with captions.", MULTI, "common-canvas/commoncatalog-cc-by"),
    "PD12M": ("Public domain image-text dataset by Spawning.", MULTI, "Spawning/PD12M"),
    "CC-NEWS": ("News crawl by Common Crawl.", TEXT, "https://commoncrawl.org/blog/news-dataset-available"),
    "Essential-Web v1.0": ("Labelled web corpus by Essential AI.", TEXT, "EssentialAI/essential-web-v1.0"),
    "Reddit (Pushshift)": ("Reddit archive compiled by Pushshift.", TEXT, "https://files.pushshift.io/reddit/"),
    "SEC EDGAR": ("Filings submitted to the US Securities and Exchange Commission.", TEXT, "https://www.sec.gov/search-filings"),
    "CourtListener": ("US court data by the Free Law Project.", TEXT, "https://www.courtlistener.com/help/api/bulk-data/"),
    "LMSYS-Chat-1M": ("One million user conversations with language models.", TEXT, "lmsys/lmsys-chat-1m"),
    "WildChat-1M": ("One million user conversations with ChatGPT, by AI2.", TEXT, "allenai/WildChat-1M"),
    "MiraData": ("Video dataset with structured captions.", MULTI, None),
    "LAION-DISCO-12M": ("Links to music on YouTube, by LAION.", AUDIO, "laion/LAION-DISCO-12M"),
    "Open Images": ("Annotated image dataset by Google.", IMAGE, "https://storage.googleapis.com/openimages/web/index.html"),
    "Conceptual Captions 3M": ("Image captioning dataset by Google.", MULTI, None),
}

# (item, property, target): applied in batch 2. Items/targets are labels or existing Q-ids.
DATASET_LINKS = [
    ("Nemotron-CC v2", "P4", "Nemotron-CC"), ("Nemotron-CC v2.1", "P4", "Nemotron-CC"),
    ("HPLT v3.0", "P4", "HPLT"), ("Q76", "P4", "HPLT"),          # Q76 = HPLT v2.0
    ("FinePDFs-Edu", "P23", "FinePDFs"),
    ("MT-Nemotron-CC (MultiSynt)", "P23", "Nemotron-CC"),
    ("TxT360-Midas", "P23", "TxT360"),
    ("SYNTH", "P23", "Q39"),                                     # Wikipedia
]

CC, WIKI = "Q35", "Q39"


def model(dev, date, desc, gpai=None, data=(), stage=None, src=None, paper=None, cutoff=None,
          hf=None, based=None):
    """data: labels / Q-ids, or (label, stage) to override the default stage."""
    rows = [d if isinstance(d, tuple) else (d, stage) for d in data]
    return dict(dev=dev, date=date, desc=desc, gpai=gpai, data=rows, src=src or gpai,
                paper=paper, cutoff=cutoff, hf=hf, based=based)


NONE_NAMED = " Its public summary names no dataset."
MODELS = {
    # --- open-data models -------------------------------------------------------------------
    "Olmo 3": model("Q25", "2025-11-20", "Fully open 7B/32B model family by AI2.",
        data=[("Dolma 3 Mix", PRE), ("Dolma 3 Dolmino Mix", PRE), ("Dolci", POST)],
        src=HF + "allenai/Olmo-3.1-32B-Think", paper="https://arxiv.org/abs/2512.13961",
        cutoff="2024-12", hf="allenai/Olmo-3-1125-32B"),
    "K2-V2": model("Q26", "2025-12-05", "Fully open 70B model by LLM360 / MBZUAI.",
        data=[("TxT360", PRE), ("TxT360-Midas", PRE), ("TxT360-3efforts", POST)],
        src=HF + "LLM360/K2-V2", paper="https://www.llm360.ai/reports/K2_V2_report.pdf",
        hf="LLM360/K2-V2"),
    "Apertus 1.5": model("Q21", "2026-07-24", "Open multimodal 8B/70B models by the Swiss AI Initiative.",
        "https://github.com/swiss-ai/apertus-legal/blob/main/apertus_1.5/Apertus_1_5_EU_Public_Summary.pdf",
        ["Q51", "Q54", "Q60", "Q61", "Q57", "FineTranslations", "Nemotron-CC v2.1", "FinePDFs-Edu",
         "Multi_Legal_Pile", "Nemotron-Pretraining-Code-v1", "Common Voice 24", "GigaSpeech",
         "People's Speech", "VoxPopuli", "Libriheavy", "Omnilingual ASR Corpus", "Granary",
         "MINT-1T", "Recap-DataComp-1B", "LAION-Aesthetics 12M",
         "LLaVA-OneVision-1.5-Mid-Training-85M", "MedTrinity-25M", "CommonCatalog CC-BY", "PD12M",
         ("Dolci", POST)],
        stage=PRE, cutoff="2026-04-28", based="Q114"),
    "Prelude 9B": model("OpenEuroLLM", "2026-12-02", "First open base model of the OpenEuroLLM consortium.",
        HF + "openeurollm/prelude-base/blob/main/figures/Prelude-9b-Public_Summary_of_Training_Content_for_GeneralPurpose_AI_models.docx.pdf",
        ["Q53", "Nemotron-CC", "FinePDFs", "HPLT v3.0", "MT-Nemotron-CC (MultiSynt)", "FinePDFs-Edu",
         "Q89", "Q87", "Q61", "Q60"], stage=PRE, hf="openeurollm/prelude-base"),
    "Luciole": model("OpenLLM France", "2026-06-02",
        "Open base models by OpenLLM France (LINAGORA). Principal sources only: the corpus card lists 87 configurations.",
        "https://dl.labs.linagora.com/files/models/OpenLLM-France/AI_Act_summaries/Luciole_Base_Training_Content_Summary.pdf",
        ["Q51", "Q52", "Q49", "Q65", "Q73", "Q76", WIKI, "Q103", "Q94", "Common Pile",
         "Stack Exchange data dump", "Q92", "HAL", "Project Gutenberg", "Gallica", "Q89", "Q57", "Q68",
         "Q60", "InfiMM-WebMath", "Q61", "MathPile Commercial", "Q98", "Claire dialogue corpora",
         "Nemotron-Post-Training-Dataset-v2", "OpenThoughts3-1.2M", "OpenMathInstruct-1", "SYNTH",
         "CroissantAligned", "ParaDocs"], stage=PRE),
    "PLLuM 2512": model("Ministry of Digital Affairs of Poland", "2026-05-21",
        "Polish 4B/8B/12B base models, continued pre-training of Gemma 3, Llama 3.1 and Mistral Nemo.",
        HF + "CYFRAGOVPL/PLLuM-12B-base-2512/blob/main/PLLuM_2512_base_Public_Summary_of_Training_Content.pdf",
        [CC, WIKI, "Q78", "Q49", "Q48", "plWordNet (Słowosieć)"], stage=PRE,
        hf="CYFRAGOVPL/PLLuM-12B-base-2512"),
    "Baguettotron / Monad": model("Q34", "2025-11-10", "Small reasoning models by Pleias trained only on synthetic data.",
        "https://pleias.ai/training-content/baguettotron-monad", ["SYNTH"], stage=PRE,
        hf="PleIAs/Baguettotron"),
    "Kolibri-1": model("Aleph Alpha", "2026-10-03", "English and German text model by Aleph Alpha.",
        "https://aleph-alpha.com/downloads/Kolibri_1_-_Sufficiently_Detailed_Summary.pdf",
        [CC, "Nemotron-CC v2", "Nemotron-CC v2.1", "Nemotron-Pretraining-SFT-v1", "HPLT v3.0",
         "FinePDFs", "The Stack v3", "Nemotron-Pretraining-Specialized-v1"]),
    "Domyn Large": model("Domyn", "2026-03-20", "Text model by Domyn, derived from Colosseum 355B.",
        "https://www.domyn.com/summary-of-training-data/domyn-large",
        ["Q53", "Q55", "HPLT", "Q51", "Q90", WIKI], stage=PRE, cutoff="2024-09"),
    "FastwebMIIA": model("Fastweb", "2025-05-29", "Italian and English 7B model by Fastweb.",
        "https://www.fastweb.it/grandi-aziende/artificial-intelligence/fastweb-miia/documentazione-trasparenza-ai/sintesi%20contenuti%20training.pdf",
        [CC, "Q78", "Q49", WIKI]),
    "Nemotron 3 / 3.5": model("Q27", "2025-12-15", "Open-weight multimodal model family by NVIDIA.",
        "https://developer.download.nvidia.com/assets/nemo/docs/public-summary-of-training-content-for-nvidia-nemotron.pdf",
        [CC, "CC-NEWS", WIKI, "Q51", "FinePDFs", "Essential-Web v1.0", "Common Pile", "Q61", "Q60",
         "Q92", "Q59", "Stack Exchange data dump", "Reddit (Pushshift)", "SEC EDGAR", "CourtListener",
         "LMSYS-Chat-1M", "WildChat-1M", "MiraData", "LAION-DISCO-12M", "Open Images",
         "Conceptual Captions 3M", "MINT-1T"]),
    # --- one recent flagship per major provider ----------------------------------------------
    "GPT-6 Astra": model("Q14", "2026-09-03", "Multimodal model by OpenAI.",
        "https://cdn.openai.com/pdf/gpt-6-astra-eu-ai-act-public-summary-of-training-content.pdf", [CC]),
    "Claude Opus 5.5": model("Anthropic", "2026-09-22", "Text and image model by Anthropic.",
        "https://trust.anthropic.com/resources", [CC]),
    "Gemini 3 Pro": model("Google", "2025-11", "Multimodal model family by Google." + NONE_NAMED,
        AIAL + "Gemini_2026_07_21.pdf"),
    "Muse Spark": model("Q28", "2026-04-08", "Multimodal model by Meta." + NONE_NAMED,
        "https://transparency.meta.com/reports/regulatory-transparency-reports/"),
    "MAI-Thinking-1": model("Q22", "2026-08-12", "Reasoning model by Microsoft.",
        AIAL + "MAI_Thinking_1_2026_09_11.pdf", [CC, WIKI]),
    "Nova 2 Lite": model("Amazon", "2025-12-02", "Multimodal model by Amazon." + NONE_NAMED,
        "https://docs.aws.amazon.com/ai/responsible-ai/nova-2-lite/overview.html"),
    "Grok 4.5": model("xAI", "2026-07-14", "Multimodal model by xAI." + NONE_NAMED,
        "https://media.x.ai/v1/website/public-summary-of-training-content-for-grok-4.5_8jul2026.docx-fc25014a.pdf"),
    "Mistral Large 3": model("Mistral AI", "2025-12-02", "Text and image model by Mistral AI.",
        "https://legal.mistral.ai/ai-governance/models/mistral-large-3", [CC]),
    "Command A+": model("Cohere", "2026-05-20", "Enterprise model by Cohere.",
        "https://docs.cohere.com/docs/command-a-plus", [CC]),
    "DeepSeek-V4": model("DeepSeek", "2026-04-24", "Text model by DeepSeek.",
        "https://cdn.deepseek.com/policies/DeepSeek_Template_for_the_Public_Summary_of_Training_Content_for_GeneralPurpose_AI_model.pdf",
        [CC, "Stack Exchange data dump"]),
    "Seed 2.0 Pro": model("ByteDance", "2026-03", "Multimodal model by ByteDance." + NONE_NAMED,
        "https://seed.bytedance.com/transparency"),
    "MiniMax-M3": model("MiniMax", "2026-06-01", "Multimodal model by MiniMax.",
        "https://file.cdn.minimax.io/public/0674772e-317a-4928-8af9-2489903d1c09.pdf", [CC]),
    "Hy3": model("Tencent", "2026-07-06", "Text model by Tencent.",
        "https://hy.tencent.ai/legal/Hy3-Training-Data-Summary-20260820.pdf", [CC]),
    "Inkling": model("Thinking Machines Lab", "2026-07-15", "Multimodal model by Thinking Machines Lab.",
        "https://thinkingmachines.ai/documents/inkling-public-summary-training-content.pdf", [CC]),
}

# Existing items to complete
PATCHES = [("Q122", "P19", '"https://pleias.ai/training-content/pleias-1"')]     # Pleias 1.0


def existing_labels():
    """English label -> Q-id for every item in the Wikibase (plain API, no SPARQL needed)."""
    api, ids, cont = BASE + "/w/api.php", [], {}
    while True:
        r = requests.get(api, params={"action": "query", "list": "allpages", "apnamespace": 120,
                                      "aplimit": 500, "format": "json", **cont}, timeout=60)
        r.raise_for_status()
        r = r.json()
        ids += [p["title"].split(":")[-1] for p in r["query"]["allpages"]]
        cont = r.get("continue")
        if not cont:
            break
    out = {}
    for i in range(0, len(ids), 50):
        r = requests.get(api, params={"action": "wbgetentities", "ids": "|".join(ids[i:i + 50]),
                                      "props": "labels", "languages": "en", "format": "json"}, timeout=60)
        r.raise_for_status()
        for qid, e in r.json()["entities"].items():
            if "en" in e.get("labels", {}):
                out[e["labels"]["en"]["value"]] = qid
    return out


def is_qid(s):
    return s[0] == "Q" and s[1:].isdigit()


def q(s):
    return '"%s"' % s


def when(d):
    """2026-07-24 -> day precision, 2026-07 -> month precision."""
    return "+%sT00:00:00Z/11" % d if len(d) == 10 else "+%s-00T00:00:00Z/10" % d


def create(label, desc, cls):
    return [["CREATE"], ["LAST", "Len", q(label)]] + ([["LAST", "Den", q(desc)]] if desc else []) \
        + [["LAST", "P1", cls]]


def batch1(known):
    rows = []
    for o in ORGS:
        if o not in known:
            rows += create(o, None, "Q6")
    for label, (desc, modality, link) in DATASETS.items():
        if label in known:
            continue
        rows += create(label, desc, "Q2") + [["LAST", "P8", modality]]
        if link:
            rows.append(["LAST", "P21" if link.startswith("http") else "P18", q(link)])
    return rows


def batch2(known):
    missing = [x for x in ORGS + list(DATASETS) if x not in known]
    if missing:
        raise SystemExit("import batch 1 first; not in the Wikibase yet: " + ", ".join(missing))
    qid = lambda x: x if is_qid(x) else known[x]
    rows = [[qid(a), p, qid(b)] for a, p, b in DATASET_LINKS] + [list(p) for p in PATCHES]
    for label, m in MODELS.items():
        if label in known:
            continue
        rows += create(label, m["desc"], "Q1")
        rows += [["LAST", "P6", qid(m["dev"])], ["LAST", "P26", when(m["date"])]]
        for prop, v in (("P17", m["hf"]), ("P19", m["gpai"]), ("P20", m["paper"])):
            if v:
                rows.append(["LAST", prop, q(v)])
        if m["cutoff"]:
            rows.append(["LAST", "P25", when(m["cutoff"])])
        if m["based"]:
            rows.append(["LAST", "P23", qid(m["based"])])
        for d, stage in m["data"]:
            rows.append(["LAST", "P3", qid(d)] + (["P10", stage] if stage else [])
                        + ["S21", q(m["src"])])
    return rows


def preview(outdir):
    """Merge the batch into the current graph.json, using labels as provisional ids."""
    with open(os.path.join(ROOT, "graph.json")) as f:
        g = json.load(f)
    links = {(a, p): b for a, p, b in DATASET_LINKS}
    for label in DATASETS:
        g["datasets"].append({"id": label, "label": label, "url": None,
                              "edition_of": links.get((label, "P4")), "based_on": links.get((label, "P23"))})
    for d in g["datasets"]:
        d["edition_of"] = d["edition_of"] or links.get((d["id"], "P4"))
    for m in g["models"]:
        for i, p, v in PATCHES:
            if m["id"] == i and p == "P19":
                m["gpai"] = v.strip('"')
    names = {PRE: "pre-training", POST: "post-training", None: None}
    for label, m in MODELS.items():
        date = m["date"] if len(m["date"]) == 10 else m["date"] + "-01"
        g["models"].append({"id": label, "label": label, "url": m["gpai"] or m["src"], "gpai": m["gpai"],
                            "paper": m["paper"], "publication_date": date + "T00:00:00Z",
                            "knowledge_cutoff": m["cutoff"], "based_on": m["based"]})
        g["edges"] += [{"model": label, "dataset": d, "stage": names[s]} for d, s in m["data"]]
    ids = {d["id"] for d in g["datasets"]}
    bad = [e for e in g["edges"] if e["dataset"] not in ids]
    if bad:
        raise SystemExit("unknown datasets: %r" % bad)
    with open(os.path.join(outdir, "graph.json"), "w") as f:
        json.dump(g, f, indent=2, ensure_ascii=False)
    print("preview: %d models, %d datasets, %d edges"
          % (len(g["models"]), len(g["datasets"]), len(g["edges"])))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "preview" and len(sys.argv) == 3:
        return preview(sys.argv[2])
    if cmd not in ("batch1", "batch2"):
        raise SystemExit(__doc__)
    rows = {"batch1": batch1, "batch2": batch2}[cmd](existing_labels())
    out = os.path.join(HERE, "2026_12_%s.qs" % cmd)
    with open(out, "w") as f:
        f.write("\n".join("\t".join(r) for r in rows) + "\n")
    print("wrote %s (%d items, %d lines)" % (out, sum(r == ["CREATE"] for r in rows), len(rows)))


if __name__ == "__main__":
    main()
