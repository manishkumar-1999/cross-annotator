"""Allowed sequence types, database names and the mapping file for each conversion."""

SEQ_TYPES = ("16S", "WGS")

# The fixed list of database names users choose from (see the manual / README).
DATABASES = {
    "16S": ("SILVA", "RDP_11.2", "RDP_18"),
    "WGS": ("k2", "m3", "m4"),
}

DATABASE_LABELS = {
    "SILVA": "SILVA",
    "RDP_11.2": "RDP 11.2",
    "RDP_18": "RDP 18",
    "k2": "Kraken2",
    "m3": "MetaPhlAn 3",
    "m4": "MetaPhlAn 4",
}

# (seq_type, source_db, target_db) -> mapping file inside cross_annotator/data.
# Every file has two columns: left = name in the source, right = name in the target.
MAPPING_FILES = {
    ("16S", "RDP_11.2", "SILVA"): "16S/rdp11.2tosilva.csv",
    ("16S", "SILVA", "RDP_11.2"): "16S/silvatordp11.2.csv",
    ("16S", "RDP_11.2", "RDP_18"): "16S/rdp11.2tordp18.csv",
    ("16S", "RDP_18", "RDP_11.2"): "16S/rdp18tordp11.2.csv",
    ("16S", "RDP_18", "SILVA"): "16S/rdp18tosilva.csv",
    ("16S", "SILVA", "RDP_18"): "16S/silvatordp18.csv",
    ("WGS", "k2", "m3"): "WGS/k2_to_m3_ncbi_crossmap_d.tsv",
    ("WGS", "m3", "k2"): "WGS/m3_to_k2_ncbi_crossmap_d.tsv",
    ("WGS", "k2", "m4"): "WGS/k2_to_m4_ncbi_crossmap_d.tsv",
    ("WGS", "m4", "k2"): "WGS/m4_to_k2_ncbi_crossmap_d.tsv",
    ("WGS", "m3", "m4"): "WGS/m3_to_m4_ncbi_crossmap_s.tsv",
    ("WGS", "m4", "m3"): "WGS/m4_to_m3_ncbi_crossmap_s.tsv",
}


def normalise_seq_type(value):
    """Return the canonical sequence type ('16S' or 'WGS'), ignoring case."""
    for seq_type in SEQ_TYPES:
        if value.strip().lower() == seq_type.lower():
            return seq_type
    raise ValueError(
        f"unknown sequence type '{value}'. Choose one of: {', '.join(SEQ_TYPES)}"
    )


def normalise_db(seq_type, value):
    """Return the canonical database name for this sequence type, ignoring case."""
    allowed = DATABASES[seq_type]
    for name in allowed:
        if value.strip().lower() == name.lower():
            return name
    other = [s for s in SEQ_TYPES if s != seq_type][0]
    hint = ""
    if any(value.strip().lower() == n.lower() for n in DATABASES[other]):
        hint = f" ('{value}' is a {other} database; did you mean -seq_type {other}?)"
    raise ValueError(
        f"unknown {seq_type} database '{value}'. "
        f"Choose one of: {', '.join(allowed)}{hint}"
    )


def mapping_file(seq_type, source_db, target_db):
    """Return the relative path of the mapping file for this conversion."""
    if source_db == target_db:
        raise ValueError(
            f"source and target database are the same ({source_db}); nothing to convert"
        )
    return MAPPING_FILES[(seq_type, source_db, target_db)]
