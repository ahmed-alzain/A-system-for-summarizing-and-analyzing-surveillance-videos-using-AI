export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export type SummarizationTimelineSegment = {
  start_time: number;
  end_time: number;
  duration: number;
};

export type SummarizeVideoResult = {
  video_name: string;
  total_frames: number;
  fps?: number | null;
  width?: number | null;
  height?: number | null;
  motion_frame_count: number;
  segment_count: number;
  output_dir: string;
  summary_video?: string | null;
  summary_video_url?: string | null;
  source_video_url?: string | null;
  timeline_file: string;
  evaluation_file?: string | null;
  segments: Array<Record<string, unknown>>;
  timeline: SummarizationTimelineSegment[];
};

export type TaskStatusResponse = {
  task_id: string;
  status: string;
  progress: number;
  stage: string;
  ready: boolean;
  result?: unknown;
  error?: string;
};

export function toAbsoluteMediaUrl(path?: string | null) {
  if (!path) return null;
  if (path.startsWith("http://") || path.startsWith("https://")) return path;
  return `${API_BASE_URL}${path}`;
}

/** Submit a file for async summarization and get a task_id to poll. */
export async function submitSummarizeAsync(
  file: File,
  useGpu?: boolean,
): Promise<string> {
  const formData = new FormData();
  formData.append("video", file);
  formData.append("config", JSON.stringify({ use_gpu: !!useGpu }));

  const response = await fetch(
    `${API_BASE_URL}/ai/summarize-upload/async`,
    { method: "POST", body: formData },
  );
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || "فشل رفع الفيديو");
  }
  const data = await response.json();
  return data.task_id as string;
}

/** Poll a task until it finishes, calling onProgress each cycle. */
export async function pollTaskStatus(
  taskId: string,
  onProgress: (percent: number, stage: string) => void,
  signal?: AbortSignal,
): Promise<unknown> {
  while (true) {
    if (signal?.aborted) throw new Error("تم إلغاء الطلب");

    const res = await fetch(`${API_BASE_URL}/ai/tasks/${taskId}`);
    if (!res.ok) throw new Error(`فشل في جلب حالة المهمة: ${res.statusText}`);

    const data: TaskStatusResponse = await res.json();
    const progressPct = data.progress ?? 0;
    onProgress(progressPct, data.stage ?? "processing");

    if (data.ready) {
      if (data.status === "SUCCESS" && data.result) {
        return data.result;
      } else {
        throw new Error(data.error || "فشلت المهمة");
      }
    }

    // ── Adaptive polling ──
    // Poll faster at the start to show quick updates, slower near the end
    // since the final extraction can take time.
    let pollInterval: number;
    if (progressPct < 30) {
      pollInterval = 500;   // Fast at start
    } else if (progressPct < 70) {
      pollInterval = 800;   // Medium
    } else {
      pollInterval = 1200;  // Slower near completion
    }

    await new Promise((r) => setTimeout(r, pollInterval));
  }
}

export async function submitSearchIndexAsync(
  file: File,
  chunkDuration = 30,
  overlap = 10,
  backend = "local",
  model?: string,
): Promise<string> {
  const formData = new FormData();
  formData.append("video", file);
  formData.append("chunk_duration", chunkDuration.toString());
  formData.append("overlap", overlap.toString());
  formData.append("backend", backend);
  if (model) {
    formData.append("model", model);
  }

  const response = await fetch(
    `${API_BASE_URL}/ai/search/index-upload/async`,
    { method: "POST", body: formData },
  );
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || "فشل رفع الفيديو للفهرسة");
  }
  const data = await response.json();
  return data.task_id as string;
}

/** Legacy sync upload (still works for simple cases). */
export const summarizeVideoUpload = {
  endpoint: "/ai/summarize-upload",
  async call(file: File): Promise<SummarizeVideoResult> {
    const formData = new FormData();
    formData.append("video", file);
    const response = await fetch(`${API_BASE_URL}/ai/summarize-upload`, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(errorText || "فشل رفع الفيديو أو تلخيصه");
    }
    return response.json();
  },
};

// ── Crowd Counting ──

export type CrowdRecord = {
  frame_id: number;
  timestamp: number;
  count: number;
};

export type CrowdCountResult = {
  video_name: string;
  total_frames: number;
  max_count: number;
  avg_count: number;
  unique_objects: number;
  processing_time_sec: number;
  fps?: number | null;
  annotated_video?: string | null;
  annotated_video_url?: string | null;
  source_video_url?: string | null;
  timeline_file: string;
  crowd_records: CrowdRecord[];
};

export const crowdCountVideoUpload = {
  endpoint: "/ai/crowd-count-upload",
  async call(file: File): Promise<CrowdCountResult> {
    const formData = new FormData();
    formData.append("video", file);
    const response = await fetch(`${API_BASE_URL}/ai/crowd-count-upload`, {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(errorText || "فشل رفع الفيديو أو تحليل الحشود");
    }
    return response.json();
  },
};

export const getCrowdCountResult = {
  endpoint: (videoName: string) => `/ai/crowd-count/results/${videoName}`,
  async call(videoName: string): Promise<CrowdCountResult> {
    const response = await fetch(`${API_BASE_URL}/ai/crowd-count/results/${videoName}`);
    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(errorText || "فشل جلب نتائج تحليل الحشود");
    }
    return response.json();
  },
};

// ── Video Search (SentrySearch) ──

export type SearchResultItem = {
  id: string;
  video_name: string;
  timestamp_start: number;
  timestamp_end: number;
  time_range_str: string;
  confidence_score: number;
  score_percentage: number;
  clip_url?: string | null;
  clip_path?: string | null;
  source_video_url?: string | null;
  description?: string | null;
  yolo_detected_people?: number | null;
  yolo_unique_tracks?: number | null;
  yolo_moving_tracks?: number | null;
  yolo_confidence?: number | null;
};

export type SearchQueryResponse = {
  query: string;
  total_matches: number;
  results: SearchResultItem[];
};

export type SearchIndexResponse = {
  message: string;
  indexed_chunks: number;
  indexed_files: number;
  total_chunks: number;
  video_name: string;
};

export type SearchStatsResponse = {
  total_chunks: number;
  total_files: number;
  vector_store_path: string;
  indexed_filenames: string[];
};

export async function searchVideoText(
  query: string,
  topK = 10,
  confidenceThreshold = 0.35,
  backend = "local",
  model?: string,
  sourceVideoName?: string,
  rerank = true,
): Promise<SearchQueryResponse> {
  const res = await fetch(`${API_BASE_URL}/ai/search/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      top_k: topK,
      confidence_threshold: confidenceThreshold,
      backend,
      rerank,
      ...(model && { model }),
      ...(sourceVideoName && { source_video_name: sourceVideoName }),
    }),
  });
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || "فشل البحث النصي");
  }
  return res.json();
}

export async function searchVideoImage(
  imageFile: File,
  topK = 10,
  confidenceThreshold = 0.35,
  backend = "local",
  model?: string,
  sourceVideoName?: string,
): Promise<SearchQueryResponse> {
  const formData = new FormData();
  formData.append("image", imageFile);
  formData.append("top_k", topK.toString());
  formData.append("confidence_threshold", confidenceThreshold.toString());
  formData.append("backend", backend);
  if (model) {
    formData.append("model", model);
  }
  if (sourceVideoName) {
    formData.append("source_video_name", sourceVideoName);
  }

  const res = await fetch(`${API_BASE_URL}/ai/search/query-image`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || "فشل البحث بواسطة الصورة");
  }
  return res.json();
}

export async function indexVideoUpload(
  videoFile: File,
  chunkDuration = 30,
  overlap = 10,
  backend = "local",
  model?: string,
): Promise<SearchIndexResponse> {
  const formData = new FormData();
  formData.append("video", videoFile);
  formData.append("chunk_duration", chunkDuration.toString());
  formData.append("overlap", overlap.toString());
  formData.append("backend", backend);
  if (model) {
    formData.append("model", model);
  }

  const res = await fetch(`${API_BASE_URL}/ai/search/index-upload`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.text();
    throw new Error(err || "فشلت فهرسة الفيديو");
  }
  return res.json();
}

export async function getSearchStats(backend = "local"): Promise<SearchStatsResponse> {
  const res = await fetch(`${API_BASE_URL}/ai/search/stats?backend=${backend}`);
  if (!res.ok) throw new Error("فشل جلب إحصائيات البحث");
  return res.json();
}


