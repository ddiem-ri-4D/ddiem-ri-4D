"""
Fetch Google Scholar citation counts for one author and write
shields.io endpoint JSON files (one per paper + one total) into ./dist.

Data source, in order:
  1. SerpAPI (reliable) if the SERPAPI_KEY environment variable is set
  2. the `scholarly` package (free, but Google Scholar often blocks it)

If both fail, the script exits with an error so the old badges stay unchanged.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

SCHOLAR_ID = "16Hf1-wAAAAJ"

# badge file name -> words that must all appear in the paper title (lower case)
PAPERS = {
    "epitcr":     ["epitcr", "highly sensitive predictor"],
    "epitcr-kda": ["epitcr-kda"],
    "elife-tcrb": ["receptor", "tumor infiltrating lymphocytes", "neoantigen"],
    "ptb-ajog":   ["first-trimester", "preterm birth"],
    "calfp-mhc":  ["calfp-mhc"],
}


def norm(s):
    return re.sub(r"\s+", " ", s.lower().replace("β", "b")).strip()


def from_serpapi(key):
    total, papers, start, idx = None, [], 0, {}
    while True:
        q = urllib.parse.urlencode({
            "engine": "google_scholar_author", "author_id": SCHOLAR_ID,
            "api_key": key, "num": 100, "start": start, "hl": "en",
        })
        with urllib.request.urlopen(f"https://serpapi.com/search.json?{q}", timeout=60) as r:
            d = json.load(r)
        if "error" in d:
            raise RuntimeError(d["error"])
        if total is None:
            table = d["cited_by"]["table"]
            total = table[0]["citations"]["all"]
            for row in table[1:]:
                for k, v in row.items():
                    idx[k] = v.get("all")
        arts = d.get("articles", [])
        for a in arts:
            papers.append((a.get("title", ""), (a.get("cited_by") or {}).get("value") or 0))
        if len(arts) < 100:
            break
        start += 100
    return total, papers, idx


def from_scholarly():
    from scholarly import scholarly
    a = scholarly.search_author_id(SCHOLAR_ID)
    a = scholarly.fill(a, sections=["basics", "indices", "publications"])
    papers = [(p["bib"].get("title", ""), p.get("num_citations", 0)) for p in a["publications"]]
    idx = {"h_index": a.get("hindex"), "i10_index": a.get("i10index")}
    return a["citedby"], papers, idx


def badge(label, message):
    return {"schemaVersion": 1, "label": label, "message": message,
            "color": "4285F4", "namedLogo": "googlescholar", "logoColor": "white"}


def main():
    key = os.environ.get("SERPAPI_KEY", "").strip()
    try:
        total, papers, idx = from_serpapi(key) if key else from_scholarly()
    except Exception as e:
        if key:
            print(f"SerpAPI failed ({e}); trying scholarly", file=sys.stderr)
            total, papers, idx = from_scholarly()
        else:
            raise

    if not total or not papers:
        sys.exit("No data returned; keeping old badges.")

    os.makedirs("dist", exist_ok=True)
    json.dump(badge("Citations", str(total)), open("dist/total.json", "w"))
    print("total:", total)
    for k, label in [("h_index", "h-index"), ("i10_index", "i10-index")]:
        if idx.get(k) is not None:
            json.dump(badge(label, str(idx[k])), open(f"dist/{k.replace('_', '-')}.json", "w"))
            print(label, idx[k])

    for name, words in PAPERS.items():
        cites = None
        for title, c in papers:
            t = norm(title)
            if all(w in t for w in words):
                cites = max(cites or 0, int(c or 0))
        msg = f"{cites} citations" if cites else "new"
        json.dump(badge("Google Scholar", msg), open(f"dist/{name}.json", "w"))
        print(f"{name}: {msg}")


if __name__ == "__main__":
    main()
