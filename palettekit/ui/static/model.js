/* Pure helpers for walking a descriptor model. */

export function resolve(model, path) {
  let obj = model;
  for (const key of path) {
    if (obj == null) return null;
    obj = obj[key];
  }
  return obj;
}

export function kindOf(path) {
  if (!path.length || path[0] === 'palette') return 'palette';
  if (path[0] === 'demo') return 'demo';
  if (path[0] === 'sharedResources') return path.length === 2 ? 'sr' : 'srfield';
  if (path[0] === 'activities') {
    if (path.length === 2) return 'activity';
    if (path[2] === 'customTabs') return 'customtab';
    if (path[2] === 'properties') return 'property';
    return 'schemafield';
  }
  return 'generic';
}

export function nodeTitle(model, path) {
  if (!path.length) return 'Descriptor';
  const obj = resolve(model, path);
  if (!obj || typeof obj !== 'object') return path[path.length - 1];
  const kind = kindOf(path);
  if (kind === 'palette') return 'Palette';
  if (kind === 'sr') return obj.displayName || obj.name || 'Shared Resource';
  if (kind === 'srfield' || kind === 'schemafield') return obj.label || obj.name || 'Field';
  if (kind === 'activity') return obj.name || 'Activity';
  if (kind === 'property') return obj.label || obj.name || 'Property';
  if (kind === 'customtab') return obj.label || obj.name || 'Custom tab';
  return obj.name || obj.displayName || path[path.length - 1];
}
