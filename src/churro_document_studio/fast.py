"""Capture the text-only, one-token step after the normal multimodal prefill."""

from functools import wraps

import torch
from transformers import StaticCache

# Include full-page visual prompts. Cache allocation still grows in 1024-position blocks.
GRAPH_LIMIT = 8192


def accelerate(model, original, kwargs):
    # Keep Transformers in control of visual processing, decoding and stopping.
    # Larger prompts follow the original path to avoid excess cache allocations.
    ids = kwargs.get("input_ids")
    if ids is None or ids.shape[0] != 1 or ids.shape[1] >= GRAPH_LIMIT:
        return original(**kwargs)
    lm = model.model.language_model
    forward = lm.forward
    runner = None

    @wraps(forward)
    def step(*args, **inputs):
        nonlocal runner
        x = inputs.get("inputs_embeds")
        pos = inputs.get("position_ids")
        cache = inputs.get("cache")
        if (
            args
            or x is None
            or x.shape[:2] != (1, 1)
            or pos is None
            or cache is None
            or inputs.get("attention_mask") is not None
        ):
            return forward(*args, **inputs)
        size = cache.get_seq_length()
        if size >= GRAPH_LIMIT:
            return forward(**inputs)
        if runner is None or size >= runner.limit:
            runner = Decoder(forward, model.config, inputs, size)
        return runner.decode(inputs, size)

    stream = torch.cuda.Stream()
    lm.forward = step
    try:
        stream.wait_stream(torch.cuda.current_stream())
        with torch.inference_mode(), torch.cuda.stream(stream):
            return original(**kwargs)
    finally:
        torch.cuda.current_stream().wait_stream(stream)
        lm.forward = forward


class Decoder:
    def __init__(self, forward, config, inputs, size):
        self.limit = (size // 1024 + 1) * 1024
        self.cache = StaticCache(config=config, max_cache_len=self.limit)
        self.x = inputs["inputs_embeds"].clone()
        self.pos = inputs["position_ids"].clone()
        for i, layer in enumerate(inputs["cache"].layers):
            self.cache.update(layer.keys, layer.values, i)
        self.mask = torch.empty((1, 1, 1, self.limit), device="cuda", dtype=torch.bool)
        self.indices = torch.arange(self.limit, device="cuda")
        self.forward = forward
        self.inputs = dict(
            inputs,
            inputs_embeds=self.x,
            position_ids=self.pos,
            cache=self.cache,
            attention_mask={"full_attention": self.mask},
        )
        self.graph = None
        self.calls = 0

    def decode(self, inputs, size):
        self.x.copy_(inputs["inputs_embeds"])
        self.pos.copy_(inputs["position_ids"])
        torch.le(self.indices, size, out=self.mask.view(-1))
        if self.calls < 3:
            result = self.forward(**self.inputs)
        else:
            if self.graph is None:
                self.graph = torch.cuda.CUDAGraph()
                with torch.cuda.graph(self.graph, stream=torch.cuda.current_stream()):
                    self.result = self.forward(**self.inputs)
            self.graph.replay()
            result = self.result
        self.calls += 1
        # Expose only valid positions to the generation loop. These are views,
        # so crossing a bucket or reverting to eager decoding keeps the prefix.
        dynamic = inputs["cache"]
        for target, source in zip(dynamic.layers, self.cache.layers):
            target.keys = source.keys[:, :, : size + 1, :]
            target.values = source.values[:, :, : size + 1, :]
        result.cache = dynamic
        return result
