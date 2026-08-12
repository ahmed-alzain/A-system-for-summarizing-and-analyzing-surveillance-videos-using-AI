"""Local VLM Instruct reranker."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from .local_embedder import (
    LocalModelError,
    _cpu_fallback_warning,
    _is_bnb_set_submodule_error,
    _prepare_video_inputs,
    _validate_local_torch_stack,
)
from .reranker import RerankScore, build_rerank_prompt, parse_rerank_response


RERANK_MODEL_ALIASES: dict[str, str] = {
    "vlm": "vlm",
    "vlm2b": "vlm2b",
    "vlm8b": "vlm8b",
}
MAX_NEW_TOKENS = 128
VLM_IMAGE_PATCH_SIZE = 16


class LocalReranker:
    """Local VLM Instruct reranker for candidate video clips."""

    def __init__(
        self,
        model_name: str = "vlm",
        *,
        quantize: bool | None = None,
    ):
        from .local_embedder import _resolve_local_pretrained_path
        self._model_name = _resolve_local_pretrained_path(model_name)
        self._quantize = quantize
        self._model = None
        self._processor = None
        self._process_vision_info = None

    def load(self):
        self._load_model()
        return self

    def _load_model(self) -> None:
        if self._model is not None:
            return

        _validate_local_torch_stack()

        try:
            import torch
            try:
                from transformers.models.qwen3_vl.modeling_qwen3_vl import (
                    Qwen3VLForConditionalGeneration,
                )
                from transformers.models.qwen3_vl.processing_qwen3_vl import (
                    Qwen3VLProcessor,
                )
            except ImportError:
                try:
                    from transformers import Qwen2_5_VLForConditionalGeneration as Qwen3VLForConditionalGeneration
                    from transformers import AutoProcessor as Qwen3VLProcessor
                except ImportError:
                    from transformers import Qwen2VLForConditionalGeneration as Qwen3VLForConditionalGeneration
                    from transformers import AutoProcessor as Qwen3VLProcessor
            from qwen_vl_utils import process_vision_info
        except ImportError as e:
            raise LocalModelError(
                f"Missing dependencies for local VLM rerank: {e}\n\n"
                "Install with: uv tool install \".[local]\"\n"
                "For 4-bit quantization: uv tool install \".[local-quantized]\""
            ) from e

        try:
            from huggingface_hub import try_to_load_from_cache
            cached = try_to_load_from_cache(self._model_name, "config.json")
            is_cached = isinstance(cached, str) and os.path.exists(cached)
        except Exception:
            is_cached = False

        if is_cached:
            print(f"Loading {self._model_name}...", file=sys.stderr)
        else:
            print(
                f"Downloading {self._model_name} (this only happens once)...",
                file=sys.stderr,
            )

        if torch.cuda.is_available():
            device = "cuda"
            dtype = torch.bfloat16
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            device = "mps"
            dtype = torch.float16
        else:
            device = "cpu"
            dtype = torch.float32
            print(_cpu_fallback_warning(), file=sys.stderr)

        quantization_config = None
        want_quantize = self._quantize
        if device == "cuda":
            from .local_embedder import _should_quantize_cuda

            want_quantize = _should_quantize_cuda(torch, self._model_name, want_quantize)
        if want_quantize and device == "cuda":
            try:
                import bitsandbytes  # noqa: F401
                from transformers import BitsAndBytesConfig
                quantization_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                )
                print("Using 4-bit quantization (bitsandbytes)", file=sys.stderr)
            except ImportError as e:
                if self._quantize is True:
                    raise LocalModelError(
                        "4-bit quantization requested but bitsandbytes is not "
                        "installed.\n\n"
                        "Install with: uv tool install \".[local-quantized]\""
                    ) from e
        elif want_quantize and device != "cuda":
            if self._quantize is True:
                raise LocalModelError(
                    "4-bit quantization requires CUDA (NVIDIA GPU). "
                    f"Current device: {device}"
                )

        try:
            self._processor = Qwen3VLProcessor.from_pretrained(
                self._model_name, padding_side="left",
            )
            self._process_vision_info = process_vision_info

            load_kwargs = dict(trust_remote_code=True)
            if device == "mps":
                load_kwargs["attn_implementation"] = "eager"
                os.environ.setdefault("TRANSFORMERS_DISABLE_TORCH_CHECK", "1")
            active_quantization = quantization_config
            try:
                if active_quantization is not None:
                    load_kwargs["quantization_config"] = active_quantization
                else:
                    load_kwargs["torch_dtype"] = dtype

                self._model = Qwen3VLForConditionalGeneration.from_pretrained(
                    self._model_name, **load_kwargs,
                )
            except Exception as e:
                if active_quantization is not None and _is_bnb_set_submodule_error(e):
                    print(
                        "Warning: 4-bit quantization is not compatible with the "
                        "current torch/transformers stack on this machine. "
                        "Retrying local rerank model load without quantization.",
                        file=sys.stderr,
                    )
                    active_quantization = None
                    load_kwargs.pop("quantization_config", None)
                    load_kwargs["torch_dtype"] = dtype
                    try:
                        self._model = Qwen3VLForConditionalGeneration.from_pretrained(
                            self._model_name, **load_kwargs,
                        )
                    except Exception as retry_exc:
                        if not _is_cuda_oom(retry_exc):
                            raise
                        print(
                            "Warning: CUDA ran out of memory while loading the "
                            "local reranker. Falling back to CPU.",
                            file=sys.stderr,
                        )
                        load_kwargs["torch_dtype"] = torch.float32
                        self._model = Qwen3VLForConditionalGeneration.from_pretrained(
                            self._model_name, **load_kwargs,
                        )
                        device = "cpu"
                elif device == "cuda" and _is_cuda_oom(e):
                    print(
                        "Warning: CUDA ran out of memory while loading the "
                        "local reranker. Falling back to CPU.",
                        file=sys.stderr,
                    )
                    active_quantization = None
                    load_kwargs.pop("quantization_config", None)
                    load_kwargs["torch_dtype"] = torch.float32
                    self._model = Qwen3VLForConditionalGeneration.from_pretrained(
                        self._model_name, **load_kwargs,
                    )
                    device = "cpu"
                else:
                    raise

            if active_quantization is None:
                self._model = self._model.to(device)
            self._model.eval()
            print(f"Rerank model loaded on {device}", file=sys.stderr)
        except Exception as e:
            raise LocalModelError(
                f"Failed to load {self._model_name}: {e}"
            ) from e

    def _model_device(self):
        device = getattr(self._model, "device", None)
        if device is not None:
            return device
        try:
            return next(self._model.parameters()).device
        except Exception:
            return None

    @staticmethod
    def _trim_generated_ids(input_ids, generated_ids):
        return [
            output_ids[len(input_ids_row):]
            for input_ids_row, output_ids in zip(input_ids, generated_ids)
        ]

    def score(
        self,
        query: str,
        clip_path: str,
        *,
        verbose: bool = False,
    ) -> RerankScore | None:
        """Return a validated rerank score, or None for unparsable model output."""
        self._load_model()

        import torch
        process_vision_info = self._process_vision_info
        if process_vision_info is None:
            from qwen_vl_utils import process_vision_info

        clip = Path(clip_path)
        if not clip.exists():
            raise LocalModelError(f"Clip file not found: {clip}")

        t0 = time.monotonic()
        conversation = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "video",
                        "video": str(clip.resolve()),
                        "fps": 1.0,
                        "max_frames": 32,
                    },
                    {"type": "text", "text": build_rerank_prompt(query)},
                ],
            },
        ]
        text = self._processor.apply_chat_template(
            conversation, tokenize=False, add_generation_prompt=True,
        )

        images, videos, video_metadata, video_kwargs = _prepare_video_inputs(
            process_vision_info,
            conversation,
            clip,
            image_patch_size=VLM_IMAGE_PATCH_SIZE,
        )

        inputs = self._processor(
            text=[text],
            images=images,
            videos=videos,
            video_metadata=video_metadata,
            return_tensors="pt",
            padding=True,
            **video_kwargs,
        )

        device = self._model_device()
        if device is not None:
            inputs = {
                key: value.to(device) if hasattr(value, "to") else value
                for key, value in inputs.items()
            }

        with torch.no_grad():
            generated_ids = self._model.generate(
                **inputs,
                do_sample=False,
                max_new_tokens=MAX_NEW_TOKENS,
            )
        generated_ids = self._trim_generated_ids(
            inputs["input_ids"], generated_ids,
        )
        output_text = self._processor.batch_decode(
            generated_ids,
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False,
        )[0]

        elapsed = time.monotonic() - t0
        score = parse_rerank_response(output_text)
        if verbose:
            status = "fallback" if score is None else (
                f"match={score.rerank_match}, "
                f"confidence={score.rerank_confidence:.2f}"
            )
            print(
                f"  [verbose] rerank {self._model_name}: {status}, "
                f"inference_time={elapsed:.2f}s",
                file=sys.stderr,
            )
        return score


# Backward-compatibility alias
QwenReranker = LocalReranker
