"""Read an abundance matrix, rename its species columns with a mapping file,
merge columns that end up with the same name, and report what happened."""

import csv
from collections import OrderedDict
from dataclasses import dataclass, field
from importlib import resources

import pandas as pd
from pandas.api.types import is_numeric_dtype

from . import registry

# How each input column was handled.
CONVERTED = "converted"  # found in the mapping file, given a new name
CASE_ONLY = "case_only"  # target differs only in upper/lower case; user's spelling kept
UNCHANGED = "unchanged"  # found in the mapping file, name is the same in the target
NOT_FOUND = "not_found"  # not in the mapping file, original name kept


class InputError(Exception):
    """The input matrix cannot be used."""


@dataclass
class Mapping:
    seq_type: str
    source_db: str
    target_db: str
    file_name: str
    exact: dict
    ignore_case: dict  # lower-case source name -> target name (unambiguous only)


@dataclass
class ColumnResult:
    original: str
    new: str
    status: str
    match: str = ""  # "exact", "ignore_case" or "" when not found


@dataclass
class ConversionReport:
    mapping: Mapping
    n_samples: int
    columns: list
    merged: "OrderedDict[str, list]" = field(default_factory=OrderedDict)
    n_output_columns: int = 0

    def count(self, status):
        return sum(c.status == status for c in self.columns)

    def count_match(self, match):
        return sum(c.match == match for c in self.columns)

    @property
    def n_input(self):
        return len(self.columns)

    @property
    def n_found(self):
        return self.n_input - self.count(NOT_FOUND)

    @property
    def n_merged_columns(self):
        return sum(len(v) for v in self.merged.values())

    @property
    def case_only_duplicates(self):
        """Output names that differ only in upper/lower case (not merged)."""
        groups = OrderedDict()
        seen = set()
        for c in self.columns:
            if c.new not in seen:
                seen.add(c.new)
                groups.setdefault(c.new.lower(), []).append(c.new)
        return [names for names in groups.values() if len(names) > 1]


def _read_table(handle, delimiter):
    rows = [r for r in csv.reader(handle, delimiter=delimiter) if r]
    return rows[0], rows[1:]


def load_mapping(seq_type, source_db, target_db):
    """Load the mapping file for this conversion (names must already be canonical)."""
    rel_path = registry.mapping_file(seq_type, source_db, target_db)
    delimiter = "\t" if rel_path.endswith(".tsv") else ","
    ref = resources.files("cross_annotator").joinpath("data", *rel_path.split("/"))
    with ref.open("r", encoding="utf-8", newline="") as handle:
        _, rows = _read_table(handle, delimiter)

    exact = {}
    lower_targets = {}
    for row in rows:
        source, target = row[0].strip(), row[1].strip()
        exact.setdefault(source, target)
        lower_targets.setdefault(source.lower(), set()).add(target)

    # A lower-case key is only usable if it points to one target (ignoring case).
    ignore_case = {}
    for key, targets in lower_targets.items():
        if len({t.lower() for t in targets}) == 1:
            ignore_case[key] = sorted(targets)[0]

    return Mapping(
        seq_type=seq_type,
        source_db=source_db,
        target_db=target_db,
        file_name=rel_path.split("/")[-1],
        exact=exact,
        ignore_case=ignore_case,
    )


def _detect_delimiter(header_line):
    return "\t" if header_line.count("\t") > header_line.count(",") else ","


def read_matrix(path):
    """Read an abundance matrix: first column = sample IDs, other columns = species."""
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            first_line = handle.readline()
            if not first_line.strip():
                raise InputError(f"input file is empty: {path}")
            delimiter = _detect_delimiter(first_line)
            handle.seek(0)
            header = next(csv.reader(handle, delimiter=delimiter))
    except FileNotFoundError:
        raise InputError(f"input file not found: {path}") from None
    except UnicodeDecodeError:
        raise InputError(f"input file is not a UTF-8 text/CSV file: {path}") from None

    if len(header) < 2:
        raise InputError(
            "input must have a sample-ID column followed by at least one species column"
        )

    df = pd.read_csv(
        path,
        sep=delimiter,
        header=None,
        skiprows=1,
        dtype={0: str},
        encoding="utf-8-sig",
        skip_blank_lines=True,
    )
    if df.shape[1] != len(header):
        raise InputError(
            f"header has {len(header)} columns but the data rows have {df.shape[1]}"
        )

    df = df.set_index(0)
    df.index.name = header[0]
    # Assign names afterwards so duplicate species names in the input are kept as-is.
    df.columns = [name.strip() for name in header[1:]]

    bad = [name for name, dtype in zip(df.columns, df.dtypes) if not is_numeric_dtype(dtype)]
    if bad:
        shown = ", ".join(bad[:5]) + (" ..." if len(bad) > 5 else "")
        raise InputError(
            f"{len(bad)} species column(s) contain non-numeric values: {shown}"
        )
    return df


def convert(df, mapping):
    """Rename species columns using the mapping, summing columns that share a new name.

    Returns (converted DataFrame, ConversionReport).
    """
    columns = []
    for name in df.columns:
        if name in mapping.exact:
            new, match = mapping.exact[name], "exact"
        elif name.lower() in mapping.ignore_case:
            new, match = mapping.ignore_case[name.lower()], "ignore_case"
        else:
            columns.append(ColumnResult(name, name, NOT_FOUND))
            continue
        if new == name:
            status = UNCHANGED
        elif new.lower() == name.lower():
            # Same species, only the case differs: keep the user's spelling.
            new, status = name, CASE_ONLY
        else:
            status = CONVERTED
        columns.append(ColumnResult(name, new, status, match))

    # Group input column positions by their new name, keeping first-seen order.
    groups = OrderedDict()
    for position, result in enumerate(columns):
        groups.setdefault(result.new, []).append(position)

    series = []
    merged = OrderedDict()
    for new_name, positions in groups.items():
        if len(positions) == 1:
            s = df.iloc[:, positions[0]]
        else:
            s = df.iloc[:, positions].sum(axis=1, min_count=1)
            merged[new_name] = [columns[p].original for p in positions]
        series.append(s.rename(new_name))

    out = pd.concat(series, axis=1) if series else df.iloc[:, :0]
    out.columns = list(groups.keys())
    out.index.name = df.index.name

    report = ConversionReport(
        mapping=mapping,
        n_samples=len(df),
        columns=columns,
        merged=merged,
        n_output_columns=out.shape[1],
    )
    return out, report


def write_matrix(df, path):
    # 15 significant digits: drops binary noise from sums (0.05 + 0.01 -> 0.06).
    df.to_csv(path, index=True, index_label=df.index.name, float_format="%.15g")


def _pct(part, whole):
    return f"{100.0 * part / whole:.2f}%" if whole else "n/a"


def format_summary(report, input_path=None, output_path=None, run_time=None):
    m = report.mapping
    n = report.n_input
    lines = ["Cross Annotator summary", "=======================", ""]
    if run_time:
        lines.append(f"Date                      : {run_time}")
    if input_path:
        lines.append(f"Input file                : {input_path}")
    if output_path:
        lines.append(f"Output file               : {output_path}")
    lines += [
        f"Source -> target          : {m.source_db} -> {m.target_db}  ({m.seq_type})",
        f"Mapping file              : {m.file_name}",
        f"Samples (rows)            : {report.n_samples}",
        "",
        f"Input species (columns)   : {n}",
        f"Found in mapping file     : {report.n_found}  ({_pct(report.n_found, n)})",
        f"  - exact name match      : {report.count_match('exact')}",
        f"  - match ignoring case   : {report.count_match('ignore_case')}",
        f"Converted to a new name   : {report.count(CONVERTED)}",
        f"Case only (name kept)     : {report.count(CASE_ONLY)}",
        f"Found, name unchanged     : {report.count(UNCHANGED)}",
        f"Not found (name kept)     : {report.count(NOT_FOUND)}",
        f"Percentage converted      : {_pct(report.count(CONVERTED), n)}",
        f"Merged (same target name) : {report.n_merged_columns} columns -> "
        f"{len(report.merged)}",
        f"Output unique species     : {report.n_output_columns}",
    ]
    if report.count(CASE_ONLY):
        lines += [
            "",
            "Note: 'Case only' species have the same name in the target database, written",
            "with different upper/lower case. They keep the spelling used in the input.",
        ]
    if m.seq_type == "WGS":
        lines += [
            "",
            "Note: the WGS mapping files list only species whose names differ between",
            "the two databases. A species that is not found keeps its name.",
        ]

    if report.merged:
        lines += ["", f"Merged columns ({len(report.merged)})", "-" * 40]
        for new_name, originals in report.merged.items():
            lines.append(f"{new_name} = " + " + ".join(originals))

    case_dups = report.case_only_duplicates
    if case_dups:
        lines += [
            "",
            f"Warning: output names that differ only in upper/lower case ({len(case_dups)})",
            "-" * 40,
            "These were NOT merged. Check whether they are the same species.",
        ]
        lines += ["  ".join(names) for names in case_dups]

    converted = [c for c in report.columns if c.status == CONVERTED]
    if converted:
        lines += ["", f"Converted names ({len(converted)})", "-" * 40]
        for c in converted:
            note = "  (matched ignoring case)" if c.match == "ignore_case" else ""
            lines.append(f"{c.original} -> {c.new}{note}")

    not_found = [c for c in report.columns if c.status == NOT_FOUND]
    if not_found:
        lines += ["", f"Not found in mapping file, name kept ({len(not_found)})", "-" * 40]
        lines += [c.original for c in not_found]

    return "\n".join(lines) + "\n"
