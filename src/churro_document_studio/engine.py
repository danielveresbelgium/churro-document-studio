import json
import os
import sys
import time
from pathlib import Path

MODEL_ID = "stanford-oval/churro-3B"
REVISION = "ca2150ea465d5a3d67818c50e234b9422619c75d"


def run():
    from importlib.metadata import version

    mode, folder, cache = sys.argv[1:]
    if cache:
        os.environ.update(HF_HOME=cache, HF_HUB_CACHE=str(Path(cache) / "hub"))
    os.environ.update(
        HF_HUB_OFFLINE="1",
        USE_HUB_KERNELS="NO",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
    )
    import torch
    import transformers
    from churro_ocr.ocr import OCRClient
    from churro_ocr.providers import (
        HuggingFaceOptions,
        OCRBackendSpec,
        build_ocr_backend,
    )
    from huggingface_hub import snapshot_download

    available = torch.cuda.is_available()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from profiles import graph_supported

    graph = graph_supported(torch, transformers)
    if mode == "--probe":
        print(
            f"Churro {version('churro-ocr')} · Python {sys.version.split()[0]}\n"
            f"PyTorch {torch.__version__} · CUDA {torch.version.cuda} · Transformers {transformers.__version__}\n"
            f"{torch.cuda.get_device_name() if available else 'No CUDA GPU'} · "
            f"{'CUDA Graphs candidate' if graph else 'Standard'}"
        )
    if not available or not torch.cuda.is_bf16_supported():
        raise RuntimeError("CUDA + BF16 vereist / required")
    try:
        snapshot = (
            Path(folder)
            if folder
            else Path(
                snapshot_download(MODEL_ID, revision=REVISION, local_files_only=True)
            )
        )
    except FileNotFoundError as e:
        raise RuntimeError(
            "Model niet in cache. Kies modelmap. / Model not cached. Select model folder."
        ) from e
    if not (snapshot / "config.json").is_file() or not any(
        snapshot.glob("*.safetensors")
    ):
        raise RuntimeError(
            "Model ontbreekt / Missing model (config.json + safetensors)"
        )
    if mode == "--probe":
        print("OK · local model found")
        return
    free, total = torch.cuda.mem_get_info()
    if free < 9 * 1024**3:
        raise RuntimeError(f"{free / 1024**3:.1f} GiB VRAM vrij / free (min. 9 GiB)")
    backend = build_ocr_backend(
        OCRBackendSpec(
            provider="hf",
            model=str(snapshot),
            profile=MODEL_ID,
            options=HuggingFaceOptions(
                trust_remote_code=False,
                model_kwargs={
                    "device_map": {"": 0},
                    "dtype": torch.bfloat16,
                    "attn_implementation": "sdpa",
                    "local_files_only": True,
                },
                processor_kwargs={"local_files_only": True},
                generation_kwargs={"do_sample": False},
            ),
        )
    )
    client = OCRClient(backend)

    from transformers import TextStreamer

    runtime = backend._load_runtime()
    processor = backend._get_processor(runtime)
    model = backend._get_model(runtime)
    if not all(p.is_cuda for p in model.parameters()):
        raise RuntimeError("CUDA inactive")
    requested = mode == "--graph"
    compatible = graph and model.config.model_type == "qwen2_5_vl"
    profile = "Standard"
    if requested and compatible:
        from fast import accelerate

        original = model.generate

        def generate(**kwargs):
            return accelerate(model, original, kwargs)

        model.generate = generate
        profile = "CUDA Graphs"
    emit(ready=True, gpu=torch.cuda.get_device_name(), profile=profile)

    class Live(TextStreamer):
        def put(self, value):
            if not self.next_tokens_are_prompt:
                if not self.count:
                    self.start = time.perf_counter()
                self.count += value.numel()
                self.last = time.perf_counter()
            super().put(value)

        def on_finalized_text(self, text, stream_end=False):
            if text or stream_end:
                emit(
                    delta=text,
                    tokens=self.count,
                    elapsed=self.last - self.start,
                )

    for line in sys.stdin:
        source = Path(json.loads(line))
        stream = Live(
            processor.tokenizer,
            skip_prompt=True,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )
        stream.count = 0
        stream.start = time.perf_counter()
        stream.last = stream.start
        backend.generation_kwargs["streamer"] = stream
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        text = client.ocr_image(image_path=source).text
        torch.cuda.synchronize()
        emit(
            raw=text,
            model=MODEL_ID,
            revision=REVISION if not folder else "local",
            gpu=torch.cuda.get_device_name(),
            seconds=round(time.perf_counter() - start, 3),
            tokens=stream.count,
            profile=profile,
            firstTokenSeconds=round(stream.start - start, 4),
            decodeSeconds=round(stream.last - stream.start, 4),
            peakMiB=round(torch.cuda.max_memory_allocated() / 2**20),
        )


def emit(**event):
    print(json.dumps(event), flush=True)


if __name__ == "__main__":
    try:
        run()
    except ModuleNotFoundError as e:
        sys.exit(f"Churro Python controleren / Check Churro Python: {e}")
    except Exception as e:
        sys.exit(f"Churro OCR · {e}")
