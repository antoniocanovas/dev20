#!/bin/sh
# Instala en el n8n del servidor los flujos generados con build_workflow.py: copia de seguridad, importación y publicación.
#   sh n8n/instalar.sh                         # los tres flujos publicados
#   sh n8n/instalar.sh herramientas            # solo uno o varios: chat, herramientas, registro
#   COPIA=02 sh n8n/instalar.sh herramientas   # la copia de pruebas
# La copia de cada flujo queda en /root/backups/<id>_<fecha>.json. import:workflow despublica el flujo y publish:workflow
# lo vuelve a publicar en la BD. Desde n8n 2.47 no hace falta republicar desde la interfaz ni reiniciar: n8n lee la
# versión publicada de la BD en cada petición. Para comprobarlo, la URL del chat y la de ayc-cambios deben dar 401
# (piden usuario) y no 404; si dieran 404, despublicar y volver a publicar desde la interfaz.
set -e
SSH="ssh -p 22022 root@217.154.182.5"
D=$(cd "$(dirname "$0")" && pwd)
if [ "$COPIA" = 02 ]; then N=2; B=chat-ia-clientes-ayc-02; CHAT=ChatIaClienAYC02; else N=1; B=chat-ia-clientes-ayc; CHAT=ChatIaClienAYC01; fi
[ $# -eq 0 ] && set -- herramientas registro chat   # el chat al final: sus herramientas llaman al de herramientas
for p in "$@"; do
  case "$p" in
    chat) id=$CHAT; f=$B.json;;
    herramientas) id=AycHerramientas$N; f=$B-herramientas.json;;
    registro) id=AycRegistroCamb$N; f=$B-registro.json;;
    *) echo "flujo desconocido: $p (chat, herramientas o registro)"; exit 1;;
  esac
  scp -q -P 22022 "$D/$f" root@217.154.182.5:/tmp/w_$id.json
  $SSH "set -e; C=\$(docker ps -q -f name=ia-support_n8n.1); BK=/root/backups/${id}_\$(date +%Y%m%d_%H%M).json
    docker exec \$C n8n export:workflow --id=$id --output=/tmp/bk.json >/dev/null && docker cp \$C:/tmp/bk.json \$BK
    docker cp /tmp/w_$id.json \$C:/tmp/w.json && docker exec \$C n8n import:workflow --input=/tmp/w.json
    docker exec \$C n8n publish:workflow --id=$id
    docker exec -u root \$C rm -f /tmp/w.json /tmp/bk.json; rm -f /tmp/w_$id.json; echo \"$id instalado (copia en \$BK)\""
done
