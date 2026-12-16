// launcher.js — estado de la CLI activa (modo + toggles) y sonda de la bóveda.
//
// El estado llega a RouteActions por CONTEXTO, no por props: ese componente se instancia
// desde dos árboles distintos (RutasView, dentro de una renderNode recursiva de nivel de
// módulo, y Rows/SearchResults), así que pasarlo por props obligaría a cambiar la firma de
// renderNode y a atravesar componentes intermedios que no usan el dato.
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { leerPrefs, prefsAGuardar } from '../extension/lib/rutas.js';

const LauncherContext = createContext({ cli: null, comando: () => '', motivo: () => '' });
export const LauncherProvider = LauncherContext.Provider;
export function useLauncher() { return useContext(LauncherContext); }

const LS_KEY = 'rutas-jump:lanzadores';

// Los toggles `warn` nunca se leen de disco: la regla (leerPrefs y prefsAGuardar) está en extension/lib/rutas.js, la
// misma que usa la extensión de Chrome. Aquí solo se lee y se escribe el localStorage.
export function cargarPrefs(clis) {
  let raw = {};
  try { raw = JSON.parse(localStorage.getItem(LS_KEY)) || {}; } catch (e) {}
  return leerPrefs(raw, clis);
}

export function guardarPrefs(prefs, clis) {
  try { localStorage.setItem(LS_KEY, JSON.stringify(prefsAGuardar(prefs, clis))); } catch (e) {}
}

// Estado de la bóveda. Se refresca al montar y al recuperar el foco de la ventana: el PIN se
// teclea en TU terminal, o sea que para desbloquear hay que salir de aquí, y al volver siempre
// hay un evento focus. Sin setInterval: /mnt/chromeos va por 9p y no merece un bucle.
export function useVault() {
  const [vault, setVault] = useState(null);

  const refresh = useCallback(() => {
    fetch('api/llave', { headers: { Accept: 'application/json' } })
      .then((r) => {
        // Un servidor viejo (o un file://) responde 200 con el HTML del dashboard por el
        // catch-all: sin esta comprobación, JSON.parse se comería 1,2 MB antes de fallar.
        if (!r.ok) throw new Error('http ' + r.status);
        if (!(r.headers.get('content-type') || '').includes('application/json')) {
          throw new Error('respuesta no-JSON');
        }
        return r.json();
      })
      .then(setVault)
      .catch(() => setVault((prev) => (prev && prev.instalada
        ? { ...prev, error: true, ambitos: (prev.ambitos || []).map((a) => ({ ...a, estado: 'desconocido' })) }
        : { instalada: false, pendrive: false, ambitos: [], error: true })));
  }, []);

  useEffect(() => {
    refresh();
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, [refresh]);

  return vault;
}
