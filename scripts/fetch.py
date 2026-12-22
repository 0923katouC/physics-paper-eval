"""Selected v1 PDFs only, from the arXiv/Kaggle public storage bucket.

python -m scripts.fetch WORK [--jobs 4] [--limit 10]
The input key is private until prediction lock. No paper identifiers on stdout.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import time
from urllib.request import urlopen
from urllib.error import HTTPError

from paper_eval.catalog import rows

BASE = "https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/"


def fetch(r, work):
    book = work / "pdf"
    blind, key = r["blind"], r["id"]
    pdf, txt, stamp = [book / (blind + ext) for ext in (".pdf", ".txt", ".json")]
    if stamp.exists() and pdf.exists() and txt.exists():
        return True
    url = f"{BASE}{key[:4]}/{key}v1.pdf"
    for t in range(4):
        try:
            with urlopen(url, timeout=120) as res:
                body = res.read()
                digest = res.headers.get("x-goog-hash", "")
                if not body.startswith(b"%PDF") or b"%%EOF" not in body[-4096:]:
                    raise ValueError("invalid PDF")
                if "md5=" in digest:
                    md5 = base64.b64encode(hashlib.md5(body, usedforsecurity=False).digest()).decode()
                    if "md5=" + md5 not in digest:
                        raise ValueError("transfer checksum")
            pdf.write_bytes(body)
            out = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), str(txt)],
                                 timeout=100, capture_output=True, check=True)
            stamp.write_text(json.dumps(dict(sha256=hashlib.sha256(body).hexdigest(),
                                              bytes=len(body), warnings=bool(out.stderr))))
            return True
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            status = str(getattr(exc, "code", type(exc).__name__))
            if isinstance(exc, HTTPError) and exc.code in (403, 404):
                break
            time.sleep(2**t)
    (book / f"{blind}.fail").write_text(status)
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--jobs", type=int, default=4, choices=range(1, 9))
    p.add_argument("--limit", type=int)
    a = p.parse_args()
    (a.work / "pdf").mkdir(exist_ok=True)
    sample = list(rows(a.work / "key.csv"))[:a.limit]
    with ThreadPoolExecutor(a.jobs) as pool:
        pending = [pool.submit(fetch, r, a.work) for r in sample]
        good = 0
        for n, future in enumerate(pending, 1):
            good += int(future.result())
            if n % 10 == 0 or n == len(sample):
                print(f"{n} attempts, {good} first versions available", flush=True)


if __name__ == "__main__":
    main()
