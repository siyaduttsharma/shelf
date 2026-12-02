export default function Stars({ value, className = "" }: { value: number; className?: string }) {
  return (
    <span className={`text-ochre tracking-[0.08em] ${className}`} aria-label={`${value} out of 5`}>
      {"★".repeat(value)}
      <span className="text-hairline">{"★".repeat(5 - value)}</span>
    </span>
  );
}
