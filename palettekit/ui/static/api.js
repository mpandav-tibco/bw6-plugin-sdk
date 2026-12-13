/* API access and small DOM/string helpers shared by the designer modules. */

export async function api(path, body) {
  const res = await fetch(path, body
    ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
    : {});
  return res.json();
}

export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export function setStatus(text, bad) {
  const el = document.getElementById('status');
  el.textContent = text || '';
  el.className = 'status ' + (bad ? 'bad' : 'ok');
  el.title = text || '';
}
