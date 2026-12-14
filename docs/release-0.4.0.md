## Churro Document Studio 0.4.0

Open **Document Restoration → Open / edit again** to clean up a page or a selected area. Restoration runs entirely locally on the CPU without generative AI. Check faint writing against the original before choosing **Use for OCR**.

- Integrate local, non-generative document restoration with selective stain removal, text protection, profiles, brush masks, linked zoom and before/after comparison.
- Accept a restored page directly for OCR or return to the original. Save page settings, export derivatives and flag transcripts made from a different image version.
- Extend CUDA Graphs to 8,192 context positions while keeping full-resolution input and BF16.
- Animate single-job OCR progress and show completed segments for queues. Reserve 100% for successful completion.

Save projects with their original sources. Use version 0.4.0 or later to reopen restored pages. Older versions ignore restoration data.

### Large-page benchmark

On one 2,016 × 1,792 test page with a loaded model, increasing the CUDA Graphs limit from 4,096 to 8,192 context positions improved generation from **15.65 to 30.45 tokens/s (+94.6%)** on an NVIDIA RTX 5060 Ti with 16 GB VRAM. The XML was byte-identical. This measures decoding after the first token. Results depend on the document, hardware and software.

### Windows installation

Extract the source archive into a writable folder. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from that folder in PowerShell.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Studio.ps1
.\Start-Studio.bat
```

The installer sets up Python 3.13.13 and the desktop dependencies. Editing works without OCR. For local OCR, configure a separate Churro backend, local model and BF16-capable NVIDIA CUDA GPU with at least 9 GiB of free VRAM at load time. See the [installation guide](https://github.com/danielveresbelgium/churro-document-studio/blob/v0.4.0/README.md#connect-churro-ocr). The model and Python environments are excluded.
