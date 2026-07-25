/* Guilloché — the engraved rosette line-work printed on certificates, stamp
 * paper and currency for one reason: to make forgery hard.
 *
 * It belongs on the door of a forgery-detection tool. The medallion engraves
 * itself once on load, then sits still, the way printed security work does.
 *
 * Each ring is a two-term rosette:
 *     x = cos t + amp·cos(n·t)
 *     y = sin t − amp·sin(n·t)
 * drawn many times at fractional petal offsets. The density is the whole
 * point: a handful of passes looks like a spirograph, sixty looks engraved.
 */
import { useEffect, useRef } from "react";

interface Ring {
  radius: number; // fraction of medallion size
  n: number; // petal count
  amp: number; // petal depth — keep low, or rings collide
  copies: number; // phase-offset passes
}

/* Many fine courses, not a few coarse ones — that difference is what separates
 * engine-turning from a decorative mandala. High petal counts with shallow
 * amplitude give the tight crenellation; a band's visual thickness is 2·amp·r.
 *
 * Bands must not overlap. Each spans radius·(1 ± amp), so keep the next ring's
 * outer extent below this one's inner.
 */
const RINGS: Ring[] = [
  { radius: 0.5, n: 29, amp: 0.045, copies: 60 },
  { radius: 0.44, n: 23, amp: 0.05, copies: 56 },
  { radius: 0.38, n: 31, amp: 0.042, copies: 52 },
  { radius: 0.32, n: 25, amp: 0.048, copies: 48 },
  { radius: 0.26, n: 19, amp: 0.055, copies: 44 },
  { radius: 0.2, n: 27, amp: 0.045, copies: 38 },
  { radius: 0.14, n: 21, amp: 0.055, copies: 32 },
  { radius: 0.085, n: 15, amp: 0.07, copies: 26 },
];

const SEGMENTS = 150;
const DRAW_MS = 2000;
const NARROW = 860; // matches the CSS breakpoint

export default function Guilloche({ className }: { className?: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let frame = 0;
    let start: number | null = null;

    // One ordered list so the reveal sweeps outside-in as a single engraving
    // pass rather than ring by ring.
    const passes: { ring: Ring; phase: number }[] = [];
    RINGS.forEach((ring) => {
      for (let i = 0; i < ring.copies; i++) {
        passes.push({ ring, phase: ((i / ring.copies) * (Math.PI * 2)) / ring.n });
      }
    });

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const draw = (progress: number) => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      if (w === 0 || h === 0) return;

      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);

      // Wide: a complete medallion sitting right of the type, the way a
      // certificate carries its rosette beside the text. Narrow: centred.
      const wide = w >= NARROW;
      const cx = wide ? w * 0.63 : w * 0.5;
      const cy = h * 0.5;
      const size = wide ? Math.min(w * 0.62, h * 0.68) : Math.min(w * 0.88, h * 0.72);

      ctx.lineWidth = 0.5;
      ctx.strokeStyle = "rgba(122, 163, 224, 0.12)";

      const shown = Math.ceil(passes.length * progress);

      for (let p = 0; p < shown; p++) {
        const { ring, phase } = passes[p];
        const r = size * ring.radius;

        ctx.beginPath();
        for (let s = 0; s <= SEGMENTS; s++) {
          const t = (s / SEGMENTS) * Math.PI * 2 + phase;
          ctx.lineTo(
            cx + r * (Math.cos(t) + ring.amp * Math.cos(ring.n * t)),
            cy + r * (Math.sin(t) - ring.amp * Math.sin(ring.n * t)),
          );
        }
        ctx.closePath();
        ctx.stroke();
      }

      // Border rules, the way a certificate is ruled around its rosette.
      ctx.strokeStyle = "rgba(122, 163, 224, 0.26)";
      ctx.lineWidth = 0.6;
      [0.556, 0.568].forEach((f) => {
        ctx.beginPath();
        ctx.arc(cx, cy, size * f * progress, 0, Math.PI * 2);
        ctx.stroke();
      });
    };

    const tick = (now: number) => {
      if (start === null) start = now;
      const t = Math.min((now - start) / DRAW_MS, 1);
      draw(1 - Math.pow(1 - t, 3)); // ease-out: decelerates into place
      if (t < 1) frame = requestAnimationFrame(tick);
    };

    if (reduced) draw(1);
    else frame = requestAnimationFrame(tick);

    const onResize = () => draw(1);
    window.addEventListener("resize", onResize);

    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", onResize);
    };
  }, []);

  return <canvas ref={canvasRef} className={className} aria-hidden="true" />;
}
