# Third-party notices

This independent community application uses external packages through their APIs. It is not affiliated with or endorsed by Stanford University or the Churro developers. The repository distributes Studio source, an application icon, synthetic fixtures and application screenshots. It includes no upstream package source, runtime binaries or model weights. Studio's worker, graph adapter and optimizations come from the earlier Studio implementation. They require no patched Churro distribution.

| Component | Terms and source |
| --- | --- |
| [Churro OCR](https://github.com/stanford-oval/Churro) by History Genie | [Apache-2.0](https://github.com/stanford-oval/Churro/blob/main/LICENSE) for code. Installed separately. |
| [stanford-oval/churro-3B](https://huggingface.co/stanford-oval/churro-3B) | [Qwen Research License](https://huggingface.co/stanford-oval/churro-3B/blob/main/LICENSE), Alibaba Cloud. Non-commercial research or evaluation. Commercial use requires a separate license. Redistribution has agreement and Notice requirements. No model rights are granted by Studio. |
| [Python](https://docs.python.org/3/license.html) | Python Software Foundation License and included historical notices. |
| [PySide6 Essentials](https://pypi.org/project/PySide6-Essentials/) and [Shiboken6](https://pypi.org/project/shiboken6/) | The Qt Company and contributors. LGPL-3.0-only, GPL-2.0-only or GPL-3.0-only, or commercial terms. Studio imports separately installed replaceable modules. See [Qt licensing](https://doc.qt.io/qt-6/licensing.html) for individual libraries and plugins. |
| [NumPy](https://github.com/numpy/numpy) | BSD-3-Clause and component notices including 0BSD, MIT, Zlib and CC0-1.0. See the installed distribution for bundled libraries. |
| [OpenCV](https://github.com/opencv/opencv) via [opencv-python-headless](https://github.com/opencv/opencv-python) | Apache-2.0 for OpenCV. See also the packaging license and third-party notices supplied with the wheel. |
| [Pillow and PIL](https://github.com/python-pillow/Pillow/blob/main/LICENSE) | MIT-CMU. Secret Labs AB, Fredrik Lundh, Jeffrey A. Clark and contributors. |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2#licensing) | Apache-2.0 or BSD-3-Clause. The wheel includes [PDFium](https://pdfium.googlesource.com/pdfium/+/main/LICENSE) under BSD-style terms and additional third-party notices. |
| [PyTorch](https://github.com/pytorch/pytorch/blob/main/LICENSE) | BSD-style, including separate component notices in the distribution. [NVIDIA CUDA](https://docs.nvidia.com/cuda/eula/index.html) components have their own terms. |
| Hugging Face [Transformers](https://github.com/huggingface/transformers), [Hub](https://github.com/huggingface/huggingface_hub) and [Accelerate](https://github.com/huggingface/accelerate) | Apache-2.0. Installed in the OCR environment. |
| [uv and uv_build](https://github.com/astral-sh/uv) | MIT or Apache-2.0. Installation and build tools. |

Keep all licenses and copyright notices supplied with installed packages intact. Anyone distributing a bundled build must independently review the exact wheels, native components and transitive dependencies, preserve their notices and meet applicable source and relinking obligations. This release is source-only.
