// Cache only public app assets; private API responses and invoice PDFs are never cached.
const CACHE_NAME="taskafdy-studio-v5.4-m3";
const SHELL=["/","/index.html","/tokens.css","/styles.css","/components.css","/compact-apollo.css","/apollo-icons/overview.svg","/apollo-icons/workitems.svg","/apollo-icons/workitem.svg","/apollo-icons/tasks.svg","/apollo-icons/workboard.svg","/apollo-icons/myday.svg","/apollo-icons/clients.svg","/apollo-icons/invoices.svg","/apollo-icons/team.svg","/apollo-icons/insights.svg","/apollo-icons/activity.svg","/apollo-icons/settings.svg","/apollo-icons/admin.svg","/apollo-icons/workflows.svg","/apollo-icons/forms.svg","/apollo-icons/form.svg","/apollo-icons/formbuilder.svg","/apollo-icons/formfill.svg","/apollo-icons/formsubmissions.svg","/apollo-icons/documentation.svg","/apollo-icons/search.svg","/apollo-icons/plus.svg","/apollo-icons/chevron.svg","/apollo-icons/menu.svg","/apollo-icons/arrow.svg","/apollo-icons/lock.svg","/apollo-icons/download.svg","/apollo-icons/mail.svg","/apollo-icons/check.svg","/apollo-icons/undo.svg","/apollo-icons/edit.svg","/apollo-icons/trash.svg","/apollo-icons/info.svg","/apollo-icons/layout.svg","/app.js","/process_ui.js","/process_builder_ui.js","/workflow_ui.js","/forms_ui.js","/connections_ui.js","/icon.svg","/icon-192.png","/icon-512.png","/manifest.webmanifest"];
self.addEventListener("install",event=>{
  event.waitUntil(caches.open(CACHE_NAME).then(cache=>cache.addAll(SHELL)));
  self.skipWaiting();
});
self.addEventListener("activate",event=>{
  event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==CACHE_NAME).map(k=>caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch",event=>{
  const url=new URL(event.request.url);
  if(event.request.method!=="GET"||url.origin!==self.location.origin||url.pathname.startsWith("/api/"))return;
  if(url.pathname==="/"||SHELL.includes(url.pathname)){
    event.respondWith(fetch(event.request).then(response=>{
      if(response.ok){const clone=response.clone();caches.open(CACHE_NAME).then(c=>c.put(event.request,clone))}
      return response;
    }).catch(()=>caches.match(event.request)));
  }
});