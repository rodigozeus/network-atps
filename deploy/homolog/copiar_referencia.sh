#!/usr/bin/env bash
# Copia de atps_db (produção) para atps_homolog só as tabelas de referência, sem dados de pessoas:
#   - unidades_siorg e unidades_siorg_detalhe (estrutura oficial, dado público);
#   - temas (catálogo), sem a autoria (criado_por_id fica vazio).
# Rodar no servidor, depois das migrações da homologação e antes de semear_homolog.py.
# Pode rodar de novo: as unidades são substituídas; o catálogo só é trocado enquanto nenhum
# perfil usar temas (rode semear_homolog.py --limpar antes para trocá-lo de novo).
set -euo pipefail

PSQL="docker exec -i postgres psql -U admin -v ON_ERROR_STOP=1 -q"

for t in unidades_siorg unidades_siorg_detalhe; do
  $PSQL -d atps_homolog -c "TRUNCATE $t"
  $PSQL -d atps_db -c "COPY $t TO STDOUT" | $PSQL -d atps_homolog -c "COPY $t FROM STDIN"
  echo "$t: $($PSQL -d atps_homolog -tAc "SELECT count(*) FROM $t") linhas"
done

# A migração do catálogo já cria a lista inicial; ela é trocada pelo catálogo de produção
# enquanto nenhum perfil da homologação usar temas.
if [ "$($PSQL -d atps_homolog -tAc 'SELECT count(*) FROM temas_atuacao')" = "0" ]; then
  $PSQL -d atps_homolog -c "DELETE FROM temas"
  COLS="id, nome, tipo, apelidos, revisado, reprovado, criado_em"
  $PSQL -d atps_db -c "COPY (SELECT $COLS FROM temas) TO STDOUT" \
    | $PSQL -d atps_homolog -c "COPY temas ($COLS) FROM STDIN"
  $PSQL -d atps_homolog -c "SELECT setval(pg_get_serial_sequence('temas', 'id'), (SELECT max(id) FROM temas))" >/dev/null
  echo "temas: $($PSQL -d atps_homolog -tAc 'SELECT count(*) FROM temas') linhas"
else
  echo "temas: perfis já usam o catálogo, mantido"
fi
