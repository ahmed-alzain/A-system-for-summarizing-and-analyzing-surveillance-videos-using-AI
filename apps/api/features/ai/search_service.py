from __future__ import annotations

import os
import glob
from pathlib import Path
from typing import Any

from loguru import logger
from fastapi import HTTPException

from apps.api.app.config import DATA_DIR, RESULTS_DIR, UPLOADS_DIR, VIDEO_EXTENSIONS

try:
    try:
        from apps.api.features.ai.sentrysearch.store import SentryStore
        from apps.api.features.ai.sentrysearch.chunker import chunk_video, is_still_frame_chunk
        from apps.api.features.ai.sentrysearch.embedder import get_embedder, reset_embedder
        from apps.api.features.ai.sentrysearch.search import search_footage, search_footage_by_image
        from apps.api.features.ai.sentrysearch.trimmer import trim_clip, _fmt_time, _safe_filename
    except ImportError:
        from sentrysearch.store import SentryStore
        from sentrysearch.chunker import chunk_video, is_still_frame_chunk
        from sentrysearch.embedder import get_embedder, reset_embedder
        from sentrysearch.search import search_footage, search_footage_by_image
        from sentrysearch.trimmer import trim_clip, _fmt_time, _safe_filename
except Exception as _import_err:
    logger.warning(f"Could not load sentrysearch modules: {_import_err}")
    SentryStore = None
    chunk_video = None
    is_still_frame_chunk = None
    get_embedder = None
    reset_embedder = None
    search_footage = None
    search_footage_by_image = None
    trim_clip = None
    _fmt_time = lambda s: f"{int(s)}s"
    _safe_filename = lambda src, s, e: f"clip_{int(s)}-{int(e)}.mp4"


SEARCH_DB_DIR = DATA_DIR / "vectordb" / "sentrysearch"
SEARCH_DB_DIR.mkdir(parents=True, exist_ok=True)


def get_search_store(backend: str = "local") -> SentryStore:
    """Return a SentryStore instance connected to project's vector DB."""
    return SentryStore(db_path=str(SEARCH_DB_DIR), backend=backend)


def index_video_search(
    video_path: str | Path,
    chunk_duration: int = 30,
    overlap: int = 5,
    backend: str = "local",
    model: str = "qwen8b",
) -> dict[str, Any]:
    """Index a video into the SentrySearch ChromaDB vector store."""
    try:
        video_path = Path(video_path)
        if not video_path.exists():
            raise HTTPException(status_code=404, detail=f"Video file not found: {video_path}")

        embedder = get_embedder(backend=backend, model=model)
        store = get_search_store(backend=backend)

        logger.info(f"Indexing video {video_path.name} with backend={backend}...")

        chunks = chunk_video(str(video_path), chunk_duration=chunk_duration, overlap=overlap)
        new_count = 0
        total_chunks = len(chunks)
        logger.info(f"Video chunking complete: {total_chunks} chunks generated. Extracting embeddings on CUDA GPU...")

        for idx, chunk in enumerate(chunks):
            chunk_path = chunk["chunk_path"]
            start_time = float(chunk["start_time"])
            end_time = float(chunk["end_time"])
            source_file = chunk["source_file"]

            logger.info(f"[{idx + 1}/{total_chunks}] Processing chunk window ({start_time:.0f}s -> {end_time:.0f}s)...")

            if is_still_frame_chunk and is_still_frame_chunk(chunk_path):
                logger.info(f"[{idx + 1}/{total_chunks}] Skipping still frame chunk ({start_time:.0f}s -> {end_time:.0f}s)")
                continue

            embedding = embedder.embed_video_chunk(chunk_path, verbose=False)
            chunk_id = f"{video_path.name}_{int(start_time)}_{int(end_time)}_{idx:03d}"

            store.add_chunk(
                chunk_id=chunk_id,
                embedding=embedding,
                source_file=source_file,
                start_time=start_time,
                end_time=end_time,
            )
            new_count += 1
            logger.info(f"[{idx + 1}/{total_chunks}] Vector saved to ChromaDB index ({start_time:.0f}s -> {end_time:.0f}s).")

        logger.info(f"Indexing complete! Successfully saved {new_count}/{total_chunks} chunks in ChromaDB for {video_path.name}.")

        indexed_files = get_indexed_files_list(backend=backend)

        return {
            "message": f"Successfully indexed {video_path.name}",
            "indexed_chunks": new_count,
            "indexed_files": len(indexed_files),
            "total_chunks": total_chunks,
            "video_name": video_path.name,
        }
    except Exception as exc:
        logger.exception("Video indexing failed")
        raise HTTPException(status_code=500, detail=f"Indexing error: {str(exc)}") from exc


def search_video_text(
    query: str,
    top_k: int = 5,
    confidence_threshold: float = 0.35,
    backend: str = "local",
    rerank: bool = False,
    event_padding: float = 3.0,
) -> dict[str, Any]:
    """Perform natural language semantic search over indexed videos."""
    try:
        embedder = get_embedder(backend=backend)
        store = get_search_store(backend=backend)

        raw_hits = search_footage(
            query=query,
            store=store,
            n_results=top_k,
            verbose=False,
        )

        results = []
        out_clips_dir = RESULTS_DIR / "search_clips"
        out_clips_dir.mkdir(parents=True, exist_ok=True)

        for idx, hit in enumerate(raw_hits):
            score = float(hit.get("similarity_score", 0.0))
            if score < confidence_threshold:
                continue

            source_file = hit.get("source_file", "")
            start_time = float(hit.get("start_time", 0.0))
            end_time = float(hit.get("end_time", 0.0))
            video_name = Path(source_file).name if source_file else "unknown.mp4"

            # Event localization: Center clip around event timestamp with 3s before & 3s after
            event_center = (start_time + end_time) / 2.0
            clip_start = max(0.0, event_center - event_padding)
            clip_end = event_center + event_padding

            clip_filename = _safe_filename(source_file, clip_start, clip_end)
            clip_path = out_clips_dir / clip_filename
            clip_url = f"/results/search_clips/{clip_filename}"
            source_video_url = f"/uploads/{video_name}"

            if not clip_path.exists() and source_file and Path(source_file).exists():
                try:
                    trim_clip(
                        source_file=source_file,
                        start_time=clip_start,
                        end_time=clip_end,
                        output_path=str(clip_path),
                        padding=0.0,
                    )
                except Exception as err:
                    logger.warning(f"Could not trim clip for {video_name}: {err}")
                    clip_url = None

            time_range = f"{_fmt_time(clip_start)} - {_fmt_time(clip_end)}"
            score_pct = int(min(100, max(0, score * 100)))

            results.append({
                "id": f"result-{idx + 1}-{video_name}-{clip_start:.0f}",
                "video_name": video_name,
                "timestamp_start": clip_start,
                "timestamp_end": clip_end,
                "time_range_str": time_range,
                "confidence_score": round(score, 4),
                "score_percentage": score_pct,
                "clip_url": clip_url,
                "clip_path": str(clip_path) if clip_path.exists() else None,
                "source_video_url": source_video_url,
                "description": f"مقطع مطابق في {video_name} بين {time_range}",
            })

        return {
            "query": query,
            "total_matches": len(results),
            "results": results,
        }
    except Exception as exc:
        logger.exception("Text search failed")
        raise HTTPException(status_code=500, detail=f"Search error: {str(exc)}") from exc


def search_video_image(
    image_path: str | Path,
    top_k: int = 5,
    confidence_threshold: float = 0.35,
    backend: str = "local",
    event_padding: float = 3.0,
) -> dict[str, Any]:
    """Perform image-based search over indexed videos."""
    try:
        embedder = get_embedder(backend=backend)
        store = get_search_store(backend=backend)

        raw_hits = search_footage_by_image(
            image_path=str(image_path),
            store=store,
            n_results=top_k,
            verbose=False,
        )

        results = []
        out_clips_dir = RESULTS_DIR / "search_clips"
        out_clips_dir.mkdir(parents=True, exist_ok=True)

        for idx, hit in enumerate(raw_hits):
            score = float(hit.get("similarity_score", 0.0))
            if score < confidence_threshold:
                continue

            source_file = hit.get("source_file", "")
            start_time = float(hit.get("start_time", 0.0))
            end_time = float(hit.get("end_time", 0.0))
            video_name = Path(source_file).name if source_file else "unknown.mp4"

            # Event localization: Center clip around event timestamp with 3s before & 3s after
            event_center = (start_time + end_time) / 2.0
            clip_start = max(0.0, event_center - event_padding)
            clip_end = event_center + event_padding

            clip_filename = _safe_filename(source_file, clip_start, clip_end)
            clip_path = out_clips_dir / clip_filename
            clip_url = f"/results/search_clips/{clip_filename}"
            source_video_url = f"/uploads/{video_name}"

            if not clip_path.exists() and source_file and Path(source_file).exists():
                try:
                    trim_clip(
                        source_file=source_file,
                        start_time=clip_start,
                        end_time=clip_end,
                        output_path=str(clip_path),
                        padding=0.0,
                    )
                except Exception as err:
                    logger.warning(f"Could not trim clip for {video_name}: {err}")
                    clip_url = None

            time_range = f"{_fmt_time(clip_start)} - {_fmt_time(clip_end)}"
            score_pct = int(min(100, max(0, score * 100)))

            results.append({
                "id": f"img-result-{idx + 1}-{video_name}",
                "video_name": video_name,
                "timestamp_start": clip_start,
                "timestamp_end": clip_end,
                "time_range_str": time_range,
                "confidence_score": round(score, 4),
                "score_percentage": score_pct,
                "clip_url": clip_url,
                "clip_path": str(clip_path) if clip_path.exists() else None,
                "source_video_url": source_video_url,
                "description": f"مظهر مطابق للصورة في {video_name} عند {time_range}",
            })

        return {
            "query": f"Image: {Path(image_path).name}",
            "total_matches": len(results),
            "results": results,
        }
    except Exception as exc:
        logger.exception("Image search failed")
        raise HTTPException(status_code=500, detail=f"Image search error: {str(exc)}") from exc


def get_indexed_files_list(backend: str = "local") -> list[str]:
    """Get list of indexed video file names."""
    try:
        store = get_search_store(backend=backend)
        raw_files = store.list_files()
        return [Path(f).name for f in raw_files]
    except Exception:
        return []


def get_search_stats(backend: str = "local") -> dict[str, Any]:
    """Get overall vector DB collection stats."""
    try:
        store = get_search_store(backend=backend)
        total_chunks = store.count_chunks()
        indexed_files = get_indexed_files_list(backend=backend)
        return {
            "total_chunks": total_chunks,
            "total_files": len(indexed_files),
            "vector_store_path": str(SEARCH_DB_DIR),
            "indexed_filenames": indexed_files,
        }
    except Exception as exc:
        return {
            "total_chunks": 0,
            "total_files": 0,
            "vector_store_path": str(SEARCH_DB_DIR),
            "indexed_filenames": [],
            "error": str(exc),
        }


