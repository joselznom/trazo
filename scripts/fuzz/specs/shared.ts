import {
  getFingerprint,
  type ActionTemplate,
  type Fingerprint,
} from "@antithesishq/bombadil/browser";

export interface Target {
  fingerprint: Fingerprint;
  x: number;
  y: number;
}

export function queryTargets(
  doc: Document,
  selector: string,
  opts: { limit?: number; minSize?: number; minY?: number; maxY?: number } = {},
): Target[] {
  const { limit, minSize = 0, minY = -Infinity, maxY = Infinity } = opts;
  const elements = Array.from(doc.querySelectorAll(selector));
  const slice = limit === undefined ? elements : elements.slice(0, limit);
  const targets: Target[] = [];
  for (const el of slice) {
    const r = el.getBoundingClientRect();
    const y = r.top + r.height / 2;
    if (r.width > minSize && r.height > minSize && y > minY && y < maxY) {
      targets.push({ fingerprint: getFingerprint(el), x: r.left + r.width / 2, y });
    }
  }
  return targets;
}

export function clickTarget(target: Target): ActionTemplate {
  return { Click: { fingerprint: target.fingerprint, point: { x: target.x, y: target.y } } };
}

export function clickAndDoubleClick(target: Target): ActionTemplate[] {
  const point = { x: target.x, y: target.y };
  return [
    { Click: { fingerprint: target.fingerprint, point } },
    { DoubleClick: { fingerprint: target.fingerprint, point } },
  ];
}
