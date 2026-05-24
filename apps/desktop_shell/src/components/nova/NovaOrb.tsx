type NovaOrbProps = {
  online: boolean;
};

export function NovaOrb({ online }: NovaOrbProps) {
  return (
    <div className="relative grid h-44 w-44 place-items-center">
      <div className="absolute inset-4 rounded-full bg-gradient-to-br from-cyan-300/30 to-violet-500/30 blur-2xl" />
      <div className="absolute inset-0 rounded-full border border-white/10 bg-black/20" />
      <div className="absolute inset-5 rounded-full border border-cyan-300/20" />
      <div className="absolute inset-10 rounded-full border border-violet-300/20" />
      <div className="relative grid h-24 w-24 place-items-center rounded-full bg-gradient-to-br from-cyan-300 to-violet-500 shadow-nova-glow">
        <div className="h-20 w-20 rounded-full bg-[#0B0F14]/88 p-2">
          <div className="h-full w-full rounded-full bg-gradient-to-br from-cyan-200/90 to-violet-300/90" />
        </div>
      </div>
      <div
        className={`absolute bottom-6 right-9 h-4 w-4 rounded-full border-2 border-[#0B0F14] ${
          online ? "bg-nova-success" : "bg-nova-danger"
        }`}
      />
    </div>
  );
}
