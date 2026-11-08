#!/usr/bin/env python3
"""候補の一次情報(arXiv / GitHub / Hugging Face)を一括で取り、検証の材料をファイルに揃える。

使い方:
  python verify_candidates.py candidates.txt --out DIR

candidates.txt は1行1件(# 以降はコメント):
  arxiv 2505.16862
  github wang-chaoyang/par
  hf chaoyangw/par
  hfdata Insta360-Research/Matterport3D_polished

出力(DIR の下):
  arxiv.json   id -> title, authors, published(v1), updated, comment(採択会議), journal_ref, abstract
  github.json  repo -> SPDX, created/pushed, stars, archived, ルートのライセンス系ファイル, README の制限文言と重みのリンク
  hf.json      model -> cardData の license / license_name / license_link / base_model, gated, 重みファイル, README の制限文言
  github/<owner>__<repo>/ と hf/<org>__<name>/ に LICENSE 本文と README を保存する
  summary.md   上の要点を表にしたもの(まずこれを読む)

ここで取るのは素性の事実だけで、判定はしない。LICENSE 本文と README の追加条項は、保存したファイルを
必ず自分で読む(references/license-check.md)。GitHub の SPDX 表示や HF の license タグは判定に使わない。
GitHub は `gh`(認証済み)があれば使い、無ければ環境変数 GITHUB_TOKEN 付きの API を使う。
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "deep-research-verify/1.0"}
RESTRICT = re.compile(r"non-?commercial|research (only|purpose|use)|academic (use|only)|not .{0,20}commercial|"
                      r"for evaluation|contact .{0,30}licen|patent|commercial use|license|licence|商用", re.I)
WEIGHT_LINK = re.compile(r"https?://[^\s)\]>\"']*(huggingface\.co|drive\.google|dropbox|sharepoint|onedrive|"
                         r"modelscope|baidu|releases/download|zenodo|figshare)[^\s)\]>\"']*", re.I)
COMING = re.compile(r"coming soon|to be released|will (be )?release|will be (made )?(public|available)|"
                    r"code (is )?coming|TODO", re.I)
WEIGHT_EXT = (".safetensors", ".bin", ".ckpt", ".pth", ".pt", ".onnx", ".gguf")


def get(url, headers=None, tries=3, timeout=60):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 502, 503) and i < tries - 1:
                time.sleep(10 * (i + 1))
                continue
            return e.code, b""
        except Exception:
            if i < tries - 1:
                time.sleep(3)
                continue
            return 0, b""
    return 0, b""


def grep(text, pat, limit=12):
    hits = []
    for ln in text.splitlines():
        if pat.search(ln):
            hits.append(ln.strip()[:240])
        if len(hits) >= limit:
            break
    return hits


# ---------------- arXiv (id_list で一括。レート制限が厳しいので1プロセスから直列に叩く)
def arxiv_batch(ids):
    out = {}
    for k in range(0, len(ids), 40):
        chunk = ids[k:k + 40]
        st, body = get("https://export.arxiv.org/api/query?id_list=" + ",".join(chunk) + "&max_results=100", tries=4)
        s = body.decode("utf-8", "replace")
        for e in re.findall(r"<entry>(.*?)</entry>", s, re.S):
            m = re.search(r"<id>http://arxiv.org/abs/(.*?)</id>", e)
            if not m:
                continue
            aid = re.sub(r"v\d+$", "", m.group(1))
            g = lambda t: re.sub(r"\s+", " ", (re.search(rf"<{t}[^>]*>(.*?)</{t}>", e, re.S) or [None, ""])[1]).strip()
            com = re.search(r"<arxiv:comment[^>]*>(.*?)</arxiv:comment>", e, re.S)
            jr = re.search(r"<arxiv:journal_ref[^>]*>(.*?)</arxiv:journal_ref>", e, re.S)
            out[aid] = dict(title=g("title"), authors=re.findall(r"<name>(.*?)</name>", e),
                            published=g("published")[:10], updated=g("updated")[:10],
                            comment=re.sub(r"\s+", " ", com.group(1)).strip() if com else "",
                            journal_ref=re.sub(r"\s+", " ", jr.group(1)).strip() if jr else "",
                            abstract=g("summary"), url=f"https://arxiv.org/abs/{aid}",
                            code_links=re.findall(r"https?://github\.com/[\w.-]+/[\w.-]+", g("summary") + " " +
                                                  (com.group(1) if com else "")))
        missing = [i for i in chunk if i not in out]
        for i in missing:
            out[i] = {"error": f"not returned by arXiv API (HTTP {st})"}
        time.sleep(3.5)
    return out


# ---------------- GitHub
HAVE_GH = shutil.which("gh") is not None and subprocess.run(["gh", "auth", "status"], capture_output=True).returncode == 0
TOKEN = os.environ.get("GITHUB_TOKEN")


def gh_api(path):
    if HAVE_GH:
        r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None
    hdr = {"Accept": "application/vnd.github+json", **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})}
    st, body = get("https://api.github.com/" + path.lstrip("/"), headers=hdr)
    return json.loads(body) if st == 200 else None


def gh_file(repo, path):
    d = gh_api(f"repos/{repo}/contents/{urllib.parse.quote(path)}")
    if isinstance(d, dict) and d.get("content"):
        return base64.b64decode(d["content"]).decode("utf-8", "replace")
    return None


def github_one(repo, outdir):
    meta = gh_api(f"repos/{repo}")
    if not meta:
        return repo, {"error": "not found or API failed"}
    full = meta.get("full_name", repo)
    d = os.path.join(outdir, "github", full.replace("/", "__"))
    os.makedirs(d, exist_ok=True)
    root = gh_api(f"repos/{full}/contents") or []
    lic_files = [x["name"] for x in root if isinstance(x, dict) and re.search(r"licen|copying|notice|terms|legal", x["name"], re.I)]
    for f in lic_files:
        t = gh_file(full, f)
        if t is not None:
            open(os.path.join(d, f.replace("/", "_") + ".txt"), "w").write(t)
    # サブディレクトリの LICENSE も一覧にする(third_party など)
    tree = gh_api(f"repos/{full}/git/trees/HEAD?recursive=1") or {}
    sub_lic = [x["path"] for x in tree.get("tree", []) if re.search(r"(^|/)(licen[cs]e|copying)", x["path"], re.I)
               and "/" in x["path"]][:20]
    readme = gh_api(f"repos/{full}/readme")
    rtext = base64.b64decode(readme["content"]).decode("utf-8", "replace") if readme and readme.get("content") else ""
    open(os.path.join(d, "README.md"), "w").write(rtext)
    lic = meta.get("license") or {}
    return repo, dict(full_name=full, url=meta.get("html_url"), spdx=lic.get("spdx_id"), license_name=lic.get("name"),
                      created=(meta.get("created_at") or "")[:10], pushed=(meta.get("pushed_at") or "")[:10],
                      stars=meta.get("stargazers_count"), open_issues=meta.get("open_issues_count"),
                      archived=meta.get("archived"), fork=meta.get("fork"), license_files=lic_files,
                      sub_licenses=sub_lic, readme_restrictions=grep(rtext, RESTRICT),
                      weight_links=sorted(set(m.group(0) for m in WEIGHT_LINK.finditer(rtext)))[:15],
                      coming_soon=grep(rtext, COMING, 5), readme_bytes=len(rtext), saved=d)


# ---------------- Hugging Face
def hf_one(mid, outdir, kind="models"):
    st, body = get(f"https://huggingface.co/api/{kind}/{mid}")
    if st != 200:
        return mid, {"error": f"HTTP {st}" + (" (存在しない・非公開・削除の可能性)" if st in (401, 404) else "")}
    m = json.loads(body)
    cd = m.get("cardData") or {}
    files = [s["rfilename"] for s in m.get("siblings", [])]
    d = os.path.join(outdir, "hf", mid.replace("/", "__"))
    os.makedirs(d, exist_ok=True)
    pre = "datasets/" if kind == "datasets" else ""
    st2, rb = get(f"https://huggingface.co/{pre}{mid}/raw/main/README.md")
    rtext = rb.decode("utf-8", "replace") if st2 == 200 else ""
    open(os.path.join(d, "README.md"), "w").write(rtext)
    for f in files:
        if re.search(r"(^|/)(licen[cs]e|notice|use[_-]?policy)[^/]*$", f, re.I) and not f.lower().endswith(".pdf"):
            st3, lb = get(f"https://huggingface.co/{pre}{mid}/raw/main/{urllib.parse.quote(f)}")
            if st3 == 200:
                open(os.path.join(d, f.replace("/", "_") + ".txt"), "wb").write(lb)
    return mid, dict(url=f"https://huggingface.co/{pre}{mid}", license=cd.get("license"),
                     license_name=cd.get("license_name"), license_link=cd.get("license_link"),
                     base_model=cd.get("base_model"), gated=m.get("gated"), private=m.get("private"),
                     downloads_30d=m.get("downloads"), likes=m.get("likes"), created=(m.get("createdAt") or "")[:10],
                     last_modified=(m.get("lastModified") or "")[:10], pipeline_tag=m.get("pipeline_tag"),
                     weight_files=[f for f in files if f.endswith(WEIGHT_EXT)][:12],
                     n_weight_files=sum(f.endswith(WEIGHT_EXT) for f in files),
                     license_files=[f for f in files if re.search(r"licen[cs]e|notice|policy", f, re.I)],
                     readme_restrictions=grep(re.sub(r"^---.*?---", "", rtext, flags=re.S), RESTRICT), saved=d)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("candidates")
    ap.add_argument("--out", default="verify_out")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    want = {"arxiv": [], "github": [], "hf": [], "hfdata": []}
    for ln in open(a.candidates, encoding="utf-8"):
        ln = ln.split("#", 1)[0].strip()
        if not ln:
            continue
        kind, _, ident = ln.partition(" ")
        ident = ident.strip().rstrip("/")
        ident = re.sub(r"^https?://(github\.com|huggingface\.co|arxiv\.org/abs)/", "", ident)
        if kind not in want:
            print(f"skip unknown kind: {ln}", file=sys.stderr)
            continue
        if ident not in want[kind]:
            want[kind].append(ident)

    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        fut_arxiv = ex.submit(arxiv_batch, want["arxiv"]) if want["arxiv"] else None
        gh_res = list(ex.map(lambda r: github_one(r, a.out), want["github"]))
        hf_res = list(ex.map(lambda m: hf_one(m, a.out), want["hf"]))
        hfd_res = list(ex.map(lambda m: hf_one(m, a.out, "datasets"), want["hfdata"]))
        ax = fut_arxiv.result() if fut_arxiv else {}
    gh = dict(gh_res)
    hf = dict(hf_res + hfd_res)
    json.dump(ax, open(os.path.join(a.out, "arxiv.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(gh, open(os.path.join(a.out, "github.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(hf, open(os.path.join(a.out, "hf.json"), "w"), ensure_ascii=False, indent=1)

    L = ["# 検証の材料(事実のみ。判定は保存した LICENSE / README を読んで自分で行う)", ""]
    if ax:
        L += ["## arXiv", "", "| id | v1 | 最新 | タイトル | 第一著者 | コメント(採択など) |", "|---|---|---|---|---|---|"]
        for k, v in ax.items():
            if "error" in v:
                L.append(f"| {k} | — | — | {v['error']} | | |")
            else:
                L.append(f"| {k} | {v['published']} | {v['updated']} | {v['title'][:70]} | "
                         f"{(v['authors'] or ['—'])[0]}{' ほか' if len(v['authors']) > 1 else ''} | {v['comment'][:80]} |")
        L.append("")
    if gh:
        L += ["## GitHub", "", "| repo | SPDX(参考) | ルートのライセンス系 | 作成 | 最終push | ★ | 重みのリンク | 未公開の予告 |",
              "|---|---|---|---|---|---|---|---|"]
        for k, v in gh.items():
            if "error" in v:
                L.append(f"| {k} | {v['error']} | | | | | | |")
                continue
            L.append(f"| {v['full_name']} | {v['spdx']} | {', '.join(v['license_files']) or 'なし'}"
                     f"{' / サブ: ' + str(len(v['sub_licenses'])) if v['sub_licenses'] else ''} | {v['created']} | {v['pushed']} | "
                     f"{v['stars']} | {len(v['weight_links'])}件 | {'あり' if v['coming_soon'] else ''} |")
        L.append("")
    if hf:
        L += ["## Hugging Face", "", "| model | license(参考) | base_model | gated | 重みファイル | DL/30日 | 作成 | 更新 |",
              "|---|---|---|---|---|---|---|---|"]
        for k, v in hf.items():
            if "error" in v:
                L.append(f"| {k} | {v['error']} | | | | | | |")
                continue
            lic = v["license"] if v["license"] != "other" else f"other: {v['license_name']}"
            L.append(f"| {k} | {lic} | {v['base_model']} | {v['gated']} | {v['n_weight_files']} | {v['downloads_30d']} | "
                     f"{v['created']} | {v['last_modified']} |")
        L.append("")
    L.append(f"所要 {time.time() - t0:.0f} 秒。詳細は arxiv.json / github.json / hf.json、本文は github/ と hf/ の下。")
    open(os.path.join(a.out, "summary.md"), "w").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
