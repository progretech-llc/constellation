// Shared worker code is bundled by orbit.py. Never cache root, settings,
// identity, connector requests or conversations as investigation resources.
const KEY='pt038-orbit-'+PROFILE+'-v3';
const SHELL=new Map([
  ['/offline',/^text\/html\b/], ['/icon.svg',/^image\/svg\+xml\b/],
  ['/manifest.webmanifest',/^application\/manifest\+json\b/],
  ['/orbit/site.css',/^text\/css\b/],
  ...['/register-sw.js',...['orbit','ledger','copy','control','vault','fixture','transfer','handoff'].map(name=>'/orbit/'+name+'.js')]
    .map(path=>[path,/^(?:text|application)\/javascript\b/])
]);
const options={credentials:PROFILE==='signed'?'same-origin':'omit',redirect:'error',cache:'no-store',referrerPolicy:'no-referrer'};
async function resource(path) {
  const response=await fetch(path,options);
  if (response.status!==200 || response.type!=='basic' || response.headers.get('X-Constellation-Asset')!=='orbit-v3' ||
      !SHELL.get(path).test(response.headers.get('Content-Type')||'')) throw Error('Missing investigation resource');
  return response;
}
async function prepare(repair=false) {
  const storage=await caches.open(KEY);
  const exists=new Set(repair?(await storage.keys()).map(req=>new URL(req.url).pathname):[]);
  await Promise.all([...SHELL.keys()].filter(path=>!exists.has(path)).map(async path=>{
    await storage.put(path,await resource(path));
  }));
}
self.addEventListener('install',event=>event.waitUntil(prepare()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{
  for (const name of await caches.keys()) {
    if (name!==KEY && (/^pt038-(?:orbit-|private-shell-)/.test(name) ||
        (PROFILE==='signed' && name.startsWith('pt038-map-')))) await caches.delete(name);
  }
  await self.clients.claim();
})()));
self.addEventListener('message',event=>{
  if (event.data?.type!=='ORBIT_STATUS' || !event.ports[0]) return;
  event.waitUntil((async()=>{
    let ready=true;
    try { await prepare(true); } catch { ready=false; }
    event.ports[0].postMessage({ready,profile:PROFILE});
  })());
});
self.addEventListener('fetch',event=>{
  const req=event.request, url=new URL(req.url);
  if (req.method!=='GET'||url.origin!==location.origin||url.search||req.headers.has('Range')) return;
  if (req.mode==='navigate' && (url.pathname==='/' || url.pathname==='/map')) {
    // Older installations launch at /. The separate native map is opt-in via /map.
    if (PROFILE==='local' && url.pathname==='/map') return;
    event.respondWith(fetch(req).catch(()=>caches.match('/offline',{cacheName:KEY})));
  } else if (SHELL.has(url.pathname)) {
    event.respondWith((async()=>await caches.match(url.pathname,{cacheName:KEY})||await resource(url.pathname))());
  }
});
