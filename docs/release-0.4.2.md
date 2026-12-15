## Churro Document Studio 0.4.2

- **Full page**, **Selection** and **Both parts** now stand out on the OCR toolbar with a muted green background, white labels and distinct hover and disabled states. Their size, position and actions stay the same.
- Document Restoration now has standard Windows controls to minimize, maximize, restore and close the window. It opens maximized the first time.
- Drag the title bar to move the restored window or drag its edges and corners to resize it. Scrollbars keep controls accessible in smaller windows. Studio remembers the window size, position and maximized state when you close it.
- Minimizing or resizing keeps your image, edits and settings in place while processing continues.

### Updating Churro Document Studio

If you already have **update.bat**, double-click it in the Studio folder and confirm the update.

For an existing installation without an updater, extract **Churro-Document-Studio-0.4.2-Windows.zip** and copy only `update.bat` and `scripts/update.py` into the same relative locations in the installed folder. From then on, double-click **update.bat**. It checks stable releases, shows the release notes and asks before installing. Close Studio when prompted.

The updater checks GitHub’s SHA-256 digest, backs up the files it replaces and rolls back if installation or verification fails. Keep the update window open until it finishes. No GitHub account or Git installation is required. Models, projects and the separate OCR backend stay in place. The OCR and restoration engines are unchanged.

### Windows installation

Extract the source archive into a writable folder. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from that folder in PowerShell.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Studio.ps1
.\Start-Studio.bat
```

The installer sets up Python 3.13.13 and the desktop dependencies. Editing works without OCR. For local OCR, configure a separate Churro backend, local model and BF16-capable NVIDIA CUDA GPU with at least 9 GiB of free VRAM at load time. See the [installation guide](https://github.com/danielveresbelgium/churro-document-studio/blob/v0.4.2/README.md#connect-churro-ocr). The model and Python environments are excluded.
