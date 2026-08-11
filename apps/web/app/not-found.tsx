import Link from 'next/link';

export default function NotFound() {
  return (
    <div style={{ textAlign: 'center', padding: '100px 20px', color: '#fff' }}>
      <h2>404 - الصفحة غير موجودة</h2>
      <p style={{ marginTop: '12px', color: 'rgba(255,255,255,0.7)' }}>عذراً، الصفحة التي تبحث عنها غير متوفرة.</p>
      <Link href="/" style={{ display: 'inline-block', marginTop: '20px', color: '#818cf8', fontWeight: 600 }}>
        العودة إلى الصفحة الرئيسية
      </Link>
    </div>
  );
}
