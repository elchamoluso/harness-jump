// clipboard.js — copia al portapapeles con fallback para file:// (port de copyText
// del dashboard vanilla). Esencial: el dashboard puede abrirse como archivo local,
// donde navigator.clipboard no está disponible.
import { ToastQueue } from '@adobe/react-spectrum';
import { SIMBOLO } from './theme.js';

function execCommandCopy(text) {
  try {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.top = '0';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(ta);
    return ok;
  } catch (e) {
    return false;
  }
}

// El aviso de copiado del design system (hj-toast, con sus estilos en theme.js). Entra en una zona role="status" que
// ya estaba en la página (la primera vez, un fotograma después de crearla): así el lector de pantalla lo anuncia.
let zona = null;
let reloj = 0;
function avisarCopiado(texto) {
  const nueva = !zona;
  if (nueva) {
    zona = document.createElement('div');
    zona.className = 'rutas-toasts';
    zona.setAttribute('role', 'status');
    document.body.appendChild(zona);
  }
  const caja = document.createElement('div');
  caja.className = 'rutas-toast';
  const simbolo = document.createElement('img');
  simbolo.className = 'rutas-toast__symbol';
  simbolo.src = SIMBOLO;
  simbolo.alt = '';
  const frase = document.createElement('span');
  frase.textContent = texto;
  caja.append(simbolo, frase);
  const poner = () => zona.replaceChildren(caja);
  if (nueva) requestAnimationFrame(poner);
  else poner();
  clearTimeout(reloj);
  reloj = setTimeout(() => zona.replaceChildren(), 1500);
}

export async function copyText(text) {
  let ok = false;
  // Intenta la API moderna primero (https/localhost). Si rechaza (ventana sin foco,
  // permiso denegado…), cae SIEMPRE al fallback execCommand, que también cubre file://.
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch (e) {
      ok = false;
    }
  }
  if (!ok) ok = execCommandCopy(text);

  if (ok) avisarCopiado('Copiado al portapapeles');
  else ToastQueue.negative('No se pudo copiar', { timeout: 2500 });
  return ok;
}
