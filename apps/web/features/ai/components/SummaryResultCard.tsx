import Link from "next/link";

type SummaryResultCardProps = {
  title: string;
  description: string;
  href: string;
  status: string;
};

export function SummaryResultCard({
  title,
  description,
  href,
  status,
}: SummaryResultCardProps) {
  return (
    <article className="isu-feature-card">
      <div className="isu-feature-top">
        <span className="isu-feature-badge">{status}</span>
        <h3>{title}</h3>
      </div>
      <p>{description}</p>
      <Link href={href} className="isu-feature-link">
        فتح الواجهة
      </Link>
    </article>
  );
}
