"""Copy the 12 mapping files from the Python package into web/data/ as small
JavaScript files, so the website can load them even when index.html is opened
straight from disk (browsers block fetch() of local files).

Run from the project folder after any mapping file changes:
    python web/build_data.py
The mapping files themselves are only read, never changed.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "src", "cross_annotator", "data")
OUT = os.path.join(HERE, "data")


def main():
    os.makedirs(OUT, exist_ok=True)
    count = 0
    for seq_type in ("16S", "WGS"):
        folder = os.path.join(SOURCE, seq_type)
        for name in sorted(os.listdir(folder)):
            if not name.endswith((".csv", ".tsv")):
                continue
            with open(os.path.join(folder, name), "r", encoding="utf-8", newline="") as handle:
                text = handle.read()
            key = f"{seq_type}/{name}"
            js_name = f"{seq_type}_{os.path.splitext(name)[0]}.js"
            with open(os.path.join(OUT, js_name), "w", encoding="utf-8", newline="\n") as handle:
                handle.write("window.CROSS_ANNOTATOR_DATA = window.CROSS_ANNOTATOR_DATA || {};\n")
                handle.write(f"window.CROSS_ANNOTATOR_DATA[{json.dumps(key)}] = {json.dumps(text)};\n")
            count += 1
            print(f"  {key} -> data/{js_name}")
    print(f"Wrote {count} mapping files to {OUT}")
    return 0 if count == 12 else 1


if __name__ == "__main__":
    sys.exit(main())
