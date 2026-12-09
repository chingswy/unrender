/** Typography, prompts and picture transitions for 1920 × 1080 Remotion films. */
import React from 'react';
import { Img, staticFile, useCurrentFrame } from 'remotion';

export const ORANGE = '#FF5B14';
export const DARK = '#111316';
export const ease = (f: number, start: number, end: number) => {
  const t = Math.max(0, Math.min(1, (f - start) / (end - start)));
  return t * t * t * (t * (t * 6 - 15) + 10);
};
export const bound = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
export const glass: React.CSSProperties = {
  background: 'rgba(22,24,27,.89)',
  border: '1px solid rgba(255,255,255,.20)',
  boxShadow: '0 4px 18px #0003, inset 0 1px 0 #ffffff0d',
  backdropFilter: 'blur(18px)',
};
export const Picture = ({ src, style }: { src: string; style?: React.CSSProperties }) => (
  <Img
    src={staticFile(src)}
    style={{
      position: 'absolute',
      inset: 0,
      width: '100%',
      height: '100%',
      objectFit: 'fill',
      ...style,
    }}
  />
);

export function Caption({ text, start, end }: { text: string; start: number; end: number }) {
  const f = useCurrentFrame();
  const opacity = ease(f, start, start + 8) * (1 - ease(f, end - 8, end));
  if (opacity === 0) return null;
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        bottom: 0,
        width: 900,
        height: 222,
        opacity,
        background: 'radial-gradient(ellipse at 22% 105%, #080a0c99, transparent 72%)',
      }}
    >
      <div
        style={{
          position: 'absolute',
          left: 66,
          bottom: 59,
          fontSize: 32,
          fontWeight: 510,
          letterSpacing: '.045em',
          textShadow: '0 1px 4px #0009',
        }}
      >
        {text}
      </div>
    </div>
  );
}

export function Wipe({ back, front, p }: { back: string; front: string; p: number }) {
  if (p === 0 || p === 1) return <Picture src={p === 1 ? front : back} />;
  return (
    <>
      <Picture src={back} />
      <Picture src={front} style={{ clipPath: `inset(0 ${100 - p * 100}% 0 0)` }} />
      <div
        style={{
          position: 'absolute',
          left: p * 1920 - 1,
          top: 0,
          bottom: 0,
          width: 2,
          background: ORANGE,
        }}
      />
    </>
  );
}

export function Status({
  text,
  spin = true,
  opacity = 1,
}: {
  text: string;
  spin?: boolean;
  opacity?: number;
}) {
  const f = useCurrentFrame();
  return (
    <div
      style={{
        position: 'absolute',
        left: '50%',
        bottom: 70,
        translate: '-50% 0',
        opacity,
        display: 'flex',
        alignItems: 'center',
        gap: 13,
        color: '#fff',
        padding: '12px 21px',
        borderRadius: 28,
        fontSize: 24,
        letterSpacing: '.01em',
        ...glass,
      }}
    >
      {spin ? (
        <div
          style={{
            width: 17,
            height: 17,
            borderRadius: '50%',
            border: '2px solid #ffffff4a',
            borderTopColor: ORANGE,
            rotate: `${f * 16}deg`,
          }}
        />
      ) : (
        <svg
          width="23"
          height="23"
          viewBox="0 0 24 24"
          fill="none"
          stroke="#fff"
          strokeWidth="1.4"
          strokeLinejoin="round"
        >
          <path d="M3 7.5 12 3l9 4.5v9l-9 4.5-9-4.5zM3 7.5l9 4.5 9-4.5M12 12v9" />
        </svg>
      )}
      {text}
    </div>
  );
}
type Prompt = { text: string; keys: number[]; send: number };
export function Composer({ prompt, appear }: { prompt: Prompt; appear: number }) {
  const f = useCurrentFrame();
  const { keys, send, text } = prompt;
  if (f < appear || f >= send + 6) return null;
  const chars = keys.filter((n) => n <= f).length;
  const enter = ease(f, appear, appear + 6),
    out = ease(f, send + 1, send + 6);
  const pressed = ease(f, send - 2, send) * (1 - ease(f, send, send + 4));
  return (
    <div
      style={{
        position: 'absolute',
        left: '50%',
        bottom: 63,
        translate: `-50% ${(1 - enter) * 9 + out * 5}px`,
        opacity: enter * (1 - out),
        display: 'flex',
        alignItems: 'center',
        gap: 18,
        padding: '13px 15px 13px 25px',
        minHeight: 57,
        width: text.length > 28 ? 700 : 516,
        boxSizing: 'content-box',
        borderRadius: 22,
        ...glass,
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          flex: '1 1 auto',
          fontWeight: 480,
          fontSize: 29,
          letterSpacing: '-.025em',
          color: '#fbfaf8',
          whiteSpace: 'pre',
        }}
      >
        {text.slice(0, chars)}
        <span
          style={{
            display: 'inline-block',
            height: 31,
            width: 2.6,
            background: ORANGE,
            marginLeft: 3,
            opacity: f < send ? 1 : 0,
          }}
        />
      </div>
      <div
        style={{
          width: 53,
          height: 53,
          borderRadius: 16,
          display: 'grid',
          placeItems: 'center',
          scale: 1 - 0.12 * pressed,
          background: ORANGE,
        }}
      >
        <svg
          width="27"
          height="27"
          viewBox="0 0 24 24"
          stroke="#1c130f"
          strokeWidth="2.2"
          fill="none"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M12 20V4m-7 7 7-7 7 7" />
        </svg>
      </div>
    </div>
  );
}

export function Shutter({ close, closed, open }: { close: number; closed: number; open: number }) {
  const f = useCurrentFrame();
  const k = ease(f, close, closed) * (1 - ease(f, closed, open));
  if (!k) return null;
  const pts = Array.from({ length: 6 }, (_, i) => {
    const a = ((i * 60 + 60 * k) * Math.PI) / 180;
    return [960 + 1290 * (1 - k) * Math.cos(a), 540 + 1290 * (1 - k) * Math.sin(a), a];
  });
  const hole = pts.map(([x, y], i) => (i ? 'L' : 'M') + x + ' ' + y).join(' ') + ' Z';
  const blades = pts
    .map(
      ([x, y, a]) =>
        `M${x} ${y}l${2400 * Math.cos(a + (2 * Math.PI) / 3)} ${2400 * Math.sin(a + (2 * Math.PI) / 3)}`,
    )
    .join(' ');
  return (
    <svg width={1920} height={1080} style={{ position: 'absolute', inset: 0 }}>
      <path d={'M-8 -8H1928V1088H-8Z ' + hole} fill="#15171a" fillRule="evenodd" />
      <path d={blades} fill="none" stroke="#32353a" strokeWidth={2} />
    </svg>
  );
}
