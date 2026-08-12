import { useModel } from '@/lib/ModelContext';
import React from 'react';

// Simple dropdown to select AI model
// Adjust the model options according to the models you support in the backend.
const MODEL_OPTIONS = [
  { value: 'vlm', label: 'VLM 2B' },
  { value: 'gemini-pro', label: 'Gemini Pro' },
  { value: 'gpt-4o', label: 'GPT‑4o' },
];

export function ModelSelector() {
  return null;
}
