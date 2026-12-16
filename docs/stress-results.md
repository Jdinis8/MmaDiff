# Notebook stress tests

## v1.2.0 · xAct

All 546 distinct notebooks passed conversion and insertion checks on Linux with
Python 3.10. Both text exports and Git diff renderings matched the baseline
for every notebook.

## v1.0.0 · xAct

All 546 distinct notebooks passed conversion and insertion tests on Linux
with Python 3.10. Compared with v0.5.0, 39 text exports changed. Of 30,389
input and code cells, three required whole-cell fingerprints and none required
partial fallbacks. Across all styles 576 cells required whole-cell fallbacks
and 1,855 contained partial fallbacks. These tests check rendering and stability.
They cannot establish mathematical equivalence.

## v0.5.0 · xAct

All 546 xAct notebooks passed the insertion and conversion checks on Linux
with Python 3.10. Eleven text exports changed from v0.4.0. The 30,389 input
and code cells still required only three graphic fingerprints and zero partial
fallbacks. Across all styles the counts were 576 whole-cell and 1,855 partial
fallbacks.

## v0.4.0 · xAct

All 546 distinct notebooks passed on Linux with Python 3.10, including
the insertion checks for both views. Formatting changed 117 text exports
compared with v0.3.0. Of 30,389 input and code cells, three graphics needed
whole-cell fingerprints and none needed a partial fallback. Across all
styles the counts remained at 576 whole-cell and 1,855 partial fallbacks.

## v0.3.0 · xAct

All 546 notebooks passed on Linux with Python 3.10. Of 30,389 input and
code cells, 3 required a whole-cell fingerprint (0.010%), down from 58.
All three were graphics. None of the input or code cells required a partial
box fallback. Across all styles, 576 cells needed a whole-cell fallback
and 1,855 contained unsupported nested boxes.

The text changed in 197 of the 546 exports compared with v0.2.0. Inserting
one new text cell preserved all subsequent content in both views. These
checks measure rendering coverage and diff stability, not mathematical accuracy.

## v0.2.0 · xAct

All 546 distinct xAct notebooks passed on Linux with Python 3.10. They
contained 89,841 cells or slots. Of 30,389 input and code cells, 58 (0.19%)
needed a fallback fingerprint. Use `--raw` to inspect those expressions.

Inserting a text cell at the start left the rest of each Git view and text
export unchanged. No raw `RowBox` or `GridBox` constructors leaked into either
view. The exporter omitted the expected number of saved results, print logs
and messages. All 401 usable cached outlines matched the parsed cell order.

## Earlier corpus

On December 13, 2026, MmaDiff converted 939 distinct notebooks (711 MB) on Linux with Python 3.10. The largest was PairwiseDensityHistogram.nb at 104 MB. The first run exposed three parser failures. After fixes for legacy literal boxes and template slots, all files produced Git textconv output.

| Notebook source | Files | Cells or slots | Input and Code cells |
| --- | ---: | ---: | ---: |
| xAct, including xTensor, xCoba and xPert | 546 | 89,841 | 30,389 |
| CUDALink | 150 | 9,246 | 1,910 |
| TriangleLink | 60 | 2,055 | 482 |
| MaTeX | 14 | 847 | 176 |
| JLink and NETLink | 22 | 297 | 90 |
| EDGRTC | 7 | 763 | 316 |
| Selected Wolfram reference notebooks | 6 | 3,260 | 1,017 |
| Other installed notebooks and templates | 134 | 7,842 | 381 |
| **Total** | **939** | **114,151** | **34,761** |

### Readability checks

Inserting a text cell at the beginning of each parsed notebook shifted every existing group path. For each of the 939 notebooks, the runner checked that Git textconv output after the new block remained byte-for-byte identical. The Git view contained no standalone `RowBox[` or `GridBox[` constructors. Package functions with names such as `FlattenRowBox` are still visible.

A separate Git test on a copy of SpinorsCPCNotebook.nb added one text cell.
The Git driver added its style label, the note and a blank line. No existing lines changed.

The generated tests change one term in a long sum and check that only its line changes. They also cover spinor contractions, covariant derivatives, xPert labels, embedded boxes, and changes to the meaning behind an identical display.

### Other checks

- The parser returned unique paths. All 719 usable cached outlines agreed with the cell count and sequence of styles. The other 220 files lacked a usable outline.

## Limits

These checks cover saved notebook structure and conversion. They do not execute packages, evaluate calculations, or verify mathematical equivalence or visual fidelity. Distinct installed versions can contribute different copies of a notebook. Files with identical bytes count once.

## Repeat locally

Install MmaDiff in the active Python environment, then run from the repository root.

```bash
python scripts/stress.py --edits --jobs 4 /path/to/xAct > stress.jsonl
```

The runner reads notebooks without modifying them. It also accepts `--files-from paths.txt` with one path per line. Use fewer workers to reduce peak memory. Each record includes the local file path, counts, fallback reasons, elapsed time and SHA-256 hashes of the Git view and text export. Check the file for private paths before sharing. A failed check returns a nonzero exit status.

The usual `python -m unittest discover -s tests` includes generated stress cases without requiring Mathematica or any third-party notebooks.
