"""Local video/text embedding using Sentry Vision Language Model (VLM).

Uses the local VLM neural model for feature extraction and search embedding.
"""

import os
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
import platform
import sys
import time
from importlib.metadata import PackageNotFoundError, version as package_version
from pathlib import Path

from .base_embedder import BaseEmbedder


class LocalModelError(RuntimeError):
    """Raised when the local model fails to load or run."""


_SUPPORTED_TORCH_MAJOR_MINOR = (2, 4)
_SUPPORTED_TORCHVISION_MAJOR_MINOR = (0, 19)

_REPO_ROOT = Path(__file__).resolve().parents[5]
_PRETRAINED_DIR = _REPO_ROOT / "pretrained"
_DEFAULT_VLM_PRETRAINED_DIR = _PRETRAINED_DIR / "vlm"
_LEGACY_QWEN_PRETRAINED_DIR = _PRETRAINED_DIR / "qwen"

_VLM_MODEL_DIR = Path(
    os.environ.get("SURVEILLANCE_VLM_MODEL_DIR", str(_DEFAULT_VLM_PRETRAINED_DIR))
)


# Short aliases → full local model directory or HuggingFace model IDs
MODEL_ALIASES: dict[str, str] = {
    "vlm": str(_VLM_MODEL_DIR),
    "vlm2b": str(_VLM_MODEL_DIR),
    "vlm8b": str(_VLM_MODEL_DIR),
    "sentry_vlm": str(_VLM_MODEL_DIR),
}

# Reverse lookup: full model path ID → short alias
_REVERSE_ALIASES: dict[str, str] = {v: k for k, v in MODEL_ALIASES.items()}


def _parse_major_minor(version_text: str) -> tuple[int, int] | None:
    base = version_text.split("+", 1)[0]
    parts = base.split(".")
    if len(parts) < 2:
        return None
    try:
        return int(parts[0]), int(parts[1])
    except ValueError:
        return None


def _read_installed_version(package_name: str) -> str | None:
    try:
        return package_version(package_name)
    except PackageNotFoundError:
        return None


def _validate_local_torch_stack() -> None:
    torch_version = _read_installed_version("torch")
    torchvision_version = _read_installed_version("torchvision")

    if torch_version is None or torchvision_version is None:
        return

    torch_mm = _parse_major_minor(torch_version)
    torchvision_mm = _parse_major_minor(torchvision_version)
    if torch_mm is None or torchvision_mm is None:
        return

    if (
        torch_mm == _SUPPORTED_TORCH_MAJOR_MINOR
        and torchvision_mm == _SUPPORTED_TORCHVISION_MAJOR_MINOR
    ):
        return

    print(
        "Warning: untested local PyTorch stack detected: "
        f"torch=={torch_version}, torchvision=={torchvision_version}. "
        "This project is tested with torch 2.4.x and torchvision 0.19.x. "
        "If local VLM model loading fails with DTensor or another PyTorch "
        "compatibility error, reinstall a matching pair such as "
        "torch==2.4.1 and torchvision==0.19.1.",
        file=sys.stderr,
    )


def _is_bnb_set_submodule_error(exc: BaseException) -> bool:
    return "set_submodule" in str(exc)


def _is_cuda_oom(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return "cuda out of memory" in msg or (
        "out of memory" in msg and "cuda" in msg
    )


def _cuda_free_memory_gb(torch) -> float | None:
    try:
        free_bytes, _total_bytes = torch.cuda.mem_get_info(0)
        return free_bytes / (1024 ** 3)
    except Exception:
        try:
            props = torch.cuda.get_device_properties(0)
            total_mem = getattr(props, "total_memory", None) or getattr(
                props, "total_mem", 0
            )
            return total_mem / (1024 ** 3)
        except Exception:
            return None


def _should_quantize_cuda(torch, model_name: str, quantize: bool | None) -> bool | None:
    if quantize is not None:
        return quantize

    free_gb = _cuda_free_memory_gb(torch)
    if free_gb is None:
        props = torch.cuda.get_device_properties(0)
        total_mem = getattr(props, "total_memory", None) or getattr(
            props, "total_mem", 0
        )
        free_gb = total_mem / (1024 ** 3)

    needs_gb = 18 if "8B" in model_name else 6
    return free_gb < needs_gb


def _sample_video_fast(
    video_path: Path,
    *,
    target_fps: float = 0.5,
    max_frames: int = 12,
    start_time: float | None = None,
    end_time: float | None = None,
):
    """Ultra-fast OpenCV video reader to bypass slow torchvision CPU decoding."""
    import cv2

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise LocalModelError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 29.97
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_frames <= 0:
        total_frames = 900

    start_frame = 0
    end_frame = max(total_frames - 1, 0)
    if start_time is not None:
        start_frame = max(0, int(start_time * fps))
    if end_time is not None:
        end_frame = min(end_frame, max(start_frame, int(end_time * fps)))

    span_frame_count = max(1, end_frame - start_frame + 1)
    target_frame_count = max(1, int((end_time - start_time) * target_fps)) if (
        start_time is not None and end_time is not None and end_time > start_time
    ) else max_frames
    nframes = min(span_frame_count, max_frames, max(1, target_frame_count))
    if nframes <= 1:
        indices = [start_frame]
    else:
        indices = [
            start_frame + int(i * (span_frame_count - 1) / (nframes - 1))
            for i in range(nframes)
        ]

    frames = []
    target_set = set(indices)
    max_idx = indices[-1] if indices else 0
    curr_frame = start_frame

    if start_frame > 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    while cap.isOpened() and curr_frame <= max_idx:
        ret, frame = cap.read()
        if not ret or frame is None:
            break
        if curr_frame in target_set:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame = cv2.resize(frame, (384, 384), interpolation=cv2.INTER_AREA)
            frames.append(frame)
        curr_frame += 1

    cap.release()

    if not frames:
        raise LocalModelError(f"No frames read from {video_path}")

    video = frames
    video_metadata = {
        "fps": fps,
        "frames_indices": indices,
        "total_num_frames": span_frame_count,
        "video_backend": "opencv-fast",
    }
    video_kwargs = {"do_sample_frames": False}
    return [video], [video_metadata], video_kwargs


def is_still_video_span(
    video_path: str | Path,
    start_time: float,
    end_time: float,
    threshold: float = 0.98,
) -> bool:
    """Detect mostly static spans directly from the source video without chunk extraction."""
    try:
        videos, _video_metadata, _video_kwargs = _sample_video_fast(
            Path(video_path),
            target_fps=0.5,
            max_frames=3,
            start_time=start_time,
            end_time=end_time,
        )
        frames = videos[0]
        if len(frames) < 3:
            return False

        import cv2
        diff1 = float(cv2.absdiff(frames[0], frames[1]).mean())
        diff2 = float(cv2.absdiff(frames[1], frames[2]).mean())
        return diff1 < 1.2 and diff2 < 1.2
    except Exception:
        return False


def _prepare_video_inputs(
    process_vision_info,
    conversation,
    chunk_path: Path,
    *,
    image_patch_size: int | None = None,
):
    try:
        videos, video_metadata, video_kwargs = _sample_video_fast(chunk_path)
        return None, videos, video_metadata, video_kwargs
    except Exception as exc:
        kwargs = {
            "return_video_metadata": True,
            "return_video_kwargs": True,
        }
        if image_patch_size is not None:
            kwargs["image_patch_size"] = image_patch_size

        images, video_inputs, video_kwargs = process_vision_info(
            conversation,
            **kwargs,
        )
        if video_inputs is not None:
            videos, video_metadata = zip(*video_inputs)
            videos = list(videos)
            video_metadata = list(video_metadata)
        else:
            videos, video_metadata = None, None
        return images, videos, video_metadata, (video_kwargs or {})


def normalize_model_key(model: str) -> str:
    """Return canonical short key for a model (used in collection names)."""
    if model in MODEL_ALIASES:
        return model
    if model in _REVERSE_ALIASES:
        return _REVERSE_ALIASES[model]
    # Custom model: sanitize for use as collection name suffix
    return model.replace("/", "_").replace("-", "_").lower()


def detect_default_model() -> str:
    """Return default model alias (vlm)."""
    return "vlm"


def _cpu_fallback_warning() -> str:
    if platform.system() == "Darwin" and platform.machine() == "x86_64":
        return (
            "Warning: Intel Macs cannot use Metal acceleration for the "
            "local backend. CPU inference will be impractically slow; "
            "use --backend gemini instead."
        )
    return "Warning: No GPU detected, local inference will be very slow."


def _resolve_local_pretrained_path(model_alias_or_name: str) -> str:
    """Resolve VLM model alias to local pretrained folder or HuggingFace ID."""
    def _is_valid_model_dir(path: Path) -> bool:
        return (
            path.exists()
            and path.is_dir()
            and (path / "config.json").exists()
            and (path / "preprocessor_config.json").exists()
        )

    # 1️⃣ Normalize the name for alias lookup
    name_lower = model_alias_or_name.lower()
    alias_path = MODEL_ALIASES.get(name_lower)
    if alias_path:
        cand = Path(alias_path)
        if _is_valid_model_dir(cand):
            return str(cand.resolve())

    # 2️⃣ If the user supplied an absolute/relative path directly
    cand = Path(model_alias_or_name)
    if _is_valid_model_dir(cand):
        return str(cand.resolve())

    # 3️⃣ Check known local pretrained directories.
    for known_dir in (_DEFAULT_VLM_PRETRAINED_DIR, _LEGACY_QWEN_PRETRAINED_DIR):
        if _is_valid_model_dir(known_dir):
            return str(known_dir.resolve())

    # 4️⃣ Fallback to the original identifier (could be a HuggingFace hub ID)
    return model_alias_or_name


class LocalEmbedder(BaseEmbedder):
    """Local VLM Embedding backend (local GPU inference)."""

    def __init__(
        self,
        model_name: str = "vlm",
        dimensions: int = 768,
        quantize: bool | None = None,
    ):
        self._model_name = _resolve_local_pretrained_path(model_name)
        self._dimensions = dimensions
        self._quantize = quantize  # None = auto-detect
        self._model = None
        self._processor = None

    def _load_model(self):
        if self._model is not None:
            return

        _validate_local_torch_stack()

        try:
            import torch
            import torch.nn.functional as F  # noqa: F401
            from transformers.models.qwen3_vl.modeling_qwen3_vl import (
                Qwen3VLPreTrainedModel,
                Qwen3VLModel,
                Qwen3VLConfig,
            )
            from transformers.models.qwen3_vl.processing_qwen3_vl import Qwen3VLProcessor
            from transformers.cache_utils import Cache
            from transformers.utils import TransformersKwargs
            from transformers.processing_utils import Unpack
        except ImportError as e:
            raise LocalModelError(
                f"Missing dependencies for local backend: {e}\n\n"
                "Install with: uv tool install \".[local]\"\n"
                "For 4-bit quantization: uv tool install \".[local-quantized]\""
            ) from e

        # Check if model is already cached locally
        try:
            from huggingface_hub import try_to_load_from_cache
            cached = try_to_load_from_cache(self._model_name, "config.json")
            is_cached = cached is not None and not isinstance(cached, str) or (isinstance(cached, str) and os.path.exists(cached))
        except Exception:
            is_cached = False

        if is_cached:
            print(f"Loading {self._model_name}...", file=sys.stderr)
        else:
            print(
                f"Downloading {self._model_name} (this only happens once)...",
                file=sys.stderr,
            )

        # Determine device and dtype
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

        # 4-bit quantization: explicit flag or auto-detect
        quantization_config = None
        want_quantize = self._quantize
        if device == "cuda":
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
            except ImportError:
                if self._quantize is True:
                    raise LocalModelError(
                        "4-bit quantization requested but bitsandbytes is not installed.\n\n"
                        "Install with: uv tool install \".[local-quantized]\""
                    )
        elif want_quantize and device != "cuda":
            if self._quantize is True:
                raise LocalModelError(
                    "4-bit quantization requires CUDA (NVIDIA GPU). "
                    f"Current device: {device}"
                )

        # Build the model class dynamically to avoid top-level imports
        _PreTrained = Qwen3VLPreTrainedModel
        _Model = Qwen3VLModel
        _Config = Qwen3VLConfig
        _Cache = Cache
        _TransformersKwargs = TransformersKwargs
        _Unpack = Unpack

        class _Qwen3VLForEmbedding(_PreTrained):
            """Qwen3-VL wrapper that exposes last_hidden_state for pooling."""

            def __init__(self, config):
                super().__init__(config)
                self.model = _Model(config)
                self.post_init()

            def get_input_embeddings(self):
                return self.model.get_input_embeddings()

            def set_input_embeddings(self, value):
                self.model.set_input_embeddings(value)

            def forward(
                self,
                input_ids=None,
                attention_mask=None,
                position_ids=None,
                past_key_values=None,
                inputs_embeds=None,
                pixel_values=None,
                pixel_values_videos=None,
                image_grid_thw=None,
                video_grid_thw=None,
                cache_position=None,
                **kwargs,
            ):
                return self.model(
                    input_ids=input_ids,
                    pixel_values=pixel_values,
                    pixel_values_videos=pixel_values_videos,
                    image_grid_thw=image_grid_thw,
                    video_grid_thw=video_grid_thw,
                    position_ids=position_ids,
                    attention_mask=attention_mask,
                    past_key_values=past_key_values,
                    inputs_embeds=inputs_embeds,
                    cache_position=cache_position,
                    **kwargs,
                )

        try:
            self._processor = Qwen3VLProcessor.from_pretrained(
                self._model_name,
                padding_side="right",
                local_files_only=True,
            )

            load_kwargs = dict(trust_remote_code=True)
            if device == "mps":
                # MPS SDPA crashes on grouped-query attention (mismatched
                # head counts in batched matmul).  Use eager attention.
                load_kwargs["attn_implementation"] = "eager"
                # transformers >=5.3 has a spurious assertion that reports
                # "Video features and video tokens do not match" even when
                # the counts are identical.  Disable the check on MPS.
                os.environ.setdefault("TRANSFORMERS_DISABLE_TORCH_CHECK", "1")

            active_quantization = quantization_config
            model = None
            try:
                if active_quantization is not None:
                    load_kwargs["quantization_config"] = active_quantization
                else:
                    load_kwargs["torch_dtype"] = dtype
                model = _Qwen3VLForEmbedding.from_pretrained(
                    self._model_name,
                    local_files_only=True,
                    **load_kwargs,
                )
            except Exception as e:
                if active_quantization is not None and _is_bnb_set_submodule_error(e):
                    print(
                        "Warning: 4-bit quantization is not compatible with the "
                        "current torch/transformers stack on this machine. "
                        "Retrying local model load without quantization.",
                        file=sys.stderr,
                    )
                    active_quantization = None
                    load_kwargs.pop("quantization_config", None)
                    load_kwargs["torch_dtype"] = dtype
                    try:
                        model = _Qwen3VLForEmbedding.from_pretrained(
                            self._model_name, **load_kwargs,
                        )
                    except Exception as retry_exc:
                        if not _is_cuda_oom(retry_exc):
                            raise
                        print(
                            "Warning: CUDA ran out of memory while loading the "
                            "local embedder. Falling back to CPU.",
                            file=sys.stderr,
                        )
                        active_quantization = None
                        load_kwargs["torch_dtype"] = torch.float32
                        model = _Qwen3VLForEmbedding.from_pretrained(
                            self._model_name, **load_kwargs,
                        )
                        device = "cpu"
                elif device == "cuda" and _is_cuda_oom(e):
                    print(
                        "Warning: CUDA ran out of memory while loading the "
                        "local embedder. Falling back to CPU.",
                        file=sys.stderr,
                    )
                    active_quantization = None
                    load_kwargs.pop("quantization_config", None)
                    load_kwargs["torch_dtype"] = torch.float32
                    model = _Qwen3VLForEmbedding.from_pretrained(
                        self._model_name, **load_kwargs,
                    )
                    device = "cpu"
                else:
                    raise

            self._model = model
            if active_quantization is None:
                self._model = self._model.to(device)
            self._model.eval()
            print(f"Model loaded on {device}", file=sys.stderr)

        except Exception as e:
            raise LocalModelError(f"Failed to load {self._model_name}: {e}") from e

    @staticmethod
    def _pooling_last(hidden_state, attention_mask):
        """Pool at the last non-padded token position."""
        import torch
        flipped = attention_mask.flip(dims=[1])
        last_pos = flipped.argmax(dim=1)
        col = attention_mask.shape[1] - last_pos - 1
        row = torch.arange(hidden_state.shape[0], device=hidden_state.device)
        return hidden_state[row, col]

    @staticmethod
    def _truncate_and_normalize(embedding, target_dims):
        """MRL dimension truncation: slice first N dims, then L2-normalize."""
        import torch
        import torch.nn.functional as F
        truncated = embedding[:target_dims]
        norm = torch.linalg.norm(truncated)
        if norm > 0:
            truncated = truncated / norm
        return truncated.cpu().float().tolist()

    def _embed_prepared_video(
        self,
        *,
        prompt_video_value: str,
        video_path_for_sampling: Path,
        verbose: bool = False,
        start_time: float | None = None,
        end_time: float | None = None,
    ) -> list[float]:
        import torch
        import torch.nn.functional as F

        t0 = time.monotonic()
        conversation = [
            {
                "role": "system",
                "content": [{"type": "text", "text": "Represent the video for retrieval."}],
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "video",
                        "video": prompt_video_value,
                        "fps": 0.5,
                        "max_frames": 12,
                        "max_pixels": 360 * 360,
                    },
                ],
            },
        ]

        text = self._processor.apply_chat_template(
            conversation, tokenize=False, add_generation_prompt=True,
        )

        videos, video_metadata, video_kwargs = _sample_video_fast(
            video_path_for_sampling,
            target_fps=0.5,
            max_frames=12,
            start_time=start_time,
            end_time=end_time,
        )
        inputs = self._processor(
            text=[text],
            images=None,
            videos=videos,
            video_metadata=video_metadata,
            return_tensors="pt",
            padding=True,
            **video_kwargs,
        )
        inputs = {k: v.to(self._model.device) for k, v in inputs.items()}

        use_cuda = torch.cuda.is_available()
        with torch.inference_mode(), torch.amp.autocast("cuda", dtype=torch.float16, enabled=use_cuda):
            outputs = self._model(**inputs)
            embeddings = self._pooling_last(
                outputs.last_hidden_state, inputs["attention_mask"],
            )
            embeddings = F.normalize(embeddings, p=2, dim=-1)

        result = self._truncate_and_normalize(embeddings[0], self._dimensions)
        elapsed = time.monotonic() - t0
        if verbose:
            print(
                f"    [verbose] dims={len(result)}, "
                f"inference_time={elapsed:.2f}s",
                file=sys.stderr,
            )
        return result

    def embed_video_chunk(self, chunk_path: str | Path, verbose: bool = False) -> list[float]:
        self._load_model()

        chunk_path = Path(chunk_path)
        if not chunk_path.exists():
            raise LocalModelError(f"Chunk file not found: {chunk_path}")

        if verbose:
            size_kb = os.path.getsize(chunk_path) / 1024
            print(f"    [verbose] embedding {size_kb:.0f}KB chunk locally", file=sys.stderr)
        return self._embed_prepared_video(
            prompt_video_value=str(chunk_path.resolve()),
            video_path_for_sampling=chunk_path,
            verbose=verbose,
        )

    def embed_video_span(
        self,
        source_path: str | Path,
        start_time: float,
        end_time: float,
        verbose: bool = False,
    ) -> list[float]:
        """Embed a time span directly from the source video without creating a temp chunk file."""
        self._load_model()
        source_path = Path(source_path)
        if not source_path.exists():
            raise LocalModelError(f"Video file not found: {source_path}")

        if verbose:
            print(
                f"    [verbose] embedding span {start_time:.2f}s-{end_time:.2f}s locally",
                file=sys.stderr,
            )

        return self._embed_prepared_video(
            prompt_video_value=str(source_path.resolve()),
            video_path_for_sampling=source_path,
            verbose=verbose,
            start_time=start_time,
            end_time=end_time,
        )

    def embed_query(self, query_text: str, verbose: bool = False) -> list[float]:
        self._load_model()

        import torch
        import torch.nn.functional as F

        t0 = time.monotonic()

        conversation = [
            {
                "role": "system",
                "content": [{"type": "text", "text": "Retrieve videos relevant to the query."}],
            },
            {
                "role": "user",
                "content": [{"type": "text", "text": query_text}],
            },
        ]

        prompt = self._processor.apply_chat_template(
            conversation, tokenize=False, add_generation_prompt=True,
        )

        inputs = self._processor(
            text=[prompt],
            return_tensors="pt",
            padding=True,
        )
        inputs = {k: v.to(self._model.device) for k, v in inputs.items()}

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        use_cuda = torch.cuda.is_available()
        with torch.inference_mode(), torch.amp.autocast("cuda", dtype=torch.float16, enabled=use_cuda):
            outputs = self._model(**inputs)
            embeddings = self._pooling_last(
                outputs.last_hidden_state, inputs["attention_mask"],
            )
            embeddings = F.normalize(embeddings, p=2, dim=-1)

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        result = self._truncate_and_normalize(embeddings[0], self._dimensions)
        elapsed = time.monotonic() - t0

        if verbose:
            print(
                f"    [verbose] query embedding: dims={len(result)}, "
                f"inference_time={elapsed:.2f}s",
                file=sys.stderr,
            )

        return result

    def embed_image(self, image_path: str, verbose: bool = False) -> list[float]:
        self._load_model()

        import torch
        import torch.nn.functional as F
        from qwen_vl_utils import process_vision_info

        image_path = Path(image_path)
        if not image_path.exists():
            raise LocalModelError(f"Image file not found: {image_path}")

        t0 = time.monotonic()

        conversation = [
            {
                "role": "system",
                "content": [{"type": "text", "text": "Retrieve videos relevant to the query."}],
            },
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": "file://" + str(image_path.resolve())},
                ],
            },
        ]

        text = self._processor.apply_chat_template(
            conversation, tokenize=False, add_generation_prompt=True,
        )

        images, videos, video_metadata, video_kwargs = _prepare_video_inputs(
            process_vision_info,
            conversation,
            image_path,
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
        inputs = {k: v.to(self._model.device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = self._model(**inputs)
            embeddings = self._pooling_last(
                outputs.last_hidden_state, inputs["attention_mask"],
            )
            embeddings = F.normalize(embeddings, p=2, dim=-1)

        result = self._truncate_and_normalize(embeddings[0], self._dimensions)
        elapsed = time.monotonic() - t0

        if verbose:
            print(
                f"  [verbose] image embedding: dims={len(result)}, "
                f"inference_time={elapsed:.2f}s",
                file=sys.stderr,
            )

        return result

    def dimensions(self) -> int:
        return self._dimensions
