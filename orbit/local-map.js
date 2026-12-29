// Included only by personal local launchers. Keep the prior map available
// on its own route and separate it from the fictional starter and desk files.
const NATIVE='pt038-map-bokeh-v2', LEGACY='pt038-map-v1';
function markArchive(text,stamp) {
  const when=stamp?' · '+stamp:'';
  const body=text.replace(/<meta http-equiv="refresh" content="\d+">/ig,'');
  const banner='<span role="status">Offline · saved snapshot'+when+'</span>';
  // Only change the dedicated status node. Literal HTML tags also occur in
  // Bokeh's inline script. Preserve older pages that predate this marker.
  const status='<span id="map-freshness">Selected snapshot</span>';
  const snapshot=body.includes(status) ? body.replace(status,banner)
    : body.replace(/<\/body>(\s*<\/html>)?\s*$/i, end=>banner+end);
  return new Response(snapshot,{
    headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}
  });
}
async function archivedMap() {
  const current=await caches.match('/map',{cacheName:NATIVE});
  if (current) return current;
  const old=await caches.match('/',{cacheName:LEGACY});
  if (old?.ok && old.headers.get('Content-Type')?.startsWith('text/html')) return markArchive(await old.text());
  return caches.match('/offline',{cacheName:KEY});
}
self.addEventListener('message',event=>{
  if (event.data?.type!=='ORBIT_FORGET_MAP'||!event.ports[0]) return;
  event.waitUntil((async()=>{
    await Promise.all([NATIVE,LEGACY].map(name=>caches.delete(name)));
    event.ports[0].postMessage(true);
  })());
});
self.addEventListener('fetch',event=>{
  const req=event.request,url=new URL(req.url);
  if (req.method!=='GET'||req.mode!=='navigate'||url.origin!==location.origin||url.search||
      url.pathname!=='/map'||req.headers.has('Range')) return;
  event.respondWith((async()=>{
    let response;
    try { response=await fetch(req); }
    catch { return archivedMap(); }
    if (response.status===200 && response.headers.get('X-Constellation-Map')==='local' &&
        response.headers.get('Content-Type')?.startsWith('text/html')) {
      try {
        const snapshot=markArchive(await response.clone().text(),new Date().toISOString());
        const storage=await caches.open(NATIVE);
        await storage.put('/map',snapshot);
        await caches.delete(LEGACY);
      } catch { /* An unavailable cache must not prevent viewing the native map. */ }
    }
    return response;
  })());
});
