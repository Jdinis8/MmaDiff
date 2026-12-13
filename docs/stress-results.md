# Notebook stress tests

On December 13, 2026, MmaDiff converted 939 distinct notebooks (711 MB) on Linux with Python 3.10. The largest was PairwiseDensityHistogram.nb at 104 MB. The first run exposed three parser failures. After fixes for legacy literal boxes and template slots, all files produced both Markdown and Git textconv output.

| Notebook source | Files | Cells or slots | Input and Code cells | Input and Code fallbacks |
| --- | ---: | ---: | ---: | ---: |
| xAct, including xTensor, xCoba and xPert | 546 | 89,841 | 30,389 | 58 |
| CUDALink | 150 | 9,246 | 1,910 | 181 |
| TriangleLink | 60 | 2,055 | 482 | 2 |
| MaTeX | 14 | 847 | 176 | 3 |
| JLink and NETLink | 22 | 297 | 90 | 1 |
| EDGRTC | 7 | 763 | 316 | 44 |
| Selected Wolfram reference notebooks | 6 | 3,260 | 1,017 | 252 |
| Other installed notebooks and templates | 134 | 7,842 | 381 | 40 |
| **Total** | **939** | **114,151** | **34,761** | **581** |

## Readability checks

Inserting a text cell at the beginning of each parsed notebook shifted every existing group path. For each of the 939 notebooks, the runner checked that both Markdown and Git textconv output after the new block remained byte-for-byte identical. Neither default view contained standalone `RowBox[` or `GridBox[` constructors. Package functions with names such as `FlattenRowBox` are still visible.

| Example | Cells | Previous cell fallbacks | Current cell fallbacks |
| --- | ---: | ---: | ---: |
| AdSPerturbations.nb | 79 | 8 | 2 |
| SpinorsCPCNotebook.nb | 289 | 27 | 1 |
| SymSpinDoc.nb (293-cell version) | 293 | 55 | 8 |

A separate Git test on a copy of SpinorsCPCNotebook.nb added one text cell. The Markdown diff added the note and a blank line. The Git driver also added the style label. Neither diff changed any existing lines. Previously the Markdown diff removed and re-added 27 numbered fallback headings.

The generated tests change one term in a long sum and check that only its line changes. They also cover spinor contractions, covariant derivatives, xPert labels, embedded boxes, and changes to the meaning behind an identical display.

## Other checks

- The parser returned unique paths. All 719 usable cached outlines agreed with the cell count and sequence of styles. The other 220 files lacked a usable outline.
- Each reported fallback had a matching source fingerprint in Markdown, in order. Filtering omitted the expected number of output cells.
- A local Git test with five package notebooks produced five Markdown files on the first sync, zero changes on the second, and one updated file after adding a text cell to one notebook.

## Limits

Across all styles, 15,707 entries (13.8%) needed a cell fallback. The most frequent reasons included stylesheet definitions, templates and unsupported interpretations. The number reported as unsupported tensors fell from 1,892 to 452. Among Input and Code cells, 581 (1.7%) needed a cell fallback. These counts exclude graphics fingerprints and compact placeholders inside otherwise readable cells. Use `--raw` to see fallback source.

These checks cover saved notebook structure and conversion. They do not execute packages, evaluate calculations, or verify mathematical equivalence or visual fidelity. Distinct installed versions can contribute different copies of a notebook. Files with identical bytes count once.

## Repeat locally

Install MmaDiff in the active Python environment, then run from the repository root.

```bash
python scripts/stress.py --edits --jobs 4 /path/to/Applications /path/to/OtherPackage > stress.jsonl
```

The runner reads notebooks without modifying them. It also accepts `--files-from paths.txt` with one path per line. Use fewer workers to reduce peak memory. Each record includes the local file path, counts, fallback reasons, elapsed time and SHA-256 hashes for both output formats. Check the file for private paths before sharing. A failed check returns a nonzero exit status.

The usual `python -m unittest discover -s tests` includes generated stress cases without requiring Mathematica or any third-party notebooks.
