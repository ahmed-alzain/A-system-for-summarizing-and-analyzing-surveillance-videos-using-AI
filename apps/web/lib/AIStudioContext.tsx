"use client";

import React, { createContext, useContext, useState, useCallback } from "react";
import type { SummarizeVideoResult, CrowdCountResult, SearchResultItem, SearchStatsResponse } from "@/features/ai/api";
import { submitSummarizeAsync, pollTaskStatus, crowdCountVideoUpload } from "@/features/ai/api";
import { useToast } from "@/components/Toast";

export interface SummarizationState {
  selectedFile: File | null;
  sourcePreviewUrl: string | null;
  summaryPlaybackError: string | null;
  loading: boolean;
  error: string | null;
  result: SummarizeVideoResult | null;
  progress: number;
  stage: string;
  useGpu: boolean;
}

export interface CrowdCountingState {
  studioMode: "recorded" | "live";
  selectedFile: File | null;
  sourcePreviewUrl: string | null;
  playbackError: string | null;
  loading: boolean;
  error: string | null;
  result: CrowdCountResult | null;
  progress: number;
  stage: string;
  liveSource: string;
  isLiveStreaming: boolean;
  liveCount: number;
  liveMaxCount: number;
  liveUniqueCount: number;
  liveStartTime: number;
  capacityThreshold: string;
  capacityAlertTriggered: boolean;
  selectedCameras: string[];
}

export interface VideoSearchState {
  videoFile: File | null;
  videoFileName: string | null;
  isAnalyzing: boolean;
  isAnalyzed: boolean;
  progress: number;
  stage: string;
  analysisError: string | null;
  analysisStatsMsg: string | null;
  searchMode: "text" | "image";
  query: string;
  queryImage: File | null;
  queryImagePreview: string | null;
  backend: "local" | "gemini" | "qwen-cloud";
  confidence: number;
  isSearching: boolean;
  searchResults: SearchResultItem[];
  searchError: string | null;
  hasSearched: boolean;
  stats: SearchStatsResponse | null;
}

const initialSummarizationState: SummarizationState = {
  selectedFile: null,
  sourcePreviewUrl: null,
  summaryPlaybackError: null,
  loading: false,
  error: null,
  result: null,
  progress: 0,
  stage: "",
  useGpu: false,
};

const initialCrowdCountingState: CrowdCountingState = {
  studioMode: "recorded",
  selectedFile: null,
  sourcePreviewUrl: null,
  playbackError: null,
  loading: false,
  error: null,
  result: null,
  progress: 0,
  stage: "",
  liveSource: "0",
  isLiveStreaming: false,
  liveCount: 0,
  liveMaxCount: 0,
  liveUniqueCount: 0,
  liveStartTime: 0,
  capacityThreshold: "",
  capacityAlertTriggered: false,
  selectedCameras: [],
};

const initialVideoSearchState: VideoSearchState = {
  videoFile: null,
  videoFileName: null,
  isAnalyzing: false,
  isAnalyzed: false,
  progress: 0,
  stage: "",
  analysisError: null,
  analysisStatsMsg: null,
  searchMode: "text",
  query: "",
  queryImage: null,
  queryImagePreview: null,
  backend: "local",
  confidence: 0.35,
  isSearching: false,
  searchResults: [],
  searchError: null,
  hasSearched: false,
  stats: null,
};

interface AIStudioContextType {
  // Summarization
  summarization: SummarizationState;
  setSummarization: React.Dispatch<React.SetStateAction<SummarizationState>>;
  updateSummarization: (patch: Partial<SummarizationState>) => void;
  resetSummarization: () => void;
  runSummarization: (file: File, useGpu: boolean) => Promise<void>;

  // Crowd Counting
  crowdCounting: CrowdCountingState;
  setCrowdCounting: React.Dispatch<React.SetStateAction<CrowdCountingState>>;
  updateCrowdCounting: (patch: Partial<CrowdCountingState>) => void;
  resetCrowdCounting: () => void;
  runCrowdCounting: (file: File) => Promise<void>;

  // Video Search
  videoSearch: VideoSearchState;
  setVideoSearch: React.Dispatch<React.SetStateAction<VideoSearchState>>;
  updateVideoSearch: (patch: Partial<VideoSearchState>) => void;
  resetVideoSearch: () => void;
}

const AIStudioContext = createContext<AIStudioContextType | undefined>(undefined);

export function AIStudioProvider({ children }: { children: React.ReactNode }) {
  const [summarization, setSummarization] = useState<SummarizationState>(initialSummarizationState);
  const [crowdCounting, setCrowdCounting] = useState<CrowdCountingState>(initialCrowdCountingState);
  const [videoSearch, setVideoSearch] = useState<VideoSearchState>(initialVideoSearchState);

  const { showToast } = useToast();

  const updateSummarization = useCallback((patch: Partial<SummarizationState>) => {
    setSummarization((prev) => ({ ...prev, ...patch }));
  }, []);

  const resetSummarization = useCallback(() => {
    setSummarization(initialSummarizationState);
  }, []);

  const runSummarization = useCallback(async (file: File, useGpu: boolean) => {
    setSummarization((prev) => ({
      ...prev,
      selectedFile: file,
      loading: true,
      error: null,
      result: null,
      progress: 0,
      stage: "رفع الملف...",
      summaryPlaybackError: null,
    }));

    const abortController = new AbortController();

    try {
      const taskId = await submitSummarizeAsync(file, useGpu);
      setSummarization((prev) => ({
        ...prev,
        stage: "تم الرفع، في انتظار المعالجة...",
      }));

      const finalResult = (await pollTaskStatus(
        taskId,
        (pct, stg) => {
          setSummarization((prev) => ({
            ...prev,
            progress: pct,
            stage: stg,
          }));
        },
        abortController.signal,
      )) as SummarizeVideoResult;

      setSummarization((prev) => ({
        ...prev,
        result: finalResult,
        progress: 100,
        stage: "اكتمل!",
        loading: false,
      }));
      showToast("تم تلخيص الفيديو بنجاح! 🎉", "success");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "حدث خطأ غير متوقع أثناء التلخيص";
      setSummarization((prev) => ({
        ...prev,
        error: msg,
        loading: false,
      }));
      showToast(msg, "error");
    }
  }, [showToast]);

  const updateCrowdCounting = useCallback((patch: Partial<CrowdCountingState>) => {
    setCrowdCounting((prev) => ({ ...prev, ...patch }));
  }, []);

  const resetCrowdCounting = useCallback(() => {
    setCrowdCounting(initialCrowdCountingState);
  }, []);

  const runCrowdCounting = useCallback(async (file: File) => {
    setCrowdCounting((prev) => ({
      ...prev,
      selectedFile: file,
      loading: true,
      error: null,
      result: null,
      progress: 5,
      stage: "جارٍ رفع الفيديو وإعداده للتحليل...",
      playbackError: null,
    }));

    const timer = setInterval(() => {
      setCrowdCounting((prev) => {
        if (!prev.loading) return prev;
        const currentProgress = prev.progress;
        if (currentProgress >= 94) return prev;

        const increment = Math.floor(Math.random() * 4) + 2;
        const nextProgress = Math.min(94, currentProgress + increment);

        let currentStage = prev.stage;
        if (nextProgress > 15 && nextProgress <= 45) {
          currentStage = "تطبيق نموذج YOLOX لاكتشاف الأشخاص الكائناتي...";
        } else if (nextProgress > 45 && nextProgress <= 75) {
          currentStage = "تشغيل خوارزمية ByteTracker لتتبع الحركة وحساب الكثافة...";
        } else if (nextProgress > 75) {
          currentStage = "توليد الفيديو المعالج وإخراج المنحنى البياني الإحصائي...";
        }

        return {
          ...prev,
          progress: nextProgress,
          stage: currentStage,
        };
      });
    }, 700);

    try {
      const result = await crowdCountVideoUpload.call(file);
      clearInterval(timer);
      setCrowdCounting((prev) => ({
        ...prev,
        result,
        progress: 100,
        stage: "اكتمل!",
        loading: false,
      }));
      showToast("اكتمل تحليل الحشود بنجاح! 📊", "success");
    } catch (err) {
      clearInterval(timer);
      const msg = err instanceof Error ? err.message : "حدث خطأ غير متوقع أثناء تحليل الحشود";
      setCrowdCounting((prev) => ({
        ...prev,
        error: msg,
        progress: 0,
        stage: "",
        loading: false,
      }));
      showToast(msg, "error");
    }
  }, [showToast]);

  const updateVideoSearch = useCallback((patch: Partial<VideoSearchState>) => {
    setVideoSearch((prev) => ({ ...prev, ...patch }));
  }, []);

  const resetVideoSearch = useCallback(() => {
    setVideoSearch(initialVideoSearchState);
  }, []);

  return (
    <AIStudioContext.Provider
      value={{
        summarization,
        setSummarization,
        updateSummarization,
        resetSummarization,
        runSummarization,

        crowdCounting,
        setCrowdCounting,
        updateCrowdCounting,
        resetCrowdCounting,
        runCrowdCounting,

        videoSearch,
        setVideoSearch,
        updateVideoSearch,
        resetVideoSearch,
      }}
    >
      {children}
    </AIStudioContext.Provider>
  );
}

export function useAIStudio() {
  const context = useContext(AIStudioContext);
  if (!context) {
    throw new Error("useAIStudio must be used within an AIStudioProvider");
  }
  return context;
}
