from __future__ import annotations

import os
import subprocess
import logging
import warnings
from contextlib import nullcontext
from typing import Any


DEFAULT_CUDA_ALLOC_CONF = "max_split_size_mb:128,expandable_segments:True,garbage_collection_threshold:0.8"
DEFAULT_CUDA_MEMORY_FRACTION = 0.85
TARGET_CUDA_DEVICE_NAME = os.environ.get("SURVEILLANCE_TARGET_CUDA_DEVICE", "")

logger = logging.getLogger(__name__)


def prepare_cuda_environment() -> None:
    """Set CUDA allocator defaults before torch is imported."""
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", DEFAULT_CUDA_ALLOC_CONF)
    os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")


def _query_nvidia_gpus() -> list[dict[str, Any]]:
    """Return NVIDIA GPUs reported by nvidia-smi."""
    command = [
        "nvidia-smi",
        "--query-gpu=index,name,uuid",
        "--format=csv,noheader",
    ]

    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            text=True,
        )
    except FileNotFoundError:
        return []

    if completed.returncode != 0:
        logger.debug("nvidia-smi failed: %s", completed.stderr.strip())
        return []

    devices: list[dict[str, Any]] = []
    for raw_line in completed.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        parts = [part.strip() for part in line.split(",", 2)]
        if len(parts) != 3:
            continue

        index_raw, name, uuid = parts
        try:
            index = int(index_raw)
        except ValueError:
            continue

        devices.append({"index": index, "name": name, "uuid": uuid})

    return devices


def bootstrap_cuda_environment(target_gpu_name: str = TARGET_CUDA_DEVICE_NAME) -> dict[str, Any]:
    """
    Prepare CUDA early, force the target GPU into CUDA_VISIBLE_DEVICES, and fail fast if it is absent.
    """
    prepare_cuda_environment()

    if os.environ.get("SURVEILLANCE_CUDA_BOOTSTRAPPED") == "1":
        return {
            "selected": True,
            "index": os.environ.get("CUDA_VISIBLE_DEVICES"),
            "name": os.environ.get("SURVEILLANCE_CUDA_DEVICE_NAME"),
            "uuid": os.environ.get("SURVEILLANCE_CUDA_DEVICE_UUID"),
            "cached": True,
        }

    devices = _query_nvidia_gpus()
    if not devices:
        raise RuntimeError(
            "Could not detect NVIDIA GPUs with nvidia-smi. "
            "An NVIDIA GPU is required for this server."
        )

    target = (target_gpu_name or "").strip().lower()
    selected = None
    if target:
        for device in devices:
            if target in device["name"].lower():
                selected = device
                break
    else:
        selected = devices[0]

    if selected is None:
        available = ", ".join(
            f'{device["index"]}: {device["name"]} ({device["uuid"]})' for device in devices
        )
        raise RuntimeError(
            f"Required GPU '{target_gpu_name}' was not found. Available NVIDIA GPUs: {available}"
        )

    os.environ["CUDA_VISIBLE_DEVICES"] = str(selected["index"])
    os.environ["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    os.environ["SURVEILLANCE_CUDA_BOOTSTRAPPED"] = "1"
    os.environ["SURVEILLANCE_CUDA_DEVICE_NAME"] = selected["name"]
    os.environ["SURVEILLANCE_CUDA_DEVICE_UUID"] = selected["uuid"]

    message = (
        "Pinned CUDA_VISIBLE_DEVICES={index} for {name} [{uuid}]".format(
            index=selected["index"],
            name=selected["name"],
            uuid=selected["uuid"],
        )
    )
    logger.info(message)
    print(message)
    return selected


def _coerce_memory_fraction(value: Any, fallback: float = DEFAULT_CUDA_MEMORY_FRACTION) -> float:
    try:
        fraction = float(value)
    except (TypeError, ValueError):
        fraction = fallback
    return max(0.05, min(fraction, 0.99))


def resolve_torch_device(torch_module, device_preference: str = "auto", cuda_memory_fraction: Any = None):
    """Resolve the runtime device and tune CUDA if available."""
    requested = (device_preference or "auto").strip().lower()
    if requested == "cpu":
        return torch_module.device("cpu"), False

    requested_index = None
    if requested.startswith("cuda:") or requested.startswith("gpu:"):
        try:
            requested_index = int(requested.split(":", 1)[1])
        except (IndexError, ValueError):
            requested_index = None

    use_cuda = (
        requested in {"auto", "cuda", "gpu"}
        or requested.startswith("cuda:")
        or requested.startswith("gpu:")
    ) and torch_module.cuda.is_available()

    if not use_cuda:
        return torch_module.device("cpu"), False

    device_count = torch_module.cuda.device_count()
    if requested_index is not None:
        if not (0 <= requested_index < device_count):
            warnings.warn(
                f"Requested CUDA device cuda:{requested_index} is unavailable. "
                f"Detected {device_count} CUDA device(s), so falling back to cuda:0."
            )
            requested_index = 0
        device_index = requested_index
    else:
        device_index = 0
    device = torch_module.device(f"cuda:{device_index}")
    fraction = _coerce_memory_fraction(cuda_memory_fraction)

    try:
        torch_module.cuda.set_device(device)
    except Exception:
        pass

    try:
        torch_module.cuda.set_per_process_memory_fraction(fraction, device=device.index or 0)
    except Exception:
        pass

    try:
        torch_module.backends.cudnn.benchmark = True
    except Exception:
        pass

    try:
        torch_module.backends.cuda.matmul.allow_tf32 = True
    except Exception:
        pass

    try:
        torch_module.backends.cudnn.allow_tf32 = True
    except Exception:
        pass

    try:
        torch_module.set_float32_matmul_precision("high")
    except Exception:
        pass

    return device, True


def resolve_torch_device_by_name(
    torch_module,
    target_device_name: str,
    cuda_memory_fraction: Any = None,
):
    """Resolve a CUDA device by friendly name when possible."""
    target = (target_device_name or "").strip().lower()
    if not target:
        return resolve_torch_device(torch_module, cuda_memory_fraction=cuda_memory_fraction)

    if not torch_module.cuda.is_available():
        return torch_module.device("cpu"), False

    matched_index = None
    for index in range(torch_module.cuda.device_count()):
        device_name = torch_module.cuda.get_device_name(index).lower()
        if target in device_name:
            matched_index = index
            break

    if matched_index is None:
        available = ", ".join(
            torch_module.cuda.get_device_name(i) for i in range(torch_module.cuda.device_count())
        )
        raise RuntimeError(
            f"Could not find a CUDA device matching '{target_device_name}'. "
            f"Available CUDA devices: {available or 'none'}"
        )

    return resolve_torch_device(
        torch_module,
        device_preference=f"cuda:{matched_index}",
        cuda_memory_fraction=cuda_memory_fraction,
    )


def cuda_autocast_context(torch_module, use_cuda: bool, enabled: bool = True):
    """Return an autocast context for CUDA inference when enabled."""
    if use_cuda and enabled:
        if hasattr(torch_module, "autocast"):
            return torch_module.autocast(device_type="cuda", dtype=torch_module.float16)
        return torch_module.cuda.amp.autocast(dtype=torch_module.float16)
    return nullcontext()


def inference_context(torch_module):
    """Return the best available inference context for the installed torch version."""
    if hasattr(torch_module, "inference_mode"):
        return torch_module.inference_mode()
    return torch_module.no_grad()


def warmup_cuda_device(torch_module, device) -> None:
    """Run a tiny CUDA op so the selected GPU is exercised immediately."""
    try:
        if not torch_module.cuda.is_available() or getattr(device, "type", None) != "cuda":
            return
        with torch_module.no_grad():
            tensor = torch_module.zeros((256, 256), device=device)
            tensor = tensor + 1
            del tensor
        torch_module.cuda.synchronize(device)
    except Exception:
        pass


def release_cuda_cache(torch_module) -> None:
    """Release cached CUDA memory after inference when possible."""
    try:
        if torch_module.cuda.is_available():
            torch_module.cuda.empty_cache()
            torch_module.cuda.ipc_collect()
    except Exception:
        pass
