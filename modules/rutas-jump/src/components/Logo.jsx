// Logo — el símbolo de cada CLI (Claude Code, Codex, agy) en lugar de su emoji.
// Los SVG son de Lobe Icons (MIT; ver src/logos/) y entran en el bundle como data: URL, así que el
// dashboard sigue sin pedir nada a la red. Cada uno va en una <img>: así sus degradados, que usan
// ids, no chocan entre copias aunque el mismo logo salga varias veces en la página.
import claudecode from '../logos/claudecode.svg';
import codex from '../logos/codex.svg';
import antigravity from '../logos/antigravity.svg';

const LOGOS = { claudecode, codex, antigravity };

// id: el campo «logo» de launchers.json o commands.json. Si no hay logo con ese id, sale el emoji
// de «icon» (fallback), como antes; y si tampoco hay emoji, nada. chip: sobre un fondo blanco
// redondeado, para los botones de color (el azul de Antigravity se perdía en el azul del botón). gris: el de un agente
// que no está instalado en este equipo.
export default function Logo({ id, fallback, size = 16, chip = false, gris = false }) {
  const src = id && LOGOS[id];
  if (!src) return fallback ? fallback + ' ' : null;
  return (
    <img
      src={src}
      alt=""
      aria-hidden="true"
      width={size}
      height={size}
      style={{
        verticalAlign: 'text-bottom',
        marginRight: '6px',
        ...(chip ? { background: '#fff', borderRadius: '3px', padding: '1px' } : {}),
        ...(gris ? { filter: 'grayscale(1)', opacity: 0.5 } : {}),
      }}
    />
  );
}
