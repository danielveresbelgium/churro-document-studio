# Churro Document Studio 0.2.0

First standalone Windows source release. Studio now runs from its own Python environment. Choose an independent Churro interpreter and local model in Settings. Existing format-1 projects can be copied into the new Projects folder. Keep source images in place and retain the original installation until you have verified your project copies.

The release preserves the English and Dutch editor, PDF/image viewer, automatic and manual segmentation, live XML, table corrections, region links, verification status, recovery and exports. The graph worker and cache logic are included in Studio. No patch to Churro is required.

## Six-line comparison

Windows 11, RTX 5060 Ti 16 GB, Python 3.13.13, Churro OCR 0.3.0, PyTorch 2.11.0+cu128, CUDA 12.8, Transformers 5.27.1. Same unrotated 1,286 × 444 RGB crop, greedy decoding and [checkpoint](architecture.md) in both profiles. Private source and outputs are excluded.

| Run | BF16 profile | Decode seconds | Tokens/s | Peak MiB |
| --- | --- | ---: | ---: | ---: |
| Standalone 1 | Standard | 48.98 | 15.37 | 7,338 |
| Standalone 1 | CUDA Graphs | 17.41 | 43.26 | 7,338 |
| Standalone 2 | Standard | 68.93 | 10.92 | 7,338 |
| Standalone 2 | CUDA Graphs | 17.45 | 43.15 | 7,338 |

Each run used a fresh worker with live XML. Speed uses 753 intervals between 754 token arrivals, excluding model load and time to first token. Peak memory is the PyTorch allocation counter. Earlier two-run reference rates were 15.98 and 42.09 tokens/s with a separate Studio result of 42.6 and a series peak of 7,348 MiB. Standard varied considerably. The cause was not isolated. All four outputs matched the prior XML byte for byte. Equality does not establish historical accuracy or guarantee performance on other documents.

## Limitations

Only the configuration above was verified. Standard still needs CUDA and BF16. The graph path depends on specific library internals. Automatic cuts can cross text. Verify every row against the scan. The model requires a separate license and is never bundled. See the [installation guide](../README.md) and [notices](../THIRD_PARTY_NOTICES.md).
