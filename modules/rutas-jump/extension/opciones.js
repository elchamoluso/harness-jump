// opciones.js — las opciones: el puerto del servidor local, el botón en la página y las nubes opcionales (Dropbox y
// OneDrive: activarlas pide a Chrome el permiso de ese sitio; desactivarlas lo devuelve).
import * as servidor from './lib/servidor.js';
import { OPCIONALES } from './lib/pagina.js';

const t = (clave, ...subs) => chrome.i18n.getMessage(clave, subs.map(String)) || clave;
const $ = (id) => document.getElementById(id);

async function guardar(cambio) {
  const { ajustes } = await chrome.storage.local.get('ajustes');
  await chrome.storage.local.set({ ajustes: { ...(ajustes || {}), ...cambio } });
  aviso(t('opciones_guardado'));
}

let reloj = 0;
function aviso(texto) {
  const caja = $('tostada');
  caja.querySelector('span').textContent = texto;
  caja.hidden = false;
  clearTimeout(reloj);
  reloj = setTimeout(() => { caja.hidden = true; }, 1600);
}

async function probar() {
  const estado = $('prueba');
  estado.hidden = false;
  estado.dataset.state = 'busy';
  estado.textContent = t('estado_conectando');
  try {
    const { cuerpo, host } = await servidor.datos({ espera: 8000 });
    estado.dataset.state = 'ok';
    estado.textContent = t('opciones_prueba_bien', host, (cuerpo.stats && cuerpo.stats.folderCount) || 0);
  } catch (e) {
    const p = (await servidor.ajustes()).puerto;
    estado.dataset.state = e.estado === 'apagado' ? 'off' : 'error';
    estado.textContent = e.estado === 'origen' || e.estado === 'antiguo' ? t('estado_' + e.estado)
      : t('opciones_prueba_mal', '127.0.0.1:' + p);
  }
}

async function arrancar() {
  document.documentElement.lang = chrome.i18n.getUILanguage();
  document.title = t('opciones_titulo');
  for (const el of document.querySelectorAll('[data-i18n]')) el.textContent = t(el.dataset.i18n);
  $('id-extension').textContent = chrome.runtime.id;
  // Sin «key» en el manifest (el paquete de la tienda la quita), el ID no sale de ella: lo pone la tienda.
  if (!chrome.runtime.getManifest().key) $('id-ayuda').textContent = t('opciones_id_ayuda_tienda');

  const a = await servidor.ajustes();
  $('puerto').value = a.puerto;
  $('boton').checked = a.boton;
  $('puerto').addEventListener('change', async (ev) => {
    const n = Number(ev.target.value);
    if (!Number.isInteger(n) || n < 1 || n > 65535) {
      ev.target.value = (await servidor.ajustes()).puerto;
      return;
    }
    await guardar({ puerto: n });
    probar();
  });
  $('probar').addEventListener('click', probar);
  $('boton').addEventListener('change', (ev) => guardar({ boton: ev.target.checked }));

  for (const [nube, origins] of Object.entries(OPCIONALES)) {
    const caja = $('nube-' + nube);
    caja.checked = await chrome.permissions.contains({ origins });
    caja.addEventListener('change', async () => {
      // Dentro del gesto del clic: Chrome solo enseña el permiso así.
      const ok = caja.checked
        ? await chrome.permissions.request({ origins }).catch(() => false)
        : await chrome.permissions.remove({ origins }).catch(() => false);
      if (!ok) caja.checked = !caja.checked;
      else aviso(t('opciones_guardado'));
    });
  }
  probar();
}

arrancar();
