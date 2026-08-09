from __future__ import annotations

import os
import glob
from pathlib import Path
from typing import Any, Callable

from loguru import logger
from fastapi import HTTPException

from apps.api.app.config import DATA_DIR, RESULTS_DIR, UPLOADS_DIR, VIDEO_EXTENSIONS
from apps.api.features.ai.search_yolo_verifier import (
    get_search_yolo_verifier,
    query_needs_person_verification,
)

try:
    try:
        from apps.api.features.ai.sentrysearch.store import SentryStore
        from apps.api.features.ai.sentrysearch.chunker import (
            chunk_video,
            is_still_frame_chunk,
            _get_video_duration,
            expected_chunk_spans,
        )
        from apps.api.features.ai.sentrysearch.embedder import get_embedder, reset_embedder
        from apps.api.features.ai.sentrysearch.search import search_footage, search_footage_by_image
        from apps.api.features.ai.sentrysearch.trimmer import trim_clip, _fmt_time, _safe_filename
        from apps.api.features.ai.sentrysearch.local_embedder import is_still_video_span
    except ImportError:
        from sentrysearch.store import SentryStore
        from sentrysearch.chunker import chunk_video, is_still_frame_chunk, _get_video_duration, expected_chunk_spans
        from sentrysearch.embedder import get_embedder, reset_embedder
        from sentrysearch.search import search_footage, search_footage_by_image
        from sentrysearch.trimmer import trim_clip, _fmt_time, _safe_filename
        from sentrysearch.local_embedder import is_still_video_span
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
    _get_video_duration = None
    expected_chunk_spans = None
    is_still_video_span = None
    _fmt_time = lambda s: f"{int(s)}s"
    _safe_filename = lambda src, s, e: f"clip_{int(s)}-{int(e)}.mp4"


SEARCH_DB_DIR = DATA_DIR / "vectordb" / "sentrysearch"
SEARCH_DB_DIR.mkdir(parents=True, exist_ok=True)


def get_search_store(backend: str = "local") -> SentryStore:
    """Return a SentryStore instance connected to project's vector DB."""
    return SentryStore(db_path=str(SEARCH_DB_DIR), backend=backend)


def _resolve_source_file_for_search(
    store: SentryStore,
    source_video_name: str | None,
) -> str | None:
    """Resolve a UI-provided video filename to the indexed absolute source path."""
    if not source_video_name:
        return None
    target_name = Path(source_video_name).name.strip()
    if not target_name:
        return None

    stats = store.get_stats()
    matches = [
        source_file
        for source_file in stats.get("source_files", [])
        if Path(source_file).name == target_name
    ]
    if len(matches) == 1:
        return matches[0]
    return None


def index_video_search(
    video_path: str | Path,
    chunk_duration: int = 30,
    overlap: int = 10,
    backend: str = "local",
    model: str = "vlm",
    progress_callback: Callable[[int, str], None] | None = None,
) -> dict[str, Any]:
    """Index a video into the SentrySearch ChromaDB vector store using the exact sentrysearch workflow."""
    try:
        video_path = Path(video_path).resolve()
        if not video_path.exists():
            raise HTTPException(status_code=404, detail=f"Video file not found: {video_path}")

        embedder = get_embedder(backend=backend, model=model)
        store = get_search_store(backend=backend)

        source_file = str(video_path)
        video_name = video_path.name

        # 1. Skip check: If all expected chunks are already indexed
        try:
            duration = _get_video_duration(source_file)
            spans = expected_chunk_spans(duration, chunk_duration=chunk_duration, overlap=overlap)

            is_already_indexed = bool(spans and all(store.has_chunk(store.make_chunk_id(source_file, s)) for s, _ in spans))

            if not is_already_indexed and spans:
                stats = store.get_stats()
                indexed_files = stats.get("source_files", [])
                for existing_file in indexed_files:
                    if Path(existing_file).name == video_name or Path(existing_file).stem == video_path.stem:
                        if all(store.has_chunk(store.make_chunk_id(existing_file, s)) for s, _ in spans):
                            is_already_indexed = True
                            source_file = existing_file
                            break

            if is_already_indexed:
                stats = store.get_stats()
                skip_msg = f"تم الاعتماد على الفهرسة المسبقة للفيديو ({video_name}) وتوفير وقت المعالجة ⚡"
                print(skip_msg, flush=True)
                logger.info(skip_msg)
                if progress_callback:
                    progress_callback(100, "تم الاعتماد على الفهرسة المسبقة! ⚡")
                return {
                    "message": skip_msg,
                    "indexed_chunks": 0,
                    "indexed_files": 1,
                    "total_chunks": stats.get("total_chunks", 0),
                    "video_name": video_name,
                    "already_indexed": True,
                }
        except Exception as exc:
            logger.warning("Check index skip error: {}", exc)

        if progress_callback:
            progress_callback(5, "جارٍ تجهيز الفيديو للفهرسة")

        # 2. Chunking & Indexing
        spans = expected_chunk_spans(
            _get_video_duration(source_file),
            chunk_duration=chunk_duration,
            overlap=overlap,
        )
        use_direct_span_embedding = (
            backend == "local"
            and hasattr(embedder, "embed_video_span")
            and is_still_video_span is not None
        )
        chunks = None if use_direct_span_embedding else chunk_video(
            source_file,
            chunk_duration=chunk_duration,
            overlap=overlap,
        )
        total_chunks = len(spans if use_direct_span_embedding else chunks)
        new_count = 0
        pending_chunks: list[dict[str, Any]] = []
        batch_size = 8

        if progress_callback:
            progress_callback(15, f"تم تقسيم الفيديو إلى {total_chunks} شرائح")

        def flush_pending(stage_percent: int, stage_label: str) -> None:
            nonlocal new_count, pending_chunks
            if not pending_chunks:
                return
            store.add_chunks(pending_chunks)
            new_count += len(pending_chunks)
            pending_chunks = []
            if progress_callback:
                progress_callback(stage_percent, stage_label)

        for idx, span in enumerate(spans, 1):
            chunk_start = float(span[0])
            chunk_end = float(span[1])
            chunk_id = store.make_chunk_id(source_file, chunk_start)

            # Skip chunk if already in ChromaDB
            if store.has_chunk(chunk_id):
                msg = f"Skipping chunk {idx}/{total_chunks} (already indexed)"
                print(msg, flush=True)
                logger.info(msg)
                continue

            log_str = f"Indexing file 1/1: {video_name} [chunk {idx}/{total_chunks}]"
            print(log_str, flush=True)
            logger.info(log_str)

            if progress_callback:
                progress_pct = 15 + int((idx / max(total_chunks, 1)) * 70)
                progress_callback(progress_pct, f"جارٍ استخراج المتجهات للشريحة {idx}/{total_chunks}")

            if use_direct_span_embedding:
                if is_still_video_span(source_file, chunk_start, chunk_end):
                    msg = f"Skipping chunk {idx}/{total_chunks} (still frame)"
                    print(msg, flush=True)
                    logger.info(msg)
                    continue
                embedding = embedder.embed_video_span(
                    source_file,
                    chunk_start,
                    chunk_end,
                    verbose=False,
                )
            else:
                chunk = chunks[idx - 1]
                chunk_path = chunk["chunk_path"]
                if is_still_frame_chunk and is_still_frame_chunk(chunk_path):
                    msg = f"Skipping chunk {idx}/{total_chunks} (still frame)"
                    print(msg, flush=True)
                    logger.info(msg)
                    continue
                embedding = embedder.embed_video_chunk(chunk_path, verbose=False)

            pending_chunks.append({
                "source_file": source_file,
                "start_time": chunk_start,
                "end_time": chunk_end,
                "embedding": embedding,
            })

            if len(pending_chunks) >= batch_size:
                save_progress = 85 + int((idx / max(total_chunks, 1)) * 10)
                flush_pending(save_progress, "جارٍ حفظ دفعة من الفهرس في ChromaDB")

        flush_pending(96, "جارٍ إنهاء حفظ الفهرس في ChromaDB")

        if progress_callback:
            progress_callback(99, "جارٍ تحديث إحصائيات الفهرس")
        stats = store.get_stats()
        summary_msg = (
            f"Indexed {new_count} new chunks from 1 files. "
            f"Total: {stats['total_chunks']} chunks from {stats['unique_source_files']} files."
        )
        print(summary_msg, flush=True)
        logger.info(summary_msg)

        return {
            "message": summary_msg,
            "indexed_chunks": new_count,
            "indexed_files": 1,
            "total_chunks": stats["total_chunks"],
            "video_name": video_name,
        }
    except Exception as exc:
        logger.exception("Video indexing failed")
        raise HTTPException(status_code=500, detail=f"Indexing error: {str(exc)}") from exc


def search_video_text(
    query: str,
    top_k: int = 10,
    confidence_threshold: float = 0.35,
    backend: str = "local",
    rerank: bool = True,
    event_padding: float = 10.0,
    source_video_name: str | None = None,
) -> dict[str, Any]:
    """Perform natural language semantic search over indexed videos."""
    try:
        embedder = get_embedder(backend=backend)
        store = get_search_store(backend=backend)
        source_file = _resolve_source_file_for_search(store, source_video_name)

        raw_hits = search_footage(
            query=query,
            store=store,
            n_results=top_k,
            verbose=False,
            source_file=source_file,
        )

        if rerank and raw_hits:
            try:
                import tempfile
                from apps.api.features.ai.sentrysearch.qwen_reranker import QwenReranker
                from apps.api.features.ai.sentrysearch.reranker import rerank_results

                reranker = QwenReranker(model_name="vlm").load()
                with tempfile.TemporaryDirectory(prefix="sentrysearch_rerank_") as candidate_dir:
                    raw_hits = rerank_results(query, raw_hits, reranker, candidate_dir=candidate_dir, verbose=False)
            except Exception as rerank_err:
                logger.warning(f"Rerank unavailable, falling back to embedding order: {rerank_err}")

        if query_needs_person_verification(query) and raw_hits:
            try:
                verifier = get_search_yolo_verifier()
                verified_hits: list[dict[str, Any]] = []
                for hit in raw_hits:
                    verified = dict(hit)
                    yolo_score = verifier.score_candidate(
                        verified.get("source_file", ""),
                        float(verified.get("start_time", 0.0)),
                        float(verified.get("end_time", 0.0)),
                    )
                    verified["yolo_detected_people"] = yolo_score.detected_people
                    verified["yolo_unique_tracks"] = yolo_score.unique_tracks
                    verified["yolo_moving_tracks"] = yolo_score.moving_tracks
                    verified["yolo_confidence"] = yolo_score.confidence
                    verified_hits.append(verified)

                raw_hits = sorted(
                    verified_hits,
                    key=lambda item: (
                        item.get("yolo_moving_tracks", 0) > 0,
                        item.get("yolo_detected_people", 0),
                        item.get("yolo_confidence", 0.0),
                        item.get("similarity_score", 0.0),
                    ),
                    reverse=True,
                )
            except Exception as yolo_err:
                logger.warning(f"YOLO verification skipped, keeping semantic order: {yolo_err}")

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

            # Event localization: center clip around event timestamp with 10s before and after by default.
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
                "yolo_detected_people": hit.get("yolo_detected_people"),
                "yolo_unique_tracks": hit.get("yolo_unique_tracks"),
                "yolo_moving_tracks": hit.get("yolo_moving_tracks"),
                "yolo_confidence": hit.get("yolo_confidence"),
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
    top_k: int = 10,
    confidence_threshold: float = 0.35,
    backend: str = "local",
    event_padding: float = 10.0,
    source_video_name: str | None = None,
) -> dict[str, Any]:
    """Perform image-based search over indexed videos."""
    try:
        embedder = get_embedder(backend=backend)
        store = get_search_store(backend=backend)
        source_file = _resolve_source_file_for_search(store, source_video_name)

        raw_hits = search_footage_by_image(
            image_path=str(image_path),
            store=store,
            n_results=top_k,
            verbose=False,
            source_file=source_file,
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

            # Event localization: center clip around event timestamp with 10s before and after by default.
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


