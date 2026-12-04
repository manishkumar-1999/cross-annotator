# Cross Annotator

Cross Annotator converts the species names in a microbiome abundance matrix from one taxonomy database to another. You give it a CSV file whose column names come from one database, for example RDP 11.2. It writes the same matrix with the names converted to another database, for example SILVA, plus a summary of what changed.

```
cross_annotator -seq_type 16S -i abundance_matrix.csv -source_db RDP_11.2 -target_db SILVA -o converted.csv
```

## Installation

Cross Annotator is a Python package that runs the same way on Windows, Linux and macOS. It needs Python 3.9 or later and pandas. The mapping files are built into the package, so you don't need to download anything else.

### Option A: conda, using the ready-built package

`dist/cross_annotator-0.1.1-py_0.conda` is already built. It works on Windows, Linux and macOS. Copy it to the computer, then run these commands in the Anaconda Prompt or a terminal:

```
conda create -n cross_annotator python pandas
conda activate cross_annotator
conda install dist/cross_annotator-0.1.1-py_0.conda
```

### Option A2: conda, building the package yourself

You need `conda-build`, which comes with Anaconda; with Miniconda, run `conda install conda-build` first. Then run this from this folder:

```
conda build conda-recipe
conda create -n cross_annotator -c local cross_annotator
conda activate cross_annotator
```

### Option B: pip

Run this from this folder, inside any Python environment:

```
pip install .
```

### Check the installation

```
cross_annotator --version
cross_annotator -h
```

## Usage

```
cross_annotator -seq_type <16S|WGS> -i <input.csv> -source_db <DB> -target_db <DB> [-o <output.csv>]
```

| Argument | Required | Meaning |
|---|---|---|
| `-seq_type` | yes | Sequence type of the data: `16S` or `WGS`. Chooses which set of mapping files to use. |
| `-i` | yes | Input abundance matrix (a full or relative path). |
| `-source_db` | yes | Database the input species names come from. |
| `-target_db` | yes | Database to convert the names to. |
| `-o` | no | Output CSV file. If you leave it out, the output is saved as `<input name>_converted.csv` in the input's folder. |

Each option also works with two dashes, for example `--seq_type` or `--input`.

### Allowed database names

Choose one of these names for `-source_db` and `-target_db`. Upper/lower case doesn't matter, so `silva`, `SILVA` and `Silva` all work.

| `-seq_type` | Database names |
|---|---|
| `16S` | `SILVA`, `RDP_11.2`, `RDP_18` |
| `WGS` | `k2` (Kraken2), `m3` (MetaPhlAn 3), `m4` (MetaPhlAn 4) |

If you give a name that isn't on this list, use a WGS name with `-seq_type 16S` (or the other way round), or give the same source and target, the tool stops and explains why.

### Examples

```
# 16S: RDP 11.2 -> SILVA
cross_annotator -seq_type 16S -i examples/example_16S_RDP_11.2.csv -source_db RDP_11.2 -target_db SILVA -o converted_SILVA.csv

# WGS: Kraken2 -> MetaPhlAn 3, with the default output name
cross_annotator -seq_type WGS -i examples/example_WGS_k2.csv -source_db k2 -target_db m3
```

## Input format

The input is a CSV file (a tab-separated file also works):

- **First column:** sample IDs, one row per sample. The header of this column can be anything.
- **Other columns:** one per species, named as in the source database.
- **Values:** counts or relative abundances. They must be numbers.

```
SampleID,Species_A,Species_B,Species_C,Species_D
S1,12,0,5,0
S2,0,3,0,7
S3,4,1,2,0
```

## What the tool does

1. Reads the matrix and takes its column names, which are the species names.
2. Picks the mapping file for `-seq_type`, `-source_db` and `-target_db` (see the list below).
3. Looks up each column name in the mapping file's left (source) column and replaces it with the name in the right (target) column.
   - It tries an exact match first. If there is none, it tries again ignoring upper/lower case. A match that is the same name with different case is counted as **case only**, and the column keeps the spelling from your input. A match that is a genuinely different name uses the target name as spelled in the mapping file.
   - **If a name is not in the mapping file, the column keeps its original name.** The summary lists these names.
4. **Merges duplicates.** If two or more columns end up with the same name, they are added together sample by sample into one column. So the output can have fewer columns than the input.
5. Writes the converted matrix (same samples, same layout) and a summary file.

Only the column names change. The sample IDs and the values stay the same, apart from columns that were merged.

## Output files

| File | Contents |
|---|---|
| `<output>.csv` | The converted abundance matrix. |
| `<output>_summary.txt` | Statistics about the conversion, saved next to the output. |

The summary contains:

- the source and target databases, the mapping file used, and the number of samples
- the number of input species (columns)
- how many were found in the mapping file, split into exact matches and matches ignoring case
- how many were converted to a new name, and the percentage converted
- how many were found with only a difference in upper/lower case ("case only": these keep the input spelling and are not counted as converted)
- how many were found with the same name in both databases
- how many were not found (these keep their names)
- how many columns were merged, and into how many
- the number of unique species in the output
- lists of every merged group, every converted name and every name that was not found
- a warning if two output names differ only in upper/lower case (these are not merged automatically)

Example (shortened):

```
Source -> target          : RDP_11.2 -> SILVA  (16S)
Mapping file              : rdp11.2tosilva.csv
Samples (rows)            : 4

Input species (columns)   : 8
Found in mapping file     : 7  (87.50%)
Converted to a new name   : 6
Case only (name kept)     : 0
Found, name unchanged     : 1
Not found (name kept)     : 1
Percentage converted      : 75.00%
Merged (same target name) : 4 columns -> 2
Output unique species     : 6

Merged columns (2)
----------------------------------------
Bacillus_halotolerans = Bacillus_axarquiensis + Bacillus_malacitensis
Terrisporobacter_mayombei = Clostridium_mayombei + Clostridium_metallolevans
```

## Mapping files

There are 12 built-in mapping files, in `src/cross_annotator/data/`. Each file has two columns: the left column is the name in the source database and the right column is the name in the target database.

| `-seq_type` | Source -> target | File |
|---|---|---|
| 16S | RDP_11.2 -> SILVA | `16S/rdp11.2tosilva.csv` |
| 16S | SILVA -> RDP_11.2 | `16S/silvatordp11.2.csv` |
| 16S | RDP_11.2 -> RDP_18 | `16S/rdp11.2tordp18.csv` |
| 16S | RDP_18 -> RDP_11.2 | `16S/rdp18tordp11.2.csv` |
| 16S | RDP_18 -> SILVA | `16S/rdp18tosilva.csv` |
| 16S | SILVA -> RDP_18 | `16S/silvatordp18.csv` |
| WGS | k2 -> m3 | `WGS/k2_to_m3_ncbi_crossmap_d.tsv` |
| WGS | m3 -> k2 | `WGS/m3_to_k2_ncbi_crossmap_d.tsv` |
| WGS | k2 -> m4 | `WGS/k2_to_m4_ncbi_crossmap_d.tsv` |
| WGS | m4 -> k2 | `WGS/m4_to_k2_ncbi_crossmap_d.tsv` |
| WGS | m3 -> m4 | `WGS/m3_to_m4_ncbi_crossmap_s.tsv` |
| WGS | m4 -> m3 | `WGS/m4_to_m3_ncbi_crossmap_s.tsv` |

The 16S files list nearly every species, including the many whose name is the same in both databases. The WGS files list only the species whose names differ, so with WGS data it's normal for many species to be "not found": those species already have the same name in both databases.

### Updating a mapping file

Replace the file in `src/cross_annotator/data/` and keep the same file name and format (two columns with a header row). Then reinstall the package. To add a new database, add its name to `DATABASES` and its files to `MAPPING_FILES` in `src/cross_annotator/registry.py`.

## Running the tests

```
pip install pytest
pytest tests
```
