/** Photo inset, camera badge and depth-aware projected box with physical dimensions. */
import type { CSSProperties } from 'react';
import { Img, staticFile } from 'remotion';
import { bound, glass, ORANGE } from './ui';
import type { Box } from './types';

const light = '#f7f6f3';
const absolute: CSSProperties = { position: 'absolute' };
export function Badge({ text, style }: { text: string; style?: CSSProperties }) {
  return (
    <div
      style={{
        ...absolute,
        left: 53,
        bottom: 56,
        display: 'flex',
        alignItems: 'center',
        gap: 15,
        borderRadius: 42,
        padding: '15px 24px 16px 21px',
        fontSize: 33,
        fontWeight: 570,
        letterSpacing: '-.035em',
        lineHeight: 1.15,
        ...glass,
        ...style,
      }}
    >
      <svg
        width="37"
        height="30"
        viewBox="0 0 36 29"
        fill="none"
        stroke={light}
        strokeWidth="2.1"
        strokeLinejoin="round"
      >
        <path d="M4.5 7.5h6l2.7-4h8.6l2.7 4h6a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3h-26a3 3 0 0 1-3-3v-12a3 3 0 0 1 3-3Z" />
        <circle cx="18" cy="16" r="5.6" />
        <circle cx="28.3" cy="11.8" r="1" fill={light} stroke="none" />
      </svg>
      {text}
    </div>
  );
}
export function Photo({ src, small, badge }: { src: string; small: number; badge: string }) {
  const scale = 1 - 0.76 * small;
  return (
    <div
      style={{
        ...absolute,
        top: 16 * small,
        left: 16 * small,
        width: 1920 * scale,
        height: 1080 * scale,
        borderRadius: 10 * small,
        boxShadow: `0 ${5 * small}px ${19 * small}px #0006`,
        overflow: 'hidden',
      }}
    >
      <Img src={staticFile(src)} style={{ width: '100%', height: '100%' }} />
      <Badge
        text={badge}
        style={{
          left: 53 * scale,
          bottom: 56 * scale,
          scale: 1 - 0.58 * small,
          transformOrigin: 'bottom left',
          opacity: 1,
        }}
      />
      <div
        style={{
          ...absolute,
          inset: 0,
          border: `1px solid rgba(255,255,255,${0.73 * small})`,
          borderRadius: 'inherit',
        }}
      />
    </div>
  );
}
export function BoxOverlay({
  box,
  edges,
  name,
  readout,
  opacity = 1,
  avoidRail = false,
}: {
  box: Box;
  edges: number[][];
  name: string;
  readout?: string;
  opacity?: number;
  avoidRail?: boolean;
}) {
  const pts = box.corners.map((p) => [p.x * 1920, p.y * 1080, p.depth]);
  // Lift projected corners back into a right/down/forward camera basis. Positive
  // focal-length scaling preserves face sidedness, so a separate lens input is unnecessary.
  const camera = pts.map(([x, y, z]) => [(x - 960) * z, (y - 540) * z, z]);
  const faces = [
    [0, 1, 2, 3],
    [7, 6, 5, 4],
    [4, 5, 1, 0],
    [5, 6, 2, 1],
    [6, 7, 3, 2],
    [7, 4, 0, 3],
  ];
  const visible = faces.map(([a, b, c]) => {
    const p = camera[a],
      u = camera[b].map((k, i) => k - p[i]),
      v = camera[c].map((k, i) => k - p[i]);
    const normal = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    return normal.reduce((sum, k, i) => sum + k * p[i], 0) > 0;
  });
  const lines = edges
    .map(([a, b]) => ({
      a,
      b,
      hidden: !faces.some((face, i) => visible[i] && face.includes(a) && face.includes(b)),
    }))
    .sort((first, second) => Number(second.hidden) - Number(first.hidden));
  const preferredX = bound(Math.max(...pts.map((p) => p[0])) + 24, 50, 1482);
  const tagY = bound(Math.min(...pts.map((p) => p[1])) + 42, 72, 806);
  const tagX = avoidRail && tagY < 568 ? Math.max(preferredX, 493) : preferredX;
  return (
    <div style={{ ...absolute, inset: 0, opacity }}>
      <svg width="1920" height="1080" style={absolute}>
        {lines.map(({ a, b, hidden }) => {
          const p = pts[a],
            q = pts[b];
          const dx = q[0] - p[0],
            dy = q[1] - p[1],
            dist = Math.hypot(dx, dy);
          const k = Math.min(0.3, 8 / Math.max(0.001, dist));
          return (
            <g key={a + '_' + b} opacity={hidden ? 0.4 : 1}>
              <line x1={p[0]} y1={p[1]} x2={q[0]} y2={q[1]} stroke={ORANGE} strokeWidth="1.5" />
              <path
                d={`M${p[0]} ${p[1]}l${dx * k} ${dy * k}M${q[0]} ${q[1]}l${-dx * k} ${-dy * k}`}
                stroke={ORANGE}
                strokeWidth="3.1"
              />
            </g>
          );
        })}
      </svg>
      {
        <div
          style={{
            ...absolute,
            left: tagX,
            top: tagY,
            padding: '12px 17px 13px',
            minWidth: 205,
            borderRadius: 11,
            ...glass,
          }}
        >
          <div
            style={{
              display: 'flex',
              gap: 10,
              alignItems: 'center',
              fontSize: 23,
              letterSpacing: '-.025em',
              fontWeight: 570,
            }}
          >
            <span style={{ background: ORANGE, width: 6, height: 6, borderRadius: 2 }} />
            {name}
          </div>
          <div
            style={{ marginTop: 5, color: '#e2e3e4', fontSize: 19, fontVariantNumeric: 'tabular-nums' }}
          >
            {box.size_mm.join(' × ')} mm
          </div>
          {readout && (
            <div
              style={{
                color: '#ff9a6e',
                marginTop: 6,
                fontSize: 19,
                fontVariantNumeric: 'tabular-nums',
              }}
            >
              {readout}
            </div>
          )}
        </div>
      }
    </div>
  );
}
