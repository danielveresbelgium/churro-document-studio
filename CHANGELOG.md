# Changelog

## 0.3.0 — 2026-12-13

- Add live brightness, contrast and sharpening with numeric input, editable presets and before/after comparison.
- Preview in a background worker while retaining zoom, position and selections.
- Save adjustments per page with undo and redo. Use full-resolution results for OCR, segmentation and export.

## 0.2.1 — 2026-12-13

- First public GitHub release with updated performance notes.
- Add per-page automatic, manual and reference-line deskew, optional grid, interactive crop and border detection.
- Save non-destructive image history, support undo, redo, reset and export to a new PNG.
- Use processed pages for OCR and segmentation. Keep original transcript coordinates and flag earlier image versions for review.

- Default to English in Studio and first-run settings while respecting saved language choices.
- Show a crosshair in selection mode. Outside OCR, Escape cancels an unfinished rectangle and restores panning.

- Fix deleted settings fields and keep form dialogs alive while their values are read.
- Stop an in-progress connection check before its settings controls are released.
- Switch Dutch and English immediately without resetting the document, edits or OCR worker.

## 0.2.0 — 2026-12-13

- Separate Studio installation, user data and backend interpreter.
- Add first-run detection, manual model and cache settings and a local connection check.
- Preserve graph decoding and add a Standard retry for interrupted graph jobs.
- Keep project format 1, bilingual review tools and segment exports.
- Add synthetic examples and Windows CPU checks.

## 0.1.1

Local installation with segmentation, live XML, resident model and optimized BF16 decoding.
