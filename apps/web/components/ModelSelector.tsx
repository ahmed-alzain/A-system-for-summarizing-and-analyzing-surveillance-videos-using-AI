import { useModel } from '@/lib/ModelContext';
import React from 'react';

// Simple dropdown to select AI model
// Adjust the model options according to the models you support in the backend.
const MODEL_OPTIONS = [
  { value: 'qwen8b', label: 'Qwen 8B' },
  { value: 'gemini-pro', label: 'Gemini Pro' },
  { value: 'gpt-4o', label: 'GPT‑4o' },
];

export function ModelSelector() {
  const { model, setModel } = useModel();

  const handleChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setModel(e.target.value);
  };

  return (
    <div style={{ display: 'flex', alignItems: 'center', marginBottom: '14px' }}>
      <span className="helper-copy" style={{ marginRight: '8px' }}>نموذج الـ AI:</span>
      <select
        value={model}
        onChange={handleChange}
        className="search-input"
        style={{ width: 'auto', padding: '6px 12px', fontSize: '0.85rem' }}
      >
        {MODEL_OPTIONS.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </div>
  );
}
