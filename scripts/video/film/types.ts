/** Normalized projected corners and screen-space label anchors. */
export type Point = { x: number; y: number; depth: number };
export type Box = { corners: Point[]; size_mm: number[]; degrees?: number; mm?: number };
export type Tag = { key: string; label: string; point: number[]; age: number };
