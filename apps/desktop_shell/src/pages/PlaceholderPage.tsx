import type { LucideIcon } from "lucide-react";

type PlaceholderPageProps = {
  icon: LucideIcon;
  title: string;
  subtitle: string;
};

export function PlaceholderPage({ icon: Icon, title, subtitle }: PlaceholderPageProps) {
  return (
    <div className="grid h-full min-h-[520px] place-items-center">
      <div className="glass-panel w-full max-w-xl rounded-lg p-8 text-center">
        <div className="mx-auto grid h-14 w-14 place-items-center rounded-lg border border-cyan-300/20 bg-cyan-300/10 text-cyan-100">
          <Icon size={24} />
        </div>
        <h2 className="mt-5 text-2xl font-semibold">{title}</h2>
        <p className="mt-2 text-nova-muted">{subtitle}</p>
      </div>
    </div>
  );
}
