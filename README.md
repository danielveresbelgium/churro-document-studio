# Churro Document Studio 0.4.2

[Nederlands](README-NL.md) · [Release notes](docs/release-0.4.2.md)

Churro Document Studio is a standalone Windows desktop application for transcribing historical documents. Connect a separate, configurable Churro backend to run OCR entirely on your own computer, or open existing transcripts without a GPU.

- **Prepare scans** with non-destructive Deskew and Crop tools, then use automatic segmentation to divide a page into strips.
- **Verify each row** against the scan, edit tables and save your project. Export reviewed results as CSV or JSON with XML.
- **Work in English or Dutch.** English is the default. On compatible NVIDIA GPUs, CUDA Graphs accelerates local generation.

Review scans and transcriptions side by side. Split a register into strips, compare original XML with corrected tables, and link uncertain readings to image regions. This independent community project uses [Churro OCR](https://github.com/stanford-oval/Churro). It is not an official product of Stanford University or the Churro developers.

![Studio table review with a fictional inventory](assets/studio.png)

**AI transcriptions require human review.** Even a correctly recognized name can appear in the wrong row. Check names, dates and family relationships against the image before using them.

## What’s new in 0.4.2

- **Full page**, **Selection** and **Both parts** now stand out on the OCR toolbar with a muted green background, white labels and distinct hover and disabled states. Their size, position and actions stay the same.
- Document Restoration now has standard Windows controls to minimize, maximize, restore and close the window. It opens maximized the first time.
- Drag the title bar to move the restored window or drag its edges and corners to resize it. Scrollbars keep controls accessible in smaller windows. Studio remembers the window size, position and maximized state when you close it.
- Minimizing or resizing keeps your image, edits and settings in place while processing continues.

## Document Restoration

**Restoration runs entirely locally on the CPU without generative AI.** It uses conventional image processing and does not invent missing letters.

Open a page and choose **Document Restoration → Open / edit again**. Compare the source and processed page side by side or drag the wipe divider in Pan mode. Wheel to zoom, right-drag to pan. Inspect text and uncertain areas with the masks. **Protect** preserves source pixels. **Mark stain** overrides protection and may erase ink. **Select area** limits processing to a rectangle. Undo, redo or reset edits before accepting. If cancelled, choose Process to resume.

Choose **Use for OCR** to accept the result for this page. Cancel edits leaves the previous version intact. The menu switches between original and restored images and lets you discard, edit or export separately to a new PNG or TIFF with optional provenance JSON. The title shows the active OCR source. Existing page adjustments, crop and rotation apply after restoration. Select a region or segments and start OCR as usual. The status bar identifies the selected transcript and warns about a different image version. OCR appends a record. Save the project with its original source and use Studio 0.4.0 or later.

Processing is local at full page resolution, in 8-bit RGB with white transparency, or 300 dpi for PDF pages. Large pages require additional RAM. Settings and brush strokes are replayed when reopening the project and the pixel hash is checked. No missing text is reconstructed. Check uncertain readings against the original.

## Install on Windows 11

Install [uv](https://docs.astral.sh/uv/getting-started/installation/). Extract or clone the project into a fresh writable folder and open PowerShell there.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Studio.ps1
.\Start-Studio.bat
```

The installer obtains Python 3.13.13 if needed and installs Studio with pinned desktop dependencies into `.venv`. Keep the source folder in place. The package entry point is `.venv\Scripts\churro-document-studio.exe`. Reinstall in a clean folder if moving Studio.

## Updating Churro Document Studio

Double-click **update.bat** in your installation folder. It shows the installed version, the latest stable version and the release notes when an update is available. Enter **Y** to install or press Enter to decline. Close Studio when prompted. Keep the console open until you see the result.

**Upgrading from 0.4.0 or earlier?** Once only, download the official [Windows ZIP](https://github.com/danielveresbelgium/churro-document-studio/releases/latest) and copy just `update.bat` and `scripts/update.py` into the corresponding locations in your existing installation. Then run **update.bat**. For a new installation, use the commands above.

The updater uses the installed Python 3.13 environment and uv. It needs a writable folder and internet access, but no Git, GitHub login or administrator rights. It checks the official Windows ZIP against GitHub’s SHA-256 digest before installing. It backs up changed program files and Studio package metadata under `.studio-backups`. Local edits to program files can be replaced. If desktop dependencies need changing, it also backs up the desktop packages and scripts. Failed installation or verification triggers rollback. Do not interrupt installation or power off during this step.

Projects, settings, models, the model cache and the separate Churro environment stay in place. The updater sends no documents, settings or local paths to GitHub. GitHub may rate-limit anonymous requests. Retry later if the package or its digest is not yet available.

## Connect Churro OCR

1. For OCR, follow the [official Churro instructions](https://stanford-oval.github.io/Churro/) in a separate environment with the Hugging Face provider and CUDA-enabled PyTorch. Obtain [churro-3B](https://huggingface.co/stanford-oval/churro-3B) separately. Studio never downloads weights.
2. First launch opens **View → Settings** in English unless a preference is saved. Choose NL for Dutch. Changes apply immediately. Detection checks `CHURRO_HOME`, Churro folders in your home and drive roots, and active environments. Verify the proposed paths. If needed, choose the installation directory and then the trusted `python.exe` containing Churro.
3. Point HF cache to the folder containing `hub`. Leave Model folder empty for the [tested revision](docs/architecture.md) or select a complete local checkpoint directory with configuration, processor and weights.
4. Click **Test connection** to check versions, GPU and local model files. Accept with OK and select **Churro OCR → Load model** to load weights. If loading fails, check the technical log and free VRAM.
5. For editing without OCR, cancel setup. Open `examples/inventory.png` and add `examples/inventory.xml` with Ctrl+I. Both screenshots use this synthetic fixture.

![Segment boundaries and preview in the actual planner](assets/segments.png)

## Review a document

1. Open or drop a JPG, PNG, TIFF, WebP or PDF. Use the page control for multipage files. Add an existing UTF-8 XML/TXT transcript with Ctrl+I. For a text-first workflow use File → Attach image.
2. Zoom with the wheel and drag to pan. Use the rotation button, width, page, 1:1 or F11. Use View for Image Adjustments, theme and font controls. Changes affect working copies only.
3. Choose Select and drag a rectangle with the crosshair (Esc outside OCR cancels the drag and returns to Pan), or choose vertical or horizontal split and drag the divider. Center split restores the vertical midpoint. Ctrl+Space previews crops. Use View → Saved region to restore a selection.
4. Choose an OCR command for a page, side, selection, both parts or all pages. Esc cancels. Each result gets its own entry in the right-hand selector. The GPU meter shows total card usage. Unload other models if memory runs low.
5. Choose a table and double-click cells. Use Table for row and column tools. To move content, click the destination and Ctrl-click the source. Enter ditto expansions explicitly. Use [?] or […] to flag readings. Structural changes clear checks for that table and detach cell numbers from links while retaining regions and fragments.
6. Set row verification above the table and document verification and notes under Information. Select an image rectangle and a cell or text fragment, then click Link. Navigate using the link selector. Recheck links after edits, especially repeated phrases.
7. Table edits update corrected XML. Apply manual XML edits with the button below the editor. Use XML for complex cells. Manually edited reading text becomes independent. Edit → Reset text from XML rebuilds it. Ctrl+F searches or replaces. Ctrl+Z and Ctrl+Y undo and redo in the current editing context.
8. Save with Ctrl+S to Projects or another folder. Keep source files in place for SHA-256 verification. After interruption Studio offers recovery from Projects/recovery.json.
9. Ctrl+E exports the current original or corrected record. TXT and HTML use readable text. XML requires well-formed XML. JSON includes both. CSV exports the selected table with verification status. Excel mode uses UTF-8 BOM and semicolons. Invalid model output remains accessible in the original tab.

## Adjust a page while reading

Open **View → Image Adjustments**. Drag a slider or type a value for **Brightness** and **Contrast** (−100 to +100) or **Sharpness** (0 to 100). Try **Faded Ink**, **High Contrast** or **Light Sharpening**, then fine-tune the values. Start low when sharpening to avoid emphasizing paper texture.

**Live Preview** keeps your zoom and position. Toggle **Before / After** to compare with the page as it looked when you opened the dialog. **Original** and **Reset Adjustments** set all three values to zero while keeping deskew and crop. **Cancel** discards pending changes.

Previews use at most 1,500 pixels on the longest edge. **Apply** recalculates at full working resolution from the source with the page geometry applied. Check fine strokes at 1:1. OCR, segmentation and PNG export use that result. Undo or redo the edit in the Image menu. Save the project to retain settings per page. Open adjusted projects in Studio 0.3.0 or later.

## Straighten and crop a page

Use **Image** or the toolbar. Work on one page at a time. The scan and its SHA-256 stay unchanged.

- **Auto Deskew** suggests an angle from horizontal and vertical ink patterns. Check the preview and grid, especially on curved pages or faint handwriting. No suggestion is applied until you click **Apply**.
- **Manual Deskew** adjusts the angle in 0.1° increments from −45° to +45°. Positive angles turn counterclockwise. **Straighten by Line** uses the nearest horizontal or vertical axis. Trace a long rule or baseline. Use **Reset** to start over or **Cancel** to discard.
- **Crop** opens a separate viewer. Drag a rectangle, move it from inside or resize it with eight handles. The shaded margins will be excluded. Zoom with the wheel and use **Fit** to return. **Detect borders** suggests a box for uniform black or white borders. Check for marginal notes before **Apply Crop**. **Select** still limits OCR without changing the page.
- Use **Undo Image Edit**, **Redo Image Edit** and **Reset Image** in the Image menu. Save the project to keep page edits and their history. **Export Processed Image** writes a new full-resolution PNG, including current brightness, contrast, sharpness and view rotation.

Studio resamples from the source once for combined rotations and expands the canvas. Crops use pixel edges on the preceding working image, in left, top, right, bottom order. Existing transcripts retain their original image version. A ⚠ marks results, links and saved regions to review. After rotation, rectangles are enclosing boxes and split positions follow the transformed midpoint. Cropped-out areas may not be visible until you undo the crop. Check the geometry before repeating OCR.

## Transcribe segments · Ctrl+G

Choose the full scan, either page, a drawn selection or both pages. Adjust Fold x and choose 2–30 strips per part, default 5. Find whitespace uses local contrast. Even spacing gives uniform heights. Set these options first because changes recalculate all boundaries.

Review each side separately. Drag orange guides or enter the bottom edge in pixels. Select a number to preview, split a strip or remove a boundary. Untick segments to omit. Slanted writing or descenders may cross a straight boundary. Coordinates use the unrotated original. Rotation applies to each working copy.

Start after review. Studio processes the left side top to bottom, then the right. Pause takes effect after the current strip. Esc cancels active OCR. Completed results enter the project and recovery file immediately. Save with Ctrl+S. For a single task, the bar animates because the final token count is unknown. For a queue it shows the fraction of completed tasks. Only successful completion shows 100%. Resume continues with the next queued task. ETA starts after two results. XML / Log shows live generation and diagnostics. Token rate starts at the first token. GPU utilisation and memory cover the entire card.

Use Load model and Unload model under Churro OCR. Keep loaded retains the model between batches. Turn this off to release memory after the queue. Closing Studio stops the worker.

## Segment results · Ctrl+Shift+G

Choose a batch and tick versions to include. Retry adds a separate version. Check version choices before export. Open returns to the highlighted area and editable transcript. Information shows segment status above document status.

H blocks require identical explicit unique headers. Unconfirmed tables remain separate. Map columns combines sources in order when they share a destination. Enter e.g. 2,3 and a literal separator to split. Assign the same target layout to each table you want together. Manual M blocks group by target width. Verify alignment. Correct uneven row widths in the individual table or XML first.

CSV includes block, record, page, segment, table, row, verification and review flags. JSON + XML also contains selected raw outputs and corrections. Flags include exact duplicate rows, missing segments and inconsistent line counts across cells. Completely omitted entries may go undetected. Every original row is retained.

## Performance and limits

On one 2,016 × 1,792 test page with a loaded model, increasing the CUDA Graphs limit from 4,096 to 8,192 context positions improved generation from **15.65 to 30.45 tokens/s (+94.6%)** on an NVIDIA RTX 5060 Ti with 16 GB VRAM. The XML was byte-identical. This measures decoding after the first token. Results depend on the document, hardware and software.

Choose the OCR profile under View → Settings. Standard uses regular generation. CUDA Graphs uses a static KV cache for eligible steps and falls back to Standard on incompatible configurations. An interrupted graph worker gets one Standard retry for the unfinished job. Both profiles require CUDA, BF16 and at least 9 GiB of free VRAM at load time.

Verified on Windows 11 with an RTX 5060 Ti 16 GB, Python 3.13.13, Churro OCR 0.3.0, PyTorch 2.11.0+cu128, CUDA 12.8 and Transformers 5.27.1. Other platforms, GPU architectures and versions are unverified.

In a six-line test on an NVIDIA RTX 5060 Ti 16 GB, CUDA Graphs improved generation speed by **163.4%**. These measurements are specific to this sample and hardware, with no general performance guarantee.

| Measurement | Standard BF16 | CUDA Graphs BF16 |
| --- | ---: | ---: |
| Generation | 15.98 tokens/s | 42.09 tokens/s |
| Warm processing time | 46.42 seconds | 18.21 seconds |

Studio reached **42.6 tokens/s** in a practical test with live XML. Transcriptions were byte-identical on the tested sample and peak VRAM use was virtually unchanged. Peak PyTorch allocation across the series was 7,348 MiB. The [standalone measurements](docs/release-0.2.0.md) used the same crop and produced byte-identical XML. These figures do not predict speed or accuracy on other scans. Regular decoding resumes at 8,192 positions.

## Privacy, licensing and contributions

OCR runs locally. Installation normally needs internet access. Settings, temporary crops and default projects live under `%LOCALAPPDATA%\ChurroDocumentStudio`. Projects and JSON exports can contain source paths, personal data and original text. Keep backups outside Git. To migrate, copy existing projects into the Projects subfolder and retain their original source files.

Studio code is [MIT licensed](LICENSE). Churro code is Apache-2.0. Model weights use the [Qwen Research License](https://huggingface.co/stanford-oval/churro-3B/blob/main/LICENSE) for non-commercial research or evaluation. Request a separate license for commercial use. See [third-party notices](THIRD_PARTY_NOTICES.md), [contribution guidelines](CONTRIBUTING.md) and [security](SECURITY.md).
