"""Build the arXiv source zip from the arxiv build of build.py.
Usage: python3 make_arxiv_zip.py BUILD_DIR OUT.zip   (BUILD_DIR is the folder given to build.py)
Ships only the files that build read, with LaTeX comments removed (arXiv publishes the source), recompiles the staged copy without
bibtex, and stops unless its text is identical to the original build."""
import re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
SRC, ZIP = Path(sys.argv[1]).resolve() / "arxiv", Path(sys.argv[2]).resolve()
LIT = re.compile(r"\\begin\{(PromptBox\w*|tcblisting|lstlisting|verbatim)\*?\}")
def strip(t):
    out, env = [], None
    for line in t.splitlines():
        if env:
            out.append(line); env = None if f"\\end{{{env}}}" in line else env; continue
        b = LIT.search(line); m = re.search(r"(?<!\\)%", line)
        if b and (not m or b.start() < m.start()):
            out.append(line); env = None if f"\\end{{{b[1]}}}" in line else b[1]; continue
        if m is None: out.append(line)
        elif line[:m.start()].strip(): out.append(line[:m.start() + 1])
    return "\n".join(out) + "\n"
def text(pdf): return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
names = {"main.tex", "main.bbl"}
for l in (SRC / "main.fls").read_text(errors="ignore").splitlines():
    p = re.sub(r"^\./", "", l[6:].strip()) if l.startswith("INPUT ") else ""
    if p and not p.startswith("/") and Path(p).suffix not in {".aux", ".out", ".listing", ".toc"} and (SRC / p).is_file(): names.add(p)
with tempfile.TemporaryDirectory() as tmp:
    st = Path(tmp)
    for n in sorted(names):
        (st / n).parent.mkdir(parents=True, exist_ok=True)
        if n.endswith(".tex"): (st / n).write_text(strip((SRC / n).read_text(encoding="utf-8")), encoding="utf-8")
        else: shutil.copy2(SRC / n, st / n)
    for _ in range(3): subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"], cwd=st, capture_output=True, check=True)
    assert text(st / "main.pdf") == text(SRC / "main.pdf"), "the stripped source renders differently"
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(names): z.write(st / n, n)
print(ZIP.name, f"{ZIP.stat().st_size / 1e6:.2f} MB,", len(names), "files; text identical to the build")
