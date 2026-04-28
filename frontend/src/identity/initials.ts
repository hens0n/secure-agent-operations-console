export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter((p) => p.length > 0 && /^[A-Za-z]+$/.test(p))
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}
