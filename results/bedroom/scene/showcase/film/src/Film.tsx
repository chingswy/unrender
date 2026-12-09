import { AbsoluteFill, Html5Audio, Img, Sequence, staticFile, useCurrentFrame } from 'remotion';
import {
  Badge,
  BoxOverlay,
  Caption,
  Composer,
  DARK,
  ease,
  Hand,
  LargeGizmo,
  ORANGE,
  Picture,
  RevealTag,
  Shutter,
  SizeLabels,
  SourceRail as FilmRail,
  Status,
  Wipe,
} from '@unrender/film-ui';
import type { Box } from '@unrender/film-ui';
import cut from '@build/data/cut.json';
import clock from '@build/data/clock.json';
import labels from '../data/labels.json';
import conform from '@build/data/conform.json';
const badge = 'Shot on my iPhone 15';
const STYLE_NAMES = ['Watercolour', 'Hand-painted', 'Golden hour'];
const stages = [
  ['Camera & layout', 'solve camera and room from the photo'],
  ['Geometry', 'model every object'],
  ['Materials & light', 'surfaces, lights, phone look'],
  ['Edit', 'move, rotate, add'],
  ['Relight', 'real lights, any time'],
  ['Style', 'same 3D, new look'],
];
type RailProps = Omit<React.ComponentProps<typeof FilmRail>, 'stages' | 'styles' | 'badge' | 'photo'>;
function SourceRail(props: RailProps) {
  return <FilmRail stages={stages} styles={STYLE_NAMES} badge={badge} photo={cut.photo} {...props} />;
}
type Point = { x: number; y: number };
const { select, gestures } = conform;
const chair = gestures.lounge;
const rack = gestures.rack;

function point(frame: number, object: 'lounge' | 'rack'): Point {
  const p = select[frame].points[object];
  return { x: p.x * 1920, y: p.y * 1080 };
}

// The two free-hand moves have rounded arcs. While closed the hotspot is
// driven directly by the same source exposure as the picture and box.
function travel(a: Point, b: Point, t: number, arc: number): Point {
  return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t - arc * 4 * t * (1 - t) };
}

function handAt(frame: number) {
  const first = point(chair.grab, 'lounge');
  if (frame < chair.grab) {
    return travel({ x: first.x + 110, y: first.y + 78 }, first, ease(frame, -1, chair.grab), 8);
  }
  if (frame <= chair.release) return point(frame, 'lounge');
  if (frame < rack.grab) {
    return travel(
      point(chair.release, 'lounge'),
      point(rack.grab, 'rack'),
      ease(frame, chair.release, rack.grab),
      48,
    );
  }
  if (frame <= rack.release) return point(frame, 'rack');
  const last = point(rack.release, 'rack');
  return travel(
    last,
    { x: last.x + 125, y: last.y + 75 },
    ease(frame, rack.release, select.length - 2),
    14,
  );
}

function GrabHand() {
  const frame = useCurrentFrame();
  const p = handAt(frame);
  const closed =
    (frame >= chair.grab && frame < chair.release) || (frame >= rack.grab && frame < rack.release);
  const opacity = ease(frame, -1, 3) * (1 - ease(frame, select.length - 8, select.length - 1));
  return (
    <Hand
      p={p}
      closed={closed}
      opacity={opacity}
      closedImage="cursors/closed.png"
      openImage="cursors/open.png"
    />
  );
}
const s = clock.sections,
  times = clock.times,
  c = clock.cues;
const passNames = ['Clay', 'Base colour', 'Light', 'Gloss', 'Wear', 'Photo'];
const passAt = [0, 13, 29, 45, 61, 77];
const reveals = Object.values(clock.structure_reveals);

function Assembly() {
  const f = useCurrentFrame();
  return <Picture src={conform.assembly[Math.min(f, conform.assembly.length - 1)]} />;
}
function PhotoReveal() {
  const f = useCurrentFrame();
  const title = ease(f, 12, 17) * (1 - ease(f, 38, 45));
  return (
    <>
      <Picture src={cut.photo} />
      <Badge text={badge} />
      <AbsoluteFill
        style={{
          opacity: title,
          background: 'linear-gradient(155deg,rgba(12,15,17,.60),transparent 49%)',
        }}
      >
        <div
          style={{
            position: 'absolute',
            top: 72,
            left: 67,
            color: 'white',
            fontSize: 68,
            fontWeight: 655,
            lineHeight: 1.02,
            letterSpacing: '-.052em',
            textShadow: '0 2px 14px #14191e60',
          }}
        >
          One iPhone photo <span style={{ color: '#ff8652' }}>→</span> editable 3D
        </div>
      </AbsoluteFill>
    </>
  );
}
function ShutterFlash() {
  const f = useCurrentFrame();
  return <AbsoluteFill style={{ background: '#fff8ea', opacity: 0.24 * (1 - ease(f, 0, 4)) }} />;
}

function Structure() {
  const f = useCurrentFrame(),
    n = times.structure[f],
    r = cut.structure[f],
    phase = clock.structure_phases;
  const active = ([...reveals].reverse().find((v) => f >= v.start)?.label ?? '').toLowerCase();
  let sub = active;
  if (f > clock.structure_reveals.desk.end && f < clock.structure_reveals.cushion.start)
    sub = 'approach the desk';
  if (f >= phase.explode[0])
    sub =
      f < phase.assemble[0]
        ? 'exploded view'
        : f < phase.return_to_photo[0]
          ? 'reassemble the desk'
          : 'return to photo';
  const camera = f < clock.structure_reveals.bed.end;
  return (
    <>
      <Picture src={r.src} />
      <LargeGizmo m={r.matrix} opacity={ease(f, 3, 16) * (1 - ease(n, 382, 398))} />
      {r.tags.map((t) => (
        <RevealTag key={t.key} tag={t} />
      ))}
      <SizeLabels labels={labels[f]} />
      <SourceRail
        small={ease(f, 0, 30)}
        panel={ease(f, 3, 14)}
        row={camera ? 0 : 1}
        sub={camera ? '' : sub}
      />
      <Caption text="Each part is editable." start={90} end={130} />
    </>
  );
}
function Materials() {
  const f = useCurrentFrame(),
    i = passAt.reduce((last, v, j) => (v <= f ? j : last), 0);
  return (
    <>
      <Wipe
        back={cut.passes[Math.max(i - 1, 0)]}
        front={cut.passes[i]}
        p={i ? ease(f, passAt[i], passAt[i] + 9) : 1}
      />
      <SourceRail row={2} sub={passNames[i].toLowerCase()} />
      <Status text={passNames[i]} spin={false} opacity={ease(f, -2, 4) * (1 - ease(f, 98, 109))} />
    </>
  );
}

function Select() {
  const f = useCurrentFrame(),
    r = conform.select[f],
    chair = r.key === 'lounge';
  const pivot = conform.select.findIndex((row) => row.key === 'rack');
  const opacity = chair
    ? ease(f, 0, 5) * (1 - ease(f, pivot - 4, pivot))
    : ease(f, pivot - 1, pivot + 4) * (1 - ease(f, 107, 112));
  const through = ease(f, pivot - 8, pivot + 3) * (1 - ease(f, 107, 112));
  const box: Box = r.box;
  const approach = conform.gestures.lounge.release;
  const release = conform.gestures.rack.release;
  const railOpacity = 1 - 0.65 * ease(f, approach - 8, approach) * (1 - ease(f, release, release + 8));
  return (
    <>
      <Picture src={r.src} />
      <BoxOverlay
        avoidRail
        box={box}
        edges={cut.edges}
        name={chair ? 'Lounge chair' : 'Coat rack'}
        readout={
          chair ? `Rotate ${Math.round(box.degrees ?? 0)}°` : `Move ${Math.round(box.mm ?? 0)} mm`
        }
        opacity={opacity}
      />
      <SourceRail
        row={3}
        sub={chair ? 'rotate lounge chair 35°' : 'move coat rack 250 mm'}
        opacity={railOpacity}
        through={through}
      />
      <GrabHand />
    </>
  );
}
function Add() {
  const f = useCurrentFrame(),
    n = times.add[f],
    r = cut.add[f];
  return (
    <>
      <Picture src={r.src} />
      <SourceRail row={3} sub="add paper floor lamp" />
      <Composer prompt={clock.prompts[1]} appear={0} />
      {n >= 35 && n < 72 && (
        <Status text="Building lamp…" opacity={ease(n, 35, 39) * (1 - ease(n, 67, 72))} />
      )}
      {n >= 70 && (
        <BoxOverlay
          avoidRail
          box={r.box}
          edges={cut.edges}
          name="Paper floor lamp"
          opacity={ease(n, 69, 74) * (1 - ease(n, 81, 86))}
        />
      )}
    </>
  );
}
function Relight() {
  const f = useCurrentFrame(),
    n = times.relight[f],
    r = conform.relight[n],
    click = c.click - s.relight.start;
  const t = ease(f, click - 24, click - 2),
    pulse = ease(f, click, click + 16),
    [tx, ty] = r.target;
  const x = tx + (1 - t) * 168,
    y = ty + (1 - t) * 105;
  return (
    <>
      <Picture src={r.src} />
      <SourceRail
        row={4}
        sub={
          n < 10
            ? 'daylight'
            : n < 66
              ? 'night'
              : n < 80
                ? 'lamp on'
                : n < 94
                  ? 'bedside lamp on'
                  : 'daylight'
        }
      />
      {'outline' in r && r.outline && r.offset && (
        <Img
          src={staticFile(r.outline)}
          style={{
            position: 'absolute',
            left: r.offset[0],
            top: r.offset[1],
            opacity: ease(f, click - 1, click + 2) * (1 - ease(f, click + 5, click + 14)),
          }}
        />
      )}
      {f >= click - 25 && f <= click + 16 && (
        <svg
          width="1920"
          height="1080"
          style={{
            position: 'absolute',
            opacity: ease(f, click - 25, click - 19) * (1 - ease(f, click + 10, click + 16)),
          }}
        >
          {f >= click && (
            <circle
              cx={tx}
              cy={ty}
              r={3 + 33 * pulse}
              fill="none"
              stroke={ORANGE}
              strokeWidth="2.4"
              opacity={1 - pulse}
            />
          )}
          <path
            d="M0 0L7 24l4-8 9-1Z"
            transform={`translate(${x} ${y})`}
            fill="#fff"
            stroke="#17191b"
            strokeWidth="1.7"
            strokeLinejoin="round"
          />
        </svg>
      )}
      <Status text="Night" spin={false} opacity={ease(n, 10, 21) * (1 - ease(n, 62, 66))} />
      <Status text="Lamp on" spin={false} opacity={ease(n, 65, 72) * (1 - ease(n, 90, 94))} />
      <Status text="Daylight" spin={false} opacity={ease(n, 93, 102) * (1 - ease(n, 155, 166))} />
      <Caption text="Real light, not repaint." start={111} end={183} />
    </>
  );
}
function Finale() {
  const f = useCurrentFrame(),
    n = f,
    r = conform.finale[n];
  // The persistent source stays in place on the relight-to-style boundary.
  const sourceOpacity = n < 34 ? 1 : r.ui;
  const active = f >= c.style[2] - s.finale.start ? 2 : f >= c.style[1] - s.finale.start ? 1 : 0;
  return (
    <>
      <Wipe back={r.back} front={r.front} p={r.amount} />
      <SourceRail row={5} sub={STYLE_NAMES[active]} styleIndex={active} opacity={sourceOpacity} />
      <Caption text="Same geometry. Every style." start={14} end={132} />
    </>
  );
}

export function Film() {
  const offset = conform.shift,
    shutter = conform.shutter;
  return (
    <AbsoluteFill
      style={{ background: DARK, fontFamily: 'Inter, sans-serif', color: '#fff', overflow: 'hidden' }}
    >
      <Sequence name="Room assembly at P0" durationInFrames={Math.max(shutter, conform.assembly.length)}>
        <Assembly />
      </Sequence>
      <Sequence
        name="iPhone photo and title"
        from={shutter}
        durationInFrames={s.structure.start + offset - shutter}
      >
        <PhotoReveal />
      </Sequence>
      <Sequence name="Camera shutter" from={shutter - 22} durationInFrames={32}>
        <Shutter close={16} closed={22} open={31} />
      </Sequence>
      <Sequence name="Exposure flash" from={shutter + 4} durationInFrames={5}>
        <ShutterFlash />
      </Sequence>
      <Sequence name="Structure" from={s.structure.start + offset} durationInFrames={s.structure.length}>
        <Structure />
      </Sequence>
      <Sequence
        name="Material passes"
        from={s.materials.start + offset}
        durationInFrames={s.materials.length}
      >
        <Materials />
      </Sequence>
      <Sequence name="Grab and drag" from={s.select.start + offset} durationInFrames={s.select.length}>
        <Select />
      </Sequence>
      <Sequence name="Add a lamp" from={s.add.start + offset} durationInFrames={s.add.length}>
        <Add />
      </Sequence>
      <Sequence name="Relight" from={s.relight.start + offset} durationInFrames={s.relight.length}>
        <Relight />
      </Sequence>
      <Sequence name="Styles and end" from={s.finale.start + offset} durationInFrames={s.finale.length}>
        <Finale />
      </Sequence>
      <Sequence name="Photo prompt" from={offset + 90} durationInFrames={51}>
        <Composer
          appear={3}
          prompt={{
            ...clock.prompts[0],
            keys: clock.prompts[0].keys.map((n) => n - 90),
            send: clock.prompts[0].send - 90,
          }}
        />
      </Sequence>
      <Html5Audio name="Score and synchronized Foley" src={staticFile('score.wav')} />
    </AbsoluteFill>
  );
}
