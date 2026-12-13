"""Restrict graph replay to the validated software and device capability."""

from importlib.metadata import version


def graph_supported(torch, transformers):
    available = torch.cuda.is_available()
    return (
        available
        and torch.__version__ == "2.11.0+cu128"
        and transformers.__version__ == "5.27.1"
        and version("churro-ocr") == "0.3.0"
        and torch.cuda.get_device_capability() == (12, 0)
        and hasattr(torch.cuda, "CUDAGraph")
        and hasattr(transformers, "StaticCache")
    )
