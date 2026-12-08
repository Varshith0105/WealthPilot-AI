import React from "react";

interface StatusBadgeProps {
  status: string;
}

export const StatusBadge: React.FC<StatusBadgeProps> = React.memo(({ status }) => {
  const norm = status.toUpperCase();
  let cls = "bg-[#F5F6F4] text-[#575B53] border-[#E7EAE6]";
  if (
    ["COMPLIANT", "APPROVED", "EXECUTED", "COMPLETED", "READY", "SUCCESS"].includes(
      norm
    )
  ) {
    cls = "bg-[#5BD62A]/15 text-[#1E6B07] border-[#5BD62A]/30";
  } else if (["REJECTED", "BREACH", "FAILED", "CRITICAL"].includes(norm)) {
    cls = "bg-red-50 text-red-700 border-red-200";
  } else if (["WARNING", "RUNNING", "PENDING"].includes(norm)) {
    cls = "bg-amber-50 text-amber-800 border-amber-200";
  } else if (norm === "CONSERVATIVE") {
    cls = "bg-slate-100 text-slate-700 border-slate-200";
  } else if (norm === "MODERATE") {
    cls = "bg-emerald-50 text-emerald-700 border-emerald-200";
  } else if (norm === "AGGRESSIVE") {
    cls = "bg-[#030403] text-white border-[#030403]";
  }

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${cls}`}
    >
      {status}
    </span>
  );
});
