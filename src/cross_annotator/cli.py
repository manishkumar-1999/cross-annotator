"""Command-line entry point: cross_annotator -seq_type ... -i ... -source_db ... -target_db ... [-o ...]"""

import argparse
import os
import sys
from datetime import datetime

from . import __version__, core, registry

EPILOG = """\
allowed database names:
  16S : SILVA, RDP_11.2, RDP_18
  WGS : k2 (Kraken2), m3 (MetaPhlAn 3), m4 (MetaPhlAn 4)

example:
  cross_annotator -seq_type 16S -i /path/abundance_matrix.csv -source_db RDP_11.2 -target_db SILVA -o converted.csv
"""


def build_parser():
    parser = argparse.ArgumentParser(
        prog="cross_annotator",
        description=(
            "Convert the species names (columns) of an abundance matrix from one "
            "taxonomy database to another. Columns that end up with the same name "
            "are summed into one column. A summary file is written next to the output."
        ),
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-seq_type", "--seq_type", required=True, metavar="{16S,WGS}",
        help="sequence type of the data: 16S or WGS",
    )
    parser.add_argument(
        "-i", "--input", required=True, metavar="INPUT",
        help="input abundance matrix CSV (rows = sample IDs, columns = species)",
    )
    parser.add_argument(
        "-source_db", "--source_db", required=True, metavar="DB",
        help="database the input species names come from",
    )
    parser.add_argument(
        "-target_db", "--target_db", required=True, metavar="DB",
        help="database to convert the species names to",
    )
    parser.add_argument(
        "-o", "--output", metavar="OUTPUT",
        help="output CSV (default: <input name>_converted.csv next to the input)",
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def default_output_path(input_path):
    folder, name = os.path.split(input_path)
    stem = os.path.splitext(name)[0]
    return os.path.join(folder, f"{stem}_converted.csv")


def summary_path_for(output_path):
    folder, name = os.path.split(output_path)
    stem = os.path.splitext(name)[0]
    return os.path.join(folder, f"{stem}_summary.txt")


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        seq_type = registry.normalise_seq_type(args.seq_type)
        source_db = registry.normalise_db(seq_type, args.source_db)
        target_db = registry.normalise_db(seq_type, args.target_db)
        registry.mapping_file(seq_type, source_db, target_db)
    except ValueError as err:
        parser.error(str(err))

    input_path = args.input
    output_path = args.output or default_output_path(input_path)
    if os.path.abspath(output_path) == os.path.abspath(input_path):
        parser.error("output file must be different from the input file")
    summary_path = summary_path_for(output_path)

    try:
        matrix = core.read_matrix(input_path)
        mapping = core.load_mapping(seq_type, source_db, target_db)
        converted, report = core.convert(matrix, mapping)

        out_dir = os.path.dirname(output_path)
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        core.write_matrix(converted, output_path)
        summary = core.format_summary(
            report,
            input_path=os.path.abspath(input_path),
            output_path=os.path.abspath(output_path),
            run_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )
        with open(summary_path, "w", encoding="utf-8") as handle:
            handle.write(summary)
    except (core.InputError, OSError) as err:
        print(f"cross_annotator: error: {err}", file=sys.stderr)
        return 1

    n = report.n_input
    print(f"Converted {source_db} -> {target_db} ({seq_type}) using {mapping.file_name}")
    print(
        f"  {n} input species: {report.count(core.CONVERTED)} converted, "
        f"{report.count(core.CASE_ONLY)} case only, "
        f"{report.count(core.UNCHANGED)} unchanged, {report.count(core.NOT_FOUND)} not found"
    )
    print(
        f"  {report.n_merged_columns} columns merged into {len(report.merged)}; "
        f"{report.n_output_columns} species in the output"
    )
    print(f"  Output : {os.path.normpath(output_path)}")
    print(f"  Summary: {os.path.normpath(summary_path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
