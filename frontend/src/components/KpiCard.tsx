import React from "react";
import { ArrowUpRight, ArrowDownRight } from "lucide-react";

interface KpiCardProps {
  title: string;
  value: string;
  subtitle: string;
  trend?: string;
  positive?: boolean;
  icon: React.ReactNode;
}

export const KpiCard: React.FC<KpiCardProps> = React.memo(({
  title,
  value,
  subtitle,
  trend,
  positive = true,
  icon,
}) => {
  return (
    <div className="wp-card p-5 flex flex-col justify-between min-w-0">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold text-[#575B53] uppercase tracking-wider truncate">
            {title}
          </p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-[#030403] tabular-nums truncate">
            {value}
          </p>
        </div>
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#F5F6F4] text-[#030403] border border-[#E7EAE6]">
          {icon}
        </div>
      </div>
      <div className="mt-4 pt-3 border-t border-[#F5F6F4] flex items-center justify-between gap-2 text-xs">
        <span className="text-[#575B53] truncate">{subtitle}</span>
        {trend && (
          <span
            className={`inline-flex shrink-0 items-center gap-0.5 rounded-full px-2 py-0.5 text-[11px] font-semibold tabular-nums ${
              positive
                ? "bg-[#5BD62A]/15 text-[#1E6B07]"
                : "bg-red-50 text-red-700"
            }`}
          >
            {positive ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />}
            {trend}
          </span>
        )}
      </div>
    </div>
  );
});
