import { useEffect, useRef } from "react";

export default function Wave() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    let frame = 0,
      width = 0,
      height = 0;
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const cursor = { x: -999, y: -999 };
    function draw(time: number) {
      if (!ctx) return;
      ctx.clearRect(0, 0, width, height);
      const phase = motion.matches ? 0 : time / 5400;
      for (let r = 0; r < 48; r++) {
        const row = r / 47;
        for (let i = 0; i < 170; i++) {
          const u = i / 169,
            t = u * 7.8;
          let x = u * width;
          let y =
            height *
            (0.61 -
              0.27 * Math.sin(t - 2.6 + 0.55 * Math.sin(phase)) +
              0.22 * Math.sin(t * 1.32 + row * 3.3 + phase * 0.2) +
              (row - 0.5) * (0.16 + 0.21 * u));
          const dx = x - cursor.x,
            dy = y - cursor.y,
            d = Math.hypot(dx, dy);
          if (d < 85 && d > 0) {
            x += (dx / d) * (85 - d) * 0.32;
            y += (dy / d) * (85 - d) * 0.32;
          }
          ctx.fillStyle = `rgba(255,${75 + Math.round(72 * row)},16,${0.22 + 0.67 * row})`;
          ctx.fillRect(x, y, 1.05 + 0.9 * row, 1.05 + 0.9 * row);
        }
      }
      if (!motion.matches) frame = requestAnimationFrame(draw);
    }
    function resize() {
      if (!canvas || !ctx) return;
      const box = canvas.getBoundingClientRect();
      width = box.width;
      height = box.height;
      const scale = Math.min(devicePixelRatio, 2);
      canvas.width = width * scale;
      canvas.height = height * scale;
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      cancelAnimationFrame(frame);
      draw(0);
    }
    function move(e: PointerEvent) {
      if (!canvas || motion.matches) return;
      const b = canvas.getBoundingClientRect();
      cursor.x = e.clientX - b.left;
      cursor.y = e.clientY - b.top;
    }
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    window.addEventListener("pointermove", move);
    motion.addEventListener("change", resize);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      window.removeEventListener("pointermove", move);
      motion.removeEventListener("change", resize);
    };
  }, []);
  return <canvas ref={ref} className="wave" aria-hidden="true" />;
}
