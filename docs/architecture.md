# Architecture and compatibility

The Windows entry point starts `studio.main`. The GUI composes the viewer, segment planner and editor. Projects use format 1 with an absolute source reference, a SHA-256 integrity check and separate raw and corrected records. The projects module handles atomic writes. Records handles XML and the export module serializes one result. Segment aggregation stays with the planner.

The settings panel stores paths with Qt INI settings. The adapter detects candidates without launching them. After user selection, Batch launches the chosen Python with isolated mode, UTF-8 and the packaged engine script. The worker reads one JSON string containing a temporary PNG path per line. It writes newline-delimited JSON events for readiness, live deltas and final records. Diagnostics go to stderr. Keep loaded retains weights in one process. Unloading terminates it.

The engine uses the installed HF provider, SDPA and BF16 on CUDA device 0, with local files only and remote code disabled. It uses private Churro runtime accessors, so API changes can break either profile. The tested cache revision is `ca2150ea465d5a3d67818c50e234b9422619c75d`. An explicit checkpoint folder is recorded as local. Keep its revision separately.

The profiles module checks Churro 0.3.0, PyTorch 2.11.0+cu128, Transformers 5.27.1, compute capability 12.0 and cache/graph APIs. The loaded model must be qwen2_5_vl. Other combinations use standard generation if compatible with the backend. The fast module wraps generation in the worker only. After multimodal prefill it captures single-token steps under inference mode, using a masked static KV cache in 1,024-position blocks. At 8,192 positions it returns to regular execution. The profile label describes eligibility, not the number of replayed steps.

If a graph worker exits abnormally during a job, the queue retries the unfinished crop once in a fresh Standard worker. Cancellation does not retry. Earlier records remain. When reporting trouble include the effective profile, versions and a synthetic reproducer.

Document restoration runs locally in a Qt worker thread using NumPy, OpenCV and Pillow. It uses no generative AI. Each page can store a restoration recipe with settings, selection, brush paths and hashes. The application replays accepted recipes before applying the existing page geometry and adjustments. OCR records retain the recipe used. A single running OCR task uses Qt's indeterminate progress mode. A batch advances only after each record has been added and backed up.
