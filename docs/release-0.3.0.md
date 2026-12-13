## Churro Document Studio 0.3.0

Open **View → Image Adjustments** to tune a page while keeping your place in the scan. Use the sliders or type values for brightness, contrast and sharpness. Start from Original, Faded Ink, High Contrast or Light Sharpening and refine each setting.

- Toggle **Before / After** to compare with the page as it looked when you opened the dialog.
- **Reset Adjustments** clears only the three controls. **Cancel** discards the session.
- **Apply** processes the full working resolution for OCR, segmentation and PNG export. Save the project to keep each page’s settings and undo history.

Large previews are reduced to 1,500 pixels on the longest edge. Fine strokes can look different at full resolution. Review the applied image before transcribing. Existing projects open in this version. Use 0.3.0 or later to reopen projects saved with adjustments.

### Windows installation

Extract the source archive into a writable folder. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from that folder in PowerShell.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Studio.ps1
.\Start-Studio.bat
```

The installer sets up Python 3.13.13 and the desktop dependencies. Editing works without OCR. For local OCR, configure a separate Churro backend, local model and BF16-capable NVIDIA CUDA GPU with at least 9 GiB of free VRAM at load time. See the [installation guide](https://github.com/danielveresbelgium/churro-document-studio/blob/v0.3.0/README.md#connect-churro-ocr). The model and Python environments are excluded.
