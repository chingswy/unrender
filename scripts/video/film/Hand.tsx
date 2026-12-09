/** Place a cursor image by its central hotspot in composition pixels. */
import { Img, staticFile } from 'remotion';
export function Hand({
  p,
  closed,
  opacity,
  closedImage,
  openImage,
}: {
  p: { x: number; y: number };
  closed: boolean;
  opacity: number;
  closedImage: string;
  openImage: string;
}) {
  // Both system cursors use a central (16,16) hotspot on the 32 pt canvas.
  // The visible ink is smaller than that canvas, 39 px open and 35 px closed.
  const size = closed ? 82 : 80;
  return (
    <Img
      src={staticFile(closed ? closedImage : openImage)}
      alt={closed ? 'Grabbing' : 'Open hand'}
      style={{
        position: 'absolute',
        left: p.x - size / 2,
        top: p.y - size / 2,
        width: size,
        height: size,
        opacity,
        filter: 'drop-shadow(0px 1.6px 1.7px rgba(0,0,0,.45))',
      }}
    />
  );
}
