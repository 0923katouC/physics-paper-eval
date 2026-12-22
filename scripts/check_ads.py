"""Validate classic five-character bibstems against the public ADS directory."""
from html import unescape
import argparse
import re
from pathlib import Path
from urllib.request import urlopen

from paper_eval.catalog import DATA, CATALOG, JOURNALS, write

URL = "https://adsabs.harvard.edu/abs_doc/journals1.html"


def verify(path, target):
    if not path.exists():
        with urlopen(URL, timeout=60) as response:
            path.write_bytes(response.read())
    codebook = dict(re.findall(r"setfields\('([^']+)'\);.*?</a>\s*(.+)", path.read_text(encoding="utf8")))
    found = []
    for j in JOURNALS:
        key = CATALOG[j]["bibstem"].ljust(5, ".")
        if key not in codebook:
            raise ValueError(f"code not found in ADS: {j}, {key}")
        found.append(dict(journal=j, ads_code=key, directory_name=unescape(codebook[key].strip())))
    write(target, found)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cached_html", type=Path)
    verify(p.parse_args().cached_html, DATA / "ads_directory.csv")
