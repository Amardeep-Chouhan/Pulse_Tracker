export type Row = { page_path: string; views: number };
export const sample: Row[] = [
  { page_path: "/", views: 5 },
  { page_path: "/project", views: 4 },
  { page_path: "/resume", views: 3 },
  { page_path: "/about", views: 2 },
  { page_path: "/bounce-test", views: 1 },
];
export function title(s: string) {
  return s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
}
export function dateBounds(start: string, end: string) {
  const last = new Date(end + "T00:00:00Z");
  last.setUTCDate(last.getUTCDate() + 1);
  return { start: start + "T00:00:00.000Z", end: last.toISOString() };
}
