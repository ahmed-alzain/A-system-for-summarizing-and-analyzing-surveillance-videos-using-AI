"use client";

import { useState } from "react";

import {
  summarizeVideoUpload,
  type SummarizeVideoResult,
  crowdCountVideoUpload,
  type CrowdCountResult,
} from "./api";

export function useSummarizeUpload() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<SummarizeVideoResult | null>(null);

  async function run(file: File) {
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await summarizeVideoUpload.call(file);
      setResult(response);
      return response;
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "حدث خطأ غير متوقع أثناء التلخيص";
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }

  return { run, loading, error, result };
}

export function useCrowdCountUpload() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CrowdCountResult | null>(null);

  async function run(file: File) {
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const response = await crowdCountVideoUpload.call(file);
      setResult(response);
      return response;
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "حدث خطأ غير متوقع أثناء تحليل الحشود";
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  }

  return { run, loading, error, result };
}

