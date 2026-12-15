// data.js — adaptadores puros (sin React) sobre el objeto DATA que inyecta generate-dashboard.js.
//
// Lo que comparte con la extensión de Chrome (el comando de arranque, la búsqueda y el árbol de una sección) vive en
// extension/lib/rutas.js: una sola fuente, para que el panel y la extensión copien exactamente lo mismo. Aquí queda
// solo lo del árbol de React Spectrum.
import { buildSectionTree } from '../extension/lib/rutas.js';

export {
  buildSectionTree, shellQuote, cdCommand, ambitoPendiente, seccionDe, buildCommand, SEARCH_CAP, filterFolders,
  filterCommands, cliInstalada, sinComando, cliPorDefecto,
} from '../extension/lib/rutas.js';

// Decora recursivamente un nodo de carpeta con id estable + aliases, para TreeView.
function decorateFolder(node, data) {
  return {
    id: 'f:' + node.abs,
    name: node.name,
    abs: node.abs,
    rel: node.rel,
    kind: 'folder',
    aliases: data.aliasByPath[node.abs] || [],
    children: (node.children || []).map((c) => decorateFolder(c, data)),
  };
}

// Construye los items top-level del TreeView de Rutas:
//   [⭐ Favoritos]?  +  un nodo por sección (My Drive · Unidades Compartidas · Home)
// CADA SECCIÓN ES UN NODO DE PRIMER NIVEL (no una etiqueta): lleva su alias de raíz
// (cd-drive/cd-sd/cd-home) y se expande a su árbol de carpetas.
export function buildRutasTree(data) {
  const items = [];

  if (data.favorites && data.favorites.length) {
    items.push({
      id: 'group:favs',
      name: '⭐ Favoritos',
      kind: 'favs',
      aliases: [],
      count: data.favorites.length,
      children: data.favorites.map((f) => ({
        id: 'fav:' + f.abs + ':' + f.alias,
        name: f.alias,
        description: f.rel,
        abs: f.abs,
        kind: 'fav',
        aliases: [f.alias],
        children: [],
      })),
    });
  }

  (data.sections || []).forEach((section) => {
    items.push({
      id: 'sec:' + (section.id || section.base),
      name: section.label,
      abs: section.base,
      kind: 'section',
      aliases: data.aliasByPath[section.base] || [],
      count: (section.folders || []).filter((f) => f.depth === 1).length,
      children: buildSectionTree(section).map((n) => decorateFolder(n, data)),
    });
  });

  return items;
}
