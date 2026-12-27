/* Recebe as notificações do site, mesmo com a página fechada, e avisa quando falta conexão. */

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

// Sem internet, abrir ou recarregar mostra este aviso no lugar da tela de erro do navegador.
const OFFLINE = `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Sem conexão</title>
<body style="margin:0;min-height:100vh;display:grid;place-content:center;justify-items:center;gap:16px;padding:24px;text-align:center;font:17px/1.5 system-ui,sans-serif;background:#fbf6f1;color:#2a1614">
<h1 style="margin:0;font-size:24px">Sem conexão</h1><p style="margin:0">Confira a internet. A página volta sozinha quando a conexão voltar.</p>
<button onclick="location.reload()" style="min-height:44px;padding:0 24px;border:0;border-radius:999px;background:#6d170f;color:#fff;font:inherit">Tentar de novo</button>
<script>addEventListener("online", () => location.reload())</script>`;

self.addEventListener("fetch", (event) => {
  if (event.request.mode !== "navigate") return;
  event.respondWith(fetch(event.request).catch(() => new Response(OFFLINE, { headers: { "Content-Type": "text/html; charset=utf-8" } })));
});

self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = { body: event.data ? event.data.text() : "" };
  }
  const title = data.title || "Brunoise Gastronomia";
  event.waitUntil(self.registration.showNotification(title, {
    body: data.body || "",
    icon: "/static/icone-192.png",
    badge: "/static/selo-96.png",
    tag: data.tag || "brunoise",
    renotify: Boolean(data.renotify && data.tag), // mensagem nova na mesma conversa avisa de novo
    lang: "pt-BR",
    data: { url: data.url || "/" },
  }));
});

// Tocar na notificação abre o site na página certa (ou traz para frente a aba já aberta).
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = new URL(event.notification.data?.url || "/", self.location.origin).href;
  event.waitUntil((async () => {
    const tabs = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    const tab = tabs.find((t) => new URL(t.url).origin === self.location.origin);
    if (tab) {
      await tab.focus();
      if ("navigate" in tab) {
        try {
          await tab.navigate(url);
        } catch {
          /* aba não controlada: fica na página atual */
        }
      }
      return;
    }
    await self.clients.openWindow(url);
  })());
});
