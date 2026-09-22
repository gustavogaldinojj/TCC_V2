import { Inbox } from "lucide-react";

interface Props {
  title: string;
  description: string;
}

export default function EmptyState({ title, description }: Props) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-16 px-6 bg-white rounded-xl border border-dashed border-slate-300">
      <Inbox className="text-slate-300 mb-3" size={40} />
      <h3 className="font-medium text-slate-700">{title}</h3>
      <p className="text-sm text-slate-500 mt-1 max-w-md">{description}</p>
    </div>
  );
}
