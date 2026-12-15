# Changelog

## 0.4.2 — 2026-12-15

- **Full page**, **Selection** and **Both parts** now stand out on the OCR toolbar with a muted green background, white labels and distinct hover and disabled states. Their size, position and actions stay the same.
- Document Restoration now has standard Windows controls to minimize, maximize, restore and close the window. It opens maximized the first time.
- Drag the title bar to move the restored window or drag its edges and corners to resize it. Scrollbars keep controls accessible in smaller windows. Studio remembers the window size, position and maximized state when you close it.
- Minimizing or resizing keeps your image, edits and settings in place while processing continues.

## 0.4.1 — 2026-12-14

- Add a double-click Windows updater for stable GitHub releases with explicit confirmation, SHA-256 verification, staging, backup and rollback.
- Include the updater in the Windows release ZIP and document one-time setup for older installations.
- Keep the existing OCR and restoration engines, model settings and acceleration unchanged.

## 0.4.0 — 2026-12-14

- Integrate local, non-generative document restoration with selective stain removal, text protection, profiles, brush masks, linked zoom and before/after comparison.
- Accept a restored page directly for OCR or return to the original. Save page settings, export derivatives and flag transcripts made from a different image version.
- Extend CUDA Graphs to 8,192 context positions while keeping full-resolution input and BF16.
- Animate single-job OCR progress and show completed segments for queues. Reserve 100% for successful completion.

On one 2,016 × 1,792 test page with a loaded model, increasing the CUDA Graphs limit from 4,096 to 8,192 context positions improved generation from **15.65 to 30.45 tokens/s (+94.6%)** on an NVIDIA RTX 5060 Ti with 16 GB VRAM. The XML was byte-identical. This measures decoding after the first token. Results depend on the document, hardware and software.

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
