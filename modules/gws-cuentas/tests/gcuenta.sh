#!/usr/bin/env bash
# tests/gcuenta.sh — gcuenta estado (los registros de gcloud) y gcuenta purgar, con binarios falsos y sin red.
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"
g=$kit/bin/gcuenta

# Un gcloud falso que contesta lo que pregunta «estado»; disable_file_logging sale de $DFL, la configuración de la
# cuenta, salvo que lo fije el entorno, que manda (como en el gcloud de verdad).
F=$T/falsos
mkdir -p "$F"
cat >"$F/gcloud" <<'FAKE'
#!/usr/bin/env bash
case "$*" in
    "auth list"*) echo "Admin@Asociacion.example" ;;
    "config get-value project") echo "proy-asoc" ;;
    "config get-value core/disable_file_logging") printf '%s\n' "${CLOUDSDK_CORE_DISABLE_FILE_LOGGING-${DFL-}}" ;;
    "auth print-access-token") echo "ya29.falso" ;;
esac
FAKE
chmod 755 "$F/gcloud"
export GCUENTAS_GCLOUD_BIN_DIR=$F GCUENTAS_GWS_BIN=$F/no-hay GCUENTAS_CLASP_BIN=$F/no-hay

echo "estado: los registros de gcloud"
mkdir -p "$HOME/.config/gcloud-asociacion/logs/2026.12.12"
touch "$HOME/.config/gcloud-asociacion/logs/2026.12.12/a.log" "$HOME/.config/gcloud-asociacion/logs/2026.12.12/b.log"
salida=$("$g" estado asociacion 2>&1)
contiene "gcloud bien" "gcloud  OK  proyecto proy-asoc" "$salida"
contiene "avisa de que guarda registros, y cuántos" "guarda registros en disco (2 archivos en ~/.config/gcloud-asociacion/logs)" "$salida"
contiene "dice cómo apagarlos" "→ apágalos: GCUENTA=asociacion gcloud config set core/disable_file_logging true" "$salida"
contiene "y cómo borrar los que hay" "rm -r ~/.config/gcloud-asociacion/logs" "$salida"
cache=$(cat "$GCUENTAS_CACHE/estado-asociacion.json")
contiene "la caché lo apunta" '"registros": "encendidos", "archivos_de_registro": 2' "$cache"
esperar "y no borra nada" 2 "$(find "$HOME/.config/gcloud-asociacion/logs" -type f | wc -l)"
salida=$(DFL=True "$g" estado asociacion 2>&1)
esperar "apagados: no avisa" "" "$(printf '%s\n' "$salida" | grep 'registros en disco')"
contiene "y la caché lo dice" '"registros": "apagados"' "$(cat "$GCUENTAS_CACHE/estado-asociacion.json")"

echo "purgar:"
for id in empresa asociacion; do
    for h in gws gcloud clasp; do mkdir -p "$HOME/.config/$h-$id" && printf 'x' >"$HOME/.config/$h-$id/secreto"; done
    printf '{}' >"$GCUENTAS_CACHE/estado-$id.json"
done
: >"$HOME/.config/gws" && chmod 000 "$HOME/.config/gws"           # los cepos
quedan() { # quedan <id> → cuántas de sus 4 cosas siguen
    local n=0 t
    for t in "$HOME/.config/gws-$1" "$HOME/.config/gcloud-$1" "$HOME/.config/clasp-$1" "$GCUENTAS_CACHE/estado-$1.json"; do
        [ -e "$t" ] && n=$((n + 1))
    done
    echo $n
}
# El padre de gcuenta, en una cadena de procesos de mentira comprobada hasta el 1, se llama $1.
con_padre() {
    local nombre=$1
    shift
    GCUENTAS_PROC=$T/proc-falsa bash -c 'mkdir -p "$GCUENTAS_PROC/$$"; printf "%s\n" "$0" >"$GCUENTAS_PROC/$$/comm"
printf "Name:\t%s\nPPid:\t1\n" "$0" >"$GCUENTAS_PROC/$$/status"; "$@"; exit $?' "$nombre" "$@"
}
EMAIL=Admin@Asociacion.example

salida=$("$g" purgar asociacion --ensayo 2>&1); rc=$?
esperar "--ensayo sale 0" 0 "$rc"
contiene "dice lo que hay: gws" "~/.config/gws-asociacion" "$salida"
contiene "gcloud, con sus registros" "~/.config/gcloud-asociacion" "$salida"
contiene "clasp" "~/.config/clasp-asociacion" "$salida"
contiene "y su estado en la caché" "estado-asociacion.json" "$salida"
contiene "y que no borra" "Ensayo: no he borrado nada" "$salida"
esperar "ensayo: no borra nada" 4 "$(quedan asociacion)"

salida=$(printf '%s\n' "$EMAIL" | CLAUDECODE=1 "$g" purgar asociacion 2>&1); rc=$?
esperar "un agente (por sus variables): no" 1 "$rc"
contiene "y dice por qué" "solo lo hace el usuario" "$salida"
salida=$(printf '%s\n' "$EMAIL" | con_padre claude "$g" purgar asociacion 2>&1); rc=$?
esperar "un agente (por la cadena de procesos): no" 1 "$rc"
contiene "y lo nombra" "lo pide un agente: claude" "$salida"
salida=$(printf '%s\n' "$EMAIL" | "$g" purgar asociacion 2>&1); rc=$?
esperar "sin poder mirar /proc: no" 1 "$rc"
contiene "y dice qué hacer si eres tú" "GCUENTAS_HUMANO=1 gcuenta purgar asociacion" "$salida"
salida=$(printf '%s\n' "$EMAIL" | con_padre bash "$g" purgar asociacion 2>&1); rc=$?
esperar "sin agente pero sin terminal: no" 1 "$rc"
contiene "y lo dice" "sin una terminal delante" "$salida"
salida=$(printf 'otra@cosa.example\n' | GCUENTAS_HUMANO=1 con_padre bash "$g" purgar asociacion 2>&1); rc=$?
esperar "con otro email: no" 1 "$rc"
contiene "y lo dice" "no coincide: no borro nada" "$salida"
esperar "después de todo eso, nada borrado" 4 "$(quedan asociacion)"

salida=$(printf '  admin@asociacion.EXAMPLE \n' | GCUENTAS_HUMANO=1 con_padre bash "$g" purgar asociacion 2>&1); rc=$?
esperar "tú, con su email (sin mirar mayúsculas ni espacios): sale 0" 0 "$rc"
esperar "lo borra todo" 0 "$(quedan asociacion)"
esperar "las otras cuentas, intactas" 4 "$(quedan empresa)"
esperar "y los cepos" "0" "$(stat -c %a "$HOME/.config/gws")"
contiene "dice cómo quitarle el acceso en Google, con su cuenta" \
    "https://myaccount.google.com/permissions?authuser=Admin%40Asociacion.example" "$salida"
contiene "y lo de su línea de la configuración" "cuenta|asociacion|" "$salida"
salida=$("$g" purgar asociacion 2>&1); rc=$?
esperar "otra vez: no queda nada" 0 "$rc"
contiene "y lo dice" "no guarda nada" "$salida"
salida=$(printf 'admin@empresa.example\n' | GCUENTAS_HUMANO=1 con_padre bash "$g" purgar empresa 2>&1)
contiene "la de por defecto, con aviso" "Es la cuenta por defecto" "$salida"
esperar "una cuenta que no existe" 1 "$("$g" purgar nadie >/dev/null 2>&1; echo $?)"
esperar "sin id" 1 "$("$g" purgar >/dev/null 2>&1; echo $?)"

resumen
