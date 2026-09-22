import { LucideIcon } from "lucide-react";

interface Props {
  title: string;
  value: number | string;
  icon: LucideIcon;
  colorClass?: string;
  subtitle?: string;
}

export default function IndicatorCard({ title, value, icon: Icon, colorClass = "text-forest-600", subtitle }: Props) {
  return (
    <div className="bg-white rounded-xl p-5 shadow-sm border border-slate-100 flex items-start justify-between">
      <div>
        <p className="text-sm text-slate-500">{title}</p>
        <p className="text-2xl font-bold text-slate-800 mt-1">{value}</p>
        {subtitle && <p className="text-xs text-slate-400 mt-1">{subtitle}</p>}
      </div>
      <Icon className={colorClass} size={28} />
    </div>
  );
}
