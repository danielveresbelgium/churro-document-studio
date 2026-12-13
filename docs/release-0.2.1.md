## Churro Document Studio 0.2.1

This first public release brings local transcription and visual review together in a standalone Windows desktop application. Studio is an independent community project built for [Churro OCR](https://github.com/stanford-oval/Churro).

### Highlights

- Open scans and PDFs, compare the image with live XML and correct editable tables.
- Straighten each page automatically or draw a reference line. Crop borders, undo changes and keep the original file intact.
- Adjust automatic segment boundaries, review individual results, save projects and export CSV or JSON with XML.
- Switch between English (default) and Dutch while keeping the document open.
- Choose Standard BF16 or CUDA Graphs decoding with automatic fallback on supported configurations.

### Install on Windows 11

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), extract the source archive into a writable folder and run these commands in PowerShell from the folder containing the installer.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Studio.ps1
.\Start-Studio.bat
```

The installer sets up Python 3.13.13 and the desktop dependencies. To try the editor without OCR, cancel setup, open examples/inventory.png and import examples/inventory.xml with Ctrl+I.

For OCR, configure a separate Churro installation and local churro-3B checkpoint in View → Settings, then select Test connection. See the [setup guide](https://github.com/danielveresbelgium/churro-document-studio/blob/v0.2.1/README.md#connect-churro-ocr). The source archives exclude environments and weights. The [model license](https://huggingface.co/stanford-oval/churro-3B/blob/main/LICENSE) applies separately.

### Known limitations

Both OCR profiles require a CUDA GPU with BF16 support and at least 9 GiB of free VRAM at load time. Testing covered Windows 11 and an NVIDIA RTX 5060 Ti 16 GB. Graph acceleration depends on backend versions. Automatic cropping and segmentation can omit marginal notes or split text. Review boundaries, flagged regions and transcribed rows against the original.
