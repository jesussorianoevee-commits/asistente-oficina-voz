// Solo hace la app instalable: todo va a la red (el libro y la voz necesitan el servidor).
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
