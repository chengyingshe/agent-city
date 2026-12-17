export function group({ agents, places }) {
  return Object.fromEntries(Object.entries(places.places).map(([key, place]) => {
    const people = agents.filter(a => a.place === key);
    const spots = place.spots.map(s => ({ ...s, people: people.filter(a => a.spot === s.id) }));
    return [key, { people, spots, queue: people.filter(a => !a.spot), capacity: spots.reduce((n,s)=>n+s.capacity,0) }];
  }));
}
export const nextDay = tick => 288 - tick % 288;
export const time = minute => [Math.floor(minute / 60) % 24, minute % 60].map(x => String(x).padStart(2,'0')).join(':');
export const escapeHTML = text => String(text ?? '—').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');

export async function readCity(ticks, request = fetch) {
  async function read(url, options) {
    const response = await request(url, options);
    if (!response.ok) throw Error(`${url} · HTTP ${response.status}`);
    return response.json();
  }
  const snapshot = ticks ? await read(`/advance?ticks=${ticks}`,{method:'POST'}) : await read('/snapshot');
  return { snapshot, events: await read('/events') };
}
