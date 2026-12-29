"""Build the paper from one source. Usage: python3 build.py OUT_DIR
Writes OUT_DIR/{arr,arxiv,marked}/main.pdf:
  arr    anonymous ARR review copy, no revision marks
  arxiv  preprint with the author block, no revision marks
  marked preprint with the revision marks in red"""
import re, shutil, subprocess, sys, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]).resolve()
MODES = ("arr", "arxiv", "marked")
def edit(p, pairs):
    t = p.read_text(encoding="utf-8")
    for a, b in pairs:
        assert a in t, (p, a)
        t = t.replace(a, b)
    p.write_text(t, encoding="utf-8")
def prepare(mode, d):  # every change is made on the copy; the paper source stays as it is
    if mode != "marked": edit(d / "macros.tex", [("\\showrvtrue", "\\showrvfalse")])
    if mode == "arr":
        t = (d / "main.tex").read_text(encoding="utf-8"); end = "haznitrama@kaist.ac.kr}\n}"
        i = t.index("\\author{%"); j = t.index(end) + len(end)
        (d / "main.tex").write_text(t[:i] + "\\author{Anonymous ACL submission}" + t[j:], encoding="utf-8")
        edit(d / "main.tex", [("\\usepackage[preprint]{acl}", "\\pdfsuppressptexinfo=-1 % figure metadata holds the author's name\n\\pdfinfoomitdate=1 % the build date shows the time zone\n\\usepackage[review]{acl}"),
                              ("\\input{sections/07b_conclusion}\n\\clearpage\n", "\\input{sections/07b_conclusion}\n")])
        edit(d / "appendix/I_human_calibration_detail.tex", [("the KAIST Institutional Review Board (KAISTIRB-2026-208)", "an institutional review board, with details withheld for anonymous review"),
              ("received 50,000 KRW for", "received an amount about equal to 37 USD for")])  # 1,339 KRW per USD on 2026-12-29
def check_anonymous(pdf):  # looks in the page text and in every decompressed PDF stream (links, metadata, embedded figures)
    raw = pdf.read_bytes(); parts = [raw, subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, check=True).stdout]
    for m in re.finditer(rb"stream\r?\n", raw):
        try: parts.append(zlib.decompressobj().decompress(raw[m.end():]))
        except zlib.error: pass
    hits = {m.group(0) for p in parts for m in re.finditer(rb"(?i)faiz|haznitrama|ghifari|alice oh|kaist|2026-208|KRW|PTEX\.InfoDict|/CreationDate", p)}
    assert not hits, f"identifying details in {pdf}: {hits}"
def build(mode):
    d = OUT / mode
    shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    for n in ["main.tex", "macros.tex", "acl.sty", "acl_natbib.bst", "custom.bib"]: shutil.copy2(HERE / n, d / n)
    for n in ["sections", "appendix", "tables", "figures"]: shutil.copytree(HERE / n, d / n)
    prepare(mode, d)
    r = subprocess.run(["latexmk", "-pdf", "-interaction=nonstopmode", "main.tex"], cwd=d, capture_output=True, text=True, errors="ignore")
    log = (d / "main.log").read_text(errors="ignore")
    bad = [l for l in log.splitlines() if l.startswith("!") or "undefined" in l.lower() or "Overfull" in l]
    if mode == "arr": check_anonymous(d / "main.pdf")
    return mode, r.returncode, bad
if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        for mode, rc, bad in ex.map(build, MODES): print(mode, "exit", rc, *bad[:12], sep="\n  ")
