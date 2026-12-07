#!/usr/bin/env bash
# tests/resolver.sh — resolución carpeta → proyecto y validación de la configuración.
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"

echo "Por ruta explícita:"
esperar "subcarpeta de Formación (ó)" formacion "$("$GR" id "$FORM/01-sub")"
esperar "raíz exacta de Formación" formacion "$("$GR" id "$FORM")"
esperar "prefijo más largo gana (Formación/01-sub/x/y → sub-form)" sub-form "$("$GR" id "$FORM/01-sub/x/y")"
esperar "Asociación Local con espacios (regla con espacios alrededor)" asociacion "$("$GR" id "$ASOC/02 comites/y z")"
esperar "MyDrive no es de nadie" "" "$("$GR" id "$D/MyDrive" 2>/dev/null)"
esperar "…y sale con 1" 1 "$("$GR" id "$D/MyDrive" >/dev/null 2>&1; echo $?)"
esperar "subcarpeta del repo (regla con ~)" app "$("$GR" id "$HOME/dev/app/src/sub")"
esperar "symlink ~/dev/app-enlace → app" app "$("$GR" id "$HOME/dev/app-enlace")"
esperar "~/dev/appx no cae en la regla ~/dev/app" "" "$("$GR" id "$HOME/dev/appx" 2>/dev/null)"
esperar "/mnt/chromeos/shared/… igual que /mnt/shared/…" formacion \
    "$("$GR" id "$T/mnt/chromeos/shared/GoogleDrive/SharedDrives/Formación/01-sub")"
esperar "Formaciónx no cae en la regla Formación" "" "$("$GR" id "$D/SharedDrives/Formaciónx" 2>/dev/null)"
esperar "carpeta que no existe bajo Formación" formacion "$("$GR" id "$FORM/no/existe")"

echo "Por carpeta actual:"
esperar "cd a Formación/01-sub" formacion "$(cd "$FORM/01-sub" && "$GR" id)"
esperar "cd por el symlink del repo" app "$(cd "$HOME/dev/app-enlace/src" && "$GR" id)"
esperar "cd por /mnt/chromeos/shared" asociacion \
    "$(cd "$T/mnt/chromeos/shared/GoogleDrive/SharedDrives/Asociación Local" && "$GR" id)"

echo "Salida del grafo:"
contiene "drive → fuera de la carpeta" "grafo:   $GRAFOS_DATOS/formacion/graphify-out" "$("$GR" cual "$FORM/01-sub")"
contiene "repo → <repo>/graphify-out" "grafo:   $(realpath "$HOME/dev/app")/graphify-out" "$("$GR" cual "$HOME/dev/app/src")"
contiene "avisos por defecto de drive" "(drive, avisos: busqueda)" "$("$GR" cual "$FORM")"
contiene "avisos por defecto de repo" "(repo, avisos: completo)" "$("$GR" cual "$HOME/dev/app")"
contiene "avisos configurados" "(drive, avisos: completo)" "$("$GR" cual "$ASOC")"

echo "Validación de la configuración:"
cp "$GRAFOS_CONF" "$T/buena.conf"
mal() { # mal <descripción> <línea que se añade>
    cp "$T/buena.conf" "$GRAFOS_CONF"
    printf '%s\n' "$2" >>"$GRAFOS_CONF"
    esperar "$1 → código 2" 2 "$("$GR" id /x >/dev/null 2>&1; echo $?)"
}
mal "slug con mayúsculas" "proyecto|Mal|/x|repo"
mal "slug repetido" "proyecto|app|/otra|repo"
mal "ruta relativa" "proyecto|rel|dev/x|repo"
mal "tipo desconocido" "proyecto|t|/t|carpeta"
mal "ruta repetida" "proyecto|otra|$FORM/|drive"
mal "avisos de un proyecto que no existe" "avisos|nadie|completo"
mal "avisos con valor raro" "avisos|app|siempre"
mal "excluir sin patrón" "excluir|app|"
mal "refresco que no es número" "refresco|mucho"
mal "directiva desconocida" "ruta|/x|app"
cp "$T/buena.conf" "$GRAFOS_CONF"
esperar "sin configuración → código 2" 2 "$(GRAFOS_CONF=$T/no.conf "$GR" id /x >/dev/null 2>&1; echo $?)"
printf 'proyecto|crlf|/crlf|repo\r\n' >>"$GRAFOS_CONF"
esperar "líneas con CRLF valen" crlf "$("$GR" id /crlf/a)"
cp "$T/buena.conf" "$GRAFOS_CONF"

echo "grafo añadir:"
mkdir -p "$D/SharedDrives/Proyecto de Ñandú" "$HOME/dev/nuevo"
git -C "$HOME/dev/nuevo" init -q
contiene "carpeta de Drive → drive con slug sin tildes" "«proyecto-de-nandu» (drive)" "$("$GR" añadir "$D/SharedDrives/Proyecto de Ñandú")"
contiene "raíz de repo → repo" "«nuevo» (repo)" "$("$GR" añadir "$HOME/dev/nuevo")"
contiene "la línea usa ~" "proyecto|nuevo|~/dev/nuevo|repo" "$(cat "$GRAFOS_CONF")"
esperar "subcarpeta de un repo → drive" drive "$("$GR" añadir "$HOME/dev/app/src" app-src >/dev/null && "$GR" cual "$HOME/dev/app/src" | sed -E 's/.*\((drive|repo),.*/\1/;q')"
esperar "slug repetido → código 1" 1 "$("$GR" añadir "$HOME/dev/appx" app >/dev/null 2>&1; echo $?)"
esperar "carpeta ya registrada → código 1" 1 "$("$GR" añadir "$FORM" otra >/dev/null 2>&1; echo $?)"
esperar "ruta que no existe → código 1" 1 "$("$GR" añadir "$T/no/existe" >/dev/null 2>&1; echo $?)"
cp "$T/buena.conf" "$GRAFOS_CONF"

echo "grafo quitar:"
grafo_falso "$GRAFOS_DATOS/asociacion/graphify-out"
mkdir -p "$GRAFOS_CACHE" && printf 'estado\n' >"$GRAFOS_CACHE/estado-asociacion"
limpiar_registro
r=$("$GR" quitar asociacion 2>&1; echo "código=$?")
contiene "drive: termina bien" "código=0" "$r"
contiene "…y lo dice" "Quitado «asociacion» (drive)" "$r"
conf=$(cat "$GRAFOS_CONF")
no_contiene "fuera su línea de proyecto" "proyecto|asociacion|" "$conf"
no_contiene "…y la de avisos" "avisos|asociacion|" "$conf"
contiene "los demás proyectos siguen" "proyecto|sub-form|" "$conf"
contiene "…y los comentarios" "# configuración de prueba" "$conf"
contiene "fuera del grafo global" "args=global remove asociacion" "$(registro)"
esperar "sus datos, apartados y no borrados" 1 "$(find "$GRAFOS_CACHE/quitados" -path '*/asociacion-*/datos/graphify-out/graph.json' | wc -l)"
esperar "…y fuera de los datos" no "$([ -e "$GRAFOS_DATOS/asociacion" ] && echo sí || echo no)"
esperar "…y fuera su estado" no "$([ -e "$GRAFOS_CACHE/estado-asociacion" ] && echo sí || echo no)"
esperar "la configuración de antes, guardada" 1 "$(cat "$GRAFOS_CACHE"/quitados/asociacion-*/proyectos.conf.antes | grep -c 'proyecto|asociacion|')"
esperar "su carpeta ya no es de nadie" "" "$("$GR" id "$ASOC" 2>/dev/null)"
"$GR" quitar formacion >/dev/null 2>&1
no_contiene "con sus «excluir»" "excluir|formacion|" "$(cat "$GRAFOS_CONF")"
esperar "la configuración que queda se lee bien" sub-form "$("$GR" id "$FORM/01-sub/x/y")"
mkdir -p "$HOME/dev/app/graphify-out"
limpiar_registro
r=$("$GR" quitar app 2>&1; echo "código=$?")
contiene "repo: termina bien" "código=0" "$r"
contiene "…quita sus hooks de git desde el repo" "args=hook uninstall
pwd=$(realpath "$HOME/dev/app")" "$(registro)"
esperar "…y aparta su graphify-out" no "$([ -e "$HOME/dev/app/graphify-out" ] && echo sí || echo no)"
esperar "slug desconocido → código 1" 1 "$("$GR" quitar no-existe >/dev/null 2>&1; echo $?)"
esperar "sin slug → código 1" 1 "$("$GR" quitar >/dev/null 2>&1; echo $?)"
cp "$T/buena.conf" "$GRAFOS_CONF"

resumen
