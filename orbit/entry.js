(() => {
  const status=document.getElementById('readiness'), install=document.getElementById('install');
  const copy={
    checking:['Preparing offline map…','Preparando el mapa…','オフライン地図の準備中…'],
    ready:['Available offline','Disponible sin conexión','オフラインで利用可能'],
    unavailable:['Offline files incomplete. Reopen with the app running.','Vuelve a abrir con el servidor activo para completar la instalación.','サーバーの起動後に再度開いてください。'],
    update:['Update ready. Save work and close all Constellation windows.','Actualización lista. Guarda el trabajo y cierra las ventanas.','更新できます。保存後、全ウィンドウを閉じてください。'],
    install:['Install','Instalar','インストール']
  };
  let prompt, state='checking';
  function show(next) {
    state=next;
    if (!status) return;
    const index={en:0,es:1,ja:2}[document.documentElement.lang]||0;
    status.dataset.state=state;
    status.textContent=copy[state][index];
    install.hidden=!(state==='ready'&&prompt);
    install.textContent=copy.install[index];
  }
  document.addEventListener('orbit-locale',()=>show(state));
  if (install) {
    window.addEventListener('beforeinstallprompt',event=>{
      event.preventDefault();
      prompt=event;
      show(state);
    });
    install.addEventListener('click',async()=>{
      if (state!=='ready' || !prompt) return;
      await prompt.prompt();
      prompt=null;
      show(state);
    });
  }
  if (!('serviceWorker' in navigator)) return show('unavailable');
  show(state);
  const timeout=setTimeout(()=>show('unavailable'),20000);
  async function setup() {
    const registration=await navigator.serviceWorker.getRegistration('/') ||
      await navigator.serviceWorker.register('/sw.js',{scope:'/',updateViaCache:'none'});
    function notice() {
      if (registration.waiting) {
        clearTimeout(timeout);
        show('update');
      }
    }
    registration.addEventListener('updatefound',()=>registration.installing?.addEventListener('statechange',notice));
    registration.installing?.addEventListener('statechange',notice);
    if (registration.active) registration.update().catch(()=>{});
    const current=await navigator.serviceWorker.ready;
    const channel=new MessageChannel();
    channel.port1.onmessage=event=>{
      clearTimeout(timeout);
      const {ready,profile}=event.data;
      document.documentElement.dataset.profile=profile;
      show(registration.waiting?'update':ready?'ready':'unavailable');
      channel.port1.close();
    };
    current.active.postMessage({type:'ORBIT_STATUS'}, [channel.port2]);
    notice();
  }
  setup().catch(()=>show('unavailable'));
})();
