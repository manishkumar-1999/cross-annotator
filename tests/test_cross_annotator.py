import os

import pandas as pd
import pytest

from cross_annotator import cli, core, registry

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(HERE, "..", "examples")


def write_csv(path, text):
    path.write_text(text, encoding="utf-8")
    return str(path)


# ---------- registry ----------

@pytest.mark.parametrize("key", sorted(registry.MAPPING_FILES))
def test_every_mapping_file_loads(key):
    mapping = core.load_mapping(*key)
    assert len(mapping.exact) > 100
    assert all(source and target for source, target in mapping.exact.items())


def test_all_six_directions_per_seq_type():
    for seq_type, dbs in registry.DATABASES.items():
        pairs = {(s, t) for s in dbs for t in dbs if s != t}
        found = {(s, t) for (st, s, t) in registry.MAPPING_FILES if st == seq_type}
        assert pairs == found


def test_database_names_ignore_case():
    assert registry.normalise_seq_type("wgs") == "WGS"
    assert registry.normalise_db("16S", "rdp_11.2") == "RDP_11.2"
    assert registry.normalise_db("WGS", "K2") == "k2"


def test_wrong_seq_type_for_database_gives_hint():
    with pytest.raises(ValueError, match="did you mean -seq_type WGS"):
        registry.normalise_db("16S", "k2")


def test_same_source_and_target_rejected():
    with pytest.raises(ValueError, match="same"):
        registry.mapping_file("16S", "SILVA", "SILVA")


# ---------- conversion ----------

def make_mapping(pairs, seq_type="16S"):
    exact = dict(pairs)
    return core.Mapping(seq_type, "A", "B", "test.csv", exact,
                        {k.lower(): v for k, v in exact.items()})


def test_flowchart_example():
    """The worked example from Cross_Annotator_Conversion_Flow.pdf."""
    df = pd.DataFrame(
        {"Species_A": [12, 0, 4], "Species_B": [0, 3, 1],
         "Species_C": [5, 0, 2], "Species_D": [0, 7, 0]},
        index=pd.Index(["S1", "S2", "S3"], name="Sample ID"),
    )
    mapping = make_mapping({"Species_A": "Species_X", "Species_B": "Species_Y",
                            "Species_C": "Species_Y", "Species_D": "Species_D"})
    out, report = core.convert(df, mapping)

    assert list(out.columns) == ["Species_X", "Species_Y", "Species_D"]
    assert out["Species_X"].tolist() == [12, 0, 4]
    assert out["Species_Y"].tolist() == [5, 3, 3]
    assert out["Species_D"].tolist() == [0, 7, 0]
    assert out.index.tolist() == ["S1", "S2", "S3"]

    assert report.n_input == 4
    assert report.n_found == 4
    assert report.count(core.CONVERTED) == 3
    assert report.n_merged_columns == 2 and len(report.merged) == 1
    assert report.n_output_columns == 3
    summary = core.format_summary(report)
    assert "Percentage converted      : 75.00%" in summary
    assert "Species_Y = Species_B + Species_C" in summary


def test_not_found_keeps_name():
    df = pd.DataFrame({"X": [1], "Unknown": [2]}, index=["S1"])
    out, report = core.convert(df, make_mapping({"X": "Y"}))
    assert list(out.columns) == ["Y", "Unknown"]
    assert report.count(core.NOT_FOUND) == 1


def test_case_only_difference_keeps_user_spelling():
    df = pd.DataFrame({"Enterococcus_faecalis": [1]}, index=["S1"])
    mapping = make_mapping({"enterococcus_faecalis": "enterococcus_faecalis"})
    out, report = core.convert(df, mapping)
    assert list(out.columns) == ["Enterococcus_faecalis"]
    assert report.count(core.CASE_ONLY) == 1
    assert report.count(core.CONVERTED) == 0
    summary = core.format_summary(report)
    assert "Case only (name kept)     : 1" in summary
    assert "Percentage converted      : 0.00%" in summary


def test_ignore_case_match_with_real_rename_is_converted():
    df = pd.DataFrame({"Propionibacterium_acnes": [1]}, index=["S1"])
    mapping = make_mapping({"propionibacterium_acnes": "Cutibacterium_acnes"})
    out, report = core.convert(df, mapping)
    assert list(out.columns) == ["Cutibacterium_acnes"]
    assert report.count(core.CONVERTED) == 1
    assert report.count_match("ignore_case") == 1


def test_converted_name_merges_with_existing_column():
    df = pd.DataFrame({"Old": [1, 2], "New": [10, 20]}, index=["S1", "S2"])
    out, report = core.convert(df, make_mapping({"Old": "New"}))
    assert list(out.columns) == ["New"]
    assert out["New"].tolist() == [11, 22]


def test_read_matrix_keeps_ids_and_duplicate_headers(tmp_path):
    path = write_csv(tmp_path / "m.csv", "id,A,A,B\n001,1,2,3\n002,4,5,6\n")
    df = core.read_matrix(path)
    assert df.index.tolist() == ["001", "002"]
    assert list(df.columns) == ["A", "A", "B"]


def test_read_matrix_tab_separated(tmp_path):
    path = write_csv(tmp_path / "m.tsv", "id\tA\tB\nS1\t1\t2\n")
    assert list(core.read_matrix(path).columns) == ["A", "B"]


def test_read_matrix_rejects_text_values(tmp_path):
    path = write_csv(tmp_path / "m.csv", "id,A,B\nS1,1,abc\n")
    with pytest.raises(core.InputError, match="non-numeric"):
        core.read_matrix(path)


# ---------- command line ----------

def test_cli_16s_example(tmp_path):
    out = tmp_path / "converted.csv"
    code = cli.main(["-seq_type", "16S", "-i", os.path.join(EXAMPLES, "example_16S_RDP_11.2.csv"),
                     "-source_db", "RDP_11.2", "-target_db", "SILVA", "-o", str(out)])
    assert code == 0
    df = pd.read_csv(out, index_col=0)
    assert df.shape == (4, 6)
    assert df["Bacillus_halotolerans"].tolist() == [3, 9, 0, 2]
    assert (tmp_path / "converted_summary.txt").exists()


def test_cli_default_output_name(tmp_path):
    src = os.path.join(EXAMPLES, "example_WGS_k2.csv")
    inp = tmp_path / "example_WGS_k2.csv"
    inp.write_bytes(open(src, "rb").read())
    assert cli.main(["-seq_type", "WGS", "-i", str(inp), "-source_db", "k2", "-target_db", "m3"]) == 0
    out = tmp_path / "example_WGS_k2_converted.csv"
    assert out.exists()
    assert (tmp_path / "example_WGS_k2_converted_summary.txt").exists()
    text = out.read_text()
    assert "0.06" in text and "0.060000000000000005" not in text


def test_cli_bad_database_exits_with_message(capsys):
    with pytest.raises(SystemExit):
        cli.main(["-seq_type", "16S", "-i", "x.csv", "-source_db", "RDP", "-target_db", "SILVA"])
    assert "SILVA, RDP_11.2, RDP_18" in capsys.readouterr().err


def test_cli_missing_input_file(tmp_path, capsys):
    code = cli.main(["-seq_type", "16S", "-i", str(tmp_path / "nope.csv"),
                     "-source_db", "SILVA", "-target_db", "RDP_18"])
    assert code == 1
    assert "not found" in capsys.readouterr().err
