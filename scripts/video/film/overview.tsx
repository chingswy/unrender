/** Source photo, six-stage progress panel, camera axes and projected object labels. */
import { ease, ORANGE } from './ui';
import { Photo } from './overlays';
import type { Tag } from './types';
const icons = [
  <>
    <path d="M3.5 8h3.2l1.6-2.3h7.4L17.3 8h3.2v11h-17z" />
    <circle cx="12" cy="13.3" r="3.5" />
  </>,
  <path d="m12 3 8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12 4 7.5" />,
  <>
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" />
  </>,
  <>
    <path d="m5 3 11 8-5 1.2-2.2 4.6zM13.5 17.5h7m-2.5-2.5 2.5 2.5-2.5 2.5" />
  </>,
  <>
    <path d="M8.8 16.5c0-2.1-3-3.7-3-7.3a6.2 6.2 0 0 1 12.4 0c0 3.6-3 5.2-3 7.3zM9 19h6M10.5 21h3" />
  </>,
  <>
    <path d="m5 14 8.8-8.8a2.6 2.6 0 0 1 3.7 3.7l-8.8 8.8zM5.4 15.4c-3.6.1-1.4 3.4-3.2 5 3.2.6 5.3-.9 5.5-3.3" />
  </>,
];
type Stages = { stages: string[][]; styles: string[] };
function Overview({
  stages,
  styles,
  current,
  sub,
  styleIndex,
  top,
  opacity,
  through = 0,
}: {
  current: number;
  sub: string;
  styleIndex?: number;
  top: number;
  opacity: number;
  through?: number;
} & Stages) {
  if (opacity <= 0) return null;
  return (
    <div
      style={{
        position: 'absolute',
        left: 16,
        top,
        width: 460.8,
        boxSizing: 'border-box',
        padding: 5,
        borderRadius: 14,
        background: `rgba(255,255,255,${0.68 - 0.18 * through})`,
        backdropFilter: `blur(${7 - 5 * through}px) saturate(1.1)`,
        boxShadow: '0 0 0 1px #10162314,0 10px 28px -11px #15191e4c',
        display: 'flex',
        flexDirection: 'column',
        gap: 1.2,
        opacity,
      }}
    >
      {stages.map(([label, desc], i) => {
        const done = i < current,
          on = i === current,
          ink = on ? '#17191d' : done ? '#3c444d' : '#626870';
        return (
          <div
            key={label}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 11,
              height: on ? 44 : 40,
              boxSizing: 'border-box',
              padding: '2px 11px',
              borderRadius: 9,
              background: on ? 'rgba(255,255,255,.82)' : 'transparent',
              boxShadow: on ? '0 0 0 1.5px #ff5b14b0,0 4px 11px -6px #17191c4d' : undefined,
            }}
          >
            <div
              style={{
                position: 'relative',
                width: 30,
                height: 30,
                borderRadius: 8,
                display: 'grid',
                placeItems: 'center',
                background: on ? ORANGE : done ? '#fff' : '#ffffff99',
                boxShadow: on ? 'none' : '0 0 0 1px #c8cdd4',
              }}
            >
              <svg
                width="19"
                height="19"
                viewBox="0 0 24 24"
                fill="none"
                stroke={on ? '#fff' : ink}
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                {icons[i]}
              </svg>
              {done && (
                <div
                  style={{
                    position: 'absolute',
                    bottom: -3,
                    right: -4,
                    borderRadius: 12,
                    background: '#19884a',
                    height: 15,
                    width: 15,
                    display: 'grid',
                    placeItems: 'center',
                    boxShadow: '0 0 0 1.7px #fff',
                  }}
                >
                  <svg width="10" height="10" viewBox="0 0 18 18">
                    <path
                      d="m3 9 4 4 8-9"
                      fill="none"
                      stroke="white"
                      strokeWidth="2.8"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </div>
              )}
            </div>
            <div style={{ whiteSpace: 'nowrap', lineHeight: 1.1 }}>
              <div
                style={{
                  color: ink,
                  fontWeight: on ? 680 : 560,
                  fontSize: 18,
                  letterSpacing: '-.025em',
                }}
              >
                {label}
              </div>
              {on && (
                <div style={{ marginTop: 1, fontSize: 15, fontWeight: 630, color: '#a63607' }}>
                  {on && styleIndex !== undefined
                    ? styles.map((name, j) => (
                        <span
                          key={name}
                          style={{
                            color: j === styleIndex ? '#ba4008' : '#687079',
                            fontWeight: j === styleIndex ? 720 : 450,
                          }}
                        >
                          {j > 0 && <span style={{ color: '#a3a6a9', margin: '0 7px' }}>·</span>}
                          {name}
                        </span>
                      ))
                    : on && sub
                      ? sub
                      : desc}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
export function SourceRail({
  stages,
  styles,
  badge,
  photo,
  small = 1,
  row,
  sub = '',
  opacity = 1,
  panel = 1,
  styleIndex,
  through = 0,
}: {
  photo: string;
  small?: number;
  row: number;
  sub?: string;
  opacity?: number;
  panel?: number;
  styleIndex?: number;
  through?: number;
  badge: string;
} & Stages) {
  if (opacity <= 0) return null;
  return (
    <div style={{ position: 'absolute', inset: 0, opacity }}>
      <Photo badge={badge} src={photo} small={small} />
      <Overview
        styles={styles}
        stages={stages}
        current={row}
        sub={sub}
        top={16 * small + 1080 * (1 - 0.76 * small) + 16}
        opacity={panel}
        styleIndex={styleIndex}
        through={through}
      />
    </div>
  );
}
export function LargeGizmo({ m, opacity }: { m: number[][]; opacity: number }) {
  const axes = [
    ['X', '#E5484D'],
    ['Y', '#46A758'],
    ['Z', '#3E63DD'],
  ];
  const ends = axes
    .flatMap(([name, color], i) =>
      [1, -1].map((s) => ({
        name,
        color,
        s,
        x: 45 * m[i][0] * s,
        y: -45 * m[i][1] * s,
        z: m[i][2] * s,
      })),
    )
    .sort((a, b) => a.z - b.z);
  return (
    <svg
      width="146"
      height="146"
      viewBox="-73 -73 146 146"
      style={{ position: 'absolute', top: 16, right: 17, opacity }}
    >
      <circle
        r="65"
        fill="white"
        fillOpacity=".62"
        stroke="#fff9"
        style={{ filter: 'drop-shadow(0 2px 3px #1b263225)' }}
      />
      {ends.map((a) => (
        <g key={a.name + a.s}>
          <line
            x1="0"
            y1="0"
            x2={a.x}
            y2={a.y}
            stroke={a.color}
            strokeWidth="3"
            opacity={a.s > 0 ? 1 : 0.55}
          />
          <circle
            cx={a.x}
            cy={a.y}
            r={a.s > 0 ? 11 : 5.2}
            fill={a.s > 0 ? a.color : '#f5f6f4'}
            stroke={a.color}
            strokeWidth={a.s > 0 ? 0 : 1.8}
          />
          {a.s > 0 && (
            <text
              x={a.x}
              y={a.y + 1}
              textAnchor="middle"
              dominantBaseline="central"
              fontSize="14"
              fontWeight="750"
              fill="white"
            >
              {a.name}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}
type PlacedLabel = {
  key: string;
  label: string;
  size: string;
  point: number[];
  end: number[];
  x: number;
  y: number;
  width: number;
  alpha: number;
};
export function SizeLabels({ labels }: { labels: PlacedLabel[] }) {
  return (
    <>
      {labels.map((t) => (
        <div key={t.key} style={{ position: 'absolute', inset: 0, opacity: t.alpha }}>
          <svg width="1920" height="1080" style={{ position: 'absolute' }}>
            <line
              x1={t.point[0]}
              y1={t.point[1]}
              x2={t.end[0]}
              y2={t.end[1]}
              stroke="#212429a8"
              strokeWidth="2.7"
            />
            <line
              x1={t.point[0]}
              y1={t.point[1]}
              x2={t.end[0]}
              y2={t.end[1]}
              stroke="#fff4e8"
              strokeWidth="1.2"
            />
            <circle cx={t.point[0]} cy={t.point[1]} r="3" fill={ORANGE} />
          </svg>
          <div
            style={{
              position: 'absolute',
              left: t.x,
              top: t.y,
              width: t.width,
              height: 40,
              boxSizing: 'border-box',
              padding: '0 12px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 10,
              background: '#1b1c20ed',
              border: '1px solid #ffffff7a',
              borderRadius: 7,
              color: 'white',
              whiteSpace: 'nowrap',
              fontSize: 21,
              fontWeight: 540,
            }}
          >
            {t.label}
            {t.size && <span style={{ fontSize: 19, color: '#e1e3e4' }}>{t.size} mm</span>}
          </div>
        </div>
      ))}
    </>
  );
}
export function RevealTag({ tag }: { tag: Tag }) {
  const [x, y] = tag.point;
  let tx = Math.max(512, Math.min(1610, x + 30));
  let ty = Math.max(95, Math.min(875, y - 70));
  if (x < 478 && y < 552) {
    tx = 512;
    ty = Math.max(370, Math.min(610, y));
  }
  const o = (0.35 + 0.65 * ease(tag.age, -1, 3)) * (1 - ease(tag.age, 14, 22));
  return (
    <div style={{ position: 'absolute', inset: 0, opacity: o }}>
      <svg width="1920" height="1080" style={{ position: 'absolute' }}>
        <path d={`M${x} ${y}L${tx + 13} ${ty + 18}`} stroke="#1b2029a0" strokeWidth="2.8" />
        <path d={`M${x} ${y}L${tx + 13} ${ty + 18}`} stroke="#fff4e8" strokeWidth="1.1" />
        <circle cx={x} cy={y} r="3" fill={ORANGE} />
      </svg>
      <div
        style={{
          position: 'absolute',
          left: tx,
          top: ty,
          color: '#fff',
          background: '#1b1c20ed',
          border: '1px solid #ffffff7a',
          borderRadius: 7,
          padding: '7px 12px',
          fontSize: 21,
          fontWeight: 540,
          whiteSpace: 'nowrap',
        }}
      >
        {tag.label}
      </div>
    </div>
  );
}
