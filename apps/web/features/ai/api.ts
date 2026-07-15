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

export function toAbsoluteMediaUrl(path?: string | null) {
  if (!path) {
    return null;
  }

  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }

  return `${API_BASE_URL}${path}`;
}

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


// Crowd Counting Types & API calls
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
