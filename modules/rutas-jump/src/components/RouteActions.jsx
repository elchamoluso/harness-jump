// RouteActions — clúster de acciones reutilizable (filas de árbol, favoritos, búsqueda).
//
// CAMBIO CLAVE (verificado contra @adobe/react-spectrum 3.47.1,
// dist/private/tree/TreeView.mjs): TreeViewItemContent envuelve a sus hijos en un
// SlotProvider que asigna la clase `treeActions` (borde DERECHO) a cualquier
// ActionGroup/ActionButton vía los slots actionGroup/actionButton. Por eso antes este
// clúster aparecía pegado a la derecha, lejos del nombre. La solución es devolver un
// <Flex> SIN slot (no ActionGroup): el SlotProvider no lo captura, así que renderiza
// donde lo coloquemos — aquí, en la línea justo debajo del nombre.
import { Flex, ActionButton, Text, TooltipTrigger, Tooltip } from '@adobe/react-spectrum';
import { copyText } from '../clipboard';
import { cdCommand } from '../data';
import { useLauncher } from '../launcher';
import Logo from './Logo';

const BTN = { minWidth: 0, height: 28, paddingInline: 10 };

export default function RouteActions({ abs, aliases = [] }) {
  // La CLI activa viene por contexto (ver launcher.js). El comando se calcula aquí, en el
  // render, para que onPress pueda llamar a copyText SÍNCRONAMENTE: si se copiara tras un
  // await o un fetch, la activación transitoria del usuario ya habría caducado.
  const { cli, comando, motivo } = useLauncher();
  const cmd = cli ? comando(abs) : '';
  // Sin comando, el botón sale en gris y dice por qué: la CLI no está instalada, o la raíz es de su lanzador (solo Claude Code).
  const por = cli && !cmd ? motivo(abs) : '';
  const porQue = por === 'no-instalada' ? 'no está instalado en este equipo'
    : por === 'lanzador' ? 'esta raíz se abre con su lanzador, solo con Claude Code' : '';
  // Citado con shellQuote, como el de la CLI: entre comillas dobles, una carpeta con $(…), `…`, «"» o
  // «!» ejecutaría lo que lleva dentro al pegarlo en la terminal.
  const cd = cdCommand(abs);

  return (
    <Flex direction="row" gap="size-100" wrap alignItems="center" UNSAFE_style={{ rowGap: 8 }}>
      {aliases.map((a) => (
        <TooltipTrigger key={'alias:' + a} delay={400}>
          <ActionButton isQuiet UNSAFE_className="rutas-copybtn" onPress={() => copyText(a)} aria-label={'Copiar alias ' + a} UNSAFE_style={BTN}>
            <Text UNSAFE_className="rutas-mono" UNSAFE_style={{ fontSize: '12px' }}>{a}</Text>
          </ActionButton>
          <Tooltip>Copiar alias «{a}»</Tooltip>
        </TooltipTrigger>
      ))}

      <TooltipTrigger delay={400}>
        <ActionButton isQuiet UNSAFE_className="rutas-copybtn" onPress={() => copyText(abs)} aria-label={'Copiar ruta absoluta: ' + abs} UNSAFE_style={BTN}>
          <Text UNSAFE_style={{ fontSize: '12px' }}>Copiar ruta</Text>
        </ActionButton>
        <Tooltip>{abs}</Tooltip>
      </TooltipTrigger>

      <TooltipTrigger delay={400}>
        <ActionButton isQuiet UNSAFE_className="rutas-copybtn" onPress={() => copyText(cd)} aria-label={'Copiar comando cd a: ' + abs} UNSAFE_style={BTN}>
          <Text UNSAFE_style={{ fontSize: '12px' }}>cd</Text>
        </ActionButton>
        <Tooltip>{cd}</Tooltip>
      </TooltipTrigger>

      {porQue ? (
        <ActionButton isQuiet isDisabled UNSAFE_className="rutas-runbtn" aria-label={cli.name + ': ' + porQue} UNSAFE_style={BTN}>
          <Text UNSAFE_style={{ fontSize: '12px' }}><Logo id={cli.logo} fallback="📋" size={13} chip gris />{cli.name}</Text>
        </ActionButton>
      ) : cli && cmd ? (
        <TooltipTrigger delay={400}>
          <ActionButton
            isQuiet
            UNSAFE_className="rutas-runbtn"
            onPress={() => copyText(cmd)}
            aria-label={'Copiar comando para ' + cli.name + ': ' + cmd}
            UNSAFE_style={BTN}
          >
            <Text UNSAFE_style={{ fontSize: '12px' }}><Logo id={cli.logo} fallback="📋" size={13} chip />{cli.name}</Text>
          </ActionButton>
          <Tooltip>
            <Text UNSAFE_className="rutas-mono" UNSAFE_style={{ fontSize: '11.5px' }}>{cmd}</Text>
          </Tooltip>
        </TooltipTrigger>
      ) : null}
    </Flex>
  );
}
