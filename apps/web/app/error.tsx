'use client';

export default function Error({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div style={{ textAlign: 'center', padding: '100px 20px', color: '#fff' }}>
      <h2>حدث خطأ غير متوقع!</h2>
      <p style={{ marginTop: '12px', color: 'rgba(255,255,255,0.7)' }}>حدث خلل أثناء تحميل هذه الصفحة.</p>
      <button
        onClick={() => reset()}
        style={{ marginTop: '20px', padding: '10px 20px', borderRadius: '8px', background: '#6366f1', color: '#fff', border: 'none', cursor: 'pointer' }}
      >
        إعادة المحاولة
      </button>
    </div>
  );
}
