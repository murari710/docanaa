import { useEffect, useState } from "react";

export function CursorSpotlight({ reducedMotion }: { reducedMotion: boolean }) {
  const [pos, setPos] = useState({ x: 50, y: 30 });

  useEffect(() => {
    if (reducedMotion) return;
    let raf = 0;
    const onMove = (e: MouseEvent) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        setPos({
          x: (e.clientX / window.innerWidth) * 100,
          y: (e.clientY / window.innerHeight) * 100,
        });
      });
    };
    window.addEventListener("mousemove", onMove, { passive: true });
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("mousemove", onMove);
    };
  }, [reducedMotion]);

  if (reducedMotion) return null;

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-10 transition-opacity duration-200"
      style={{
        background: `radial-gradient(620px circle at ${pos.x}% ${pos.y}%, rgba(34, 197, 94, 0.2), rgba(16, 185, 129, 0.06) 40%, transparent 70%)`,
      }}
    />
  );
}
