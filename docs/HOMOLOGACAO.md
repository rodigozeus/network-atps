# Homologação

Ambiente para testar mudanças antes de irem para produção: **https://homolog.redeatps.org**.
Tem senha na frente do site, uma faixa "HOMOLOGAÇÃO" no rodapé e só dados fictícios.

## Fluxo

```
branch da funcionalidade ──merge──▶ homolog ──(deploy automático)──▶ homolog.redeatps.org
                                                                          │ testar
                                                    aprovado ◀────────────┘
                                                       │
                                               merge em main ──▶ produção (redeatps.org)
```

1. Trabalhe numa branch (`git switch -c ppa`).
2. Para testar: `git switch homolog && git merge ppa && git push`. O workflow
   *Deploy homologação* sobe o código, roda as migrações e faz o teste de fumaça.
3. Teste em homolog.redeatps.org (roteiro abaixo).
4. Aprovado: `git switch main && git merge ppa && git push`. O deploy de produção agora faz
   um `pg_dump` do `atps_db` antes de subir o código (os 10 últimos ficam em
   `~/backups/atps-pre-deploy` no servidor).
5. De tempos em tempos, alinhe a homolog com a main: `git switch homolog && git merge main`.
   Se a homolog ficar bagunçada com testes abandonados, pode recriá-la a partir da main
   (`git switch homolog && git reset --hard main && git push --force`).

## O que é diferente de produção

| | Produção | Homologação |
|---|---|---|
| Endereço | redeatps.org (porta 8512) | homolog.redeatps.org (porta 8523) |
| Banco | `atps_db` | `atps_homolog`, com usuário próprio `atps_homolog` |
| Segredos | secret `ENV_PROD` | secret `ENV_HOMOLOG` (chaves JWT, CPF e cifra **diferentes**) |
| E-mail | todos | só os endereços em `EMAIL_PERMITIDOS`; o resto vai só para o log |
| Tarefas diárias (`atps-tarefas`) | sim | não sobem |
| Acesso | público | senha (secrets `HOMOLOG_USUARIO` / `HOMOLOG_SENHA`) |
| Código no servidor | pasta do runner | `~/atps-homolog/src` (com `.env` e `htpasswd` em `~/atps-homolog`) |

O workflow recusa o deploy se o `ENV_HOMOLOG` não apontar para `atps_homolog` ou não tiver
`AMBIENTE=homolog`.

## Dados

Nada de dados pessoais de produção. A homologação tem:

- **Tabelas de referência** copiadas de produção: unidades do SIORG e o catálogo de temas,
  sem autoria (`deploy/homolog/copiar_referencia.sh`, no servidor).
- **Perfis fictícios** (`backend/semear_homolog.py`): nomes inventados, e-mails
  `pessoaNNN@ficticio.redeatps.org`, CPFs gerados, lotados em unidades reais, com temas, formações e
  favoritos. Todos com a mesma senha. O script só roda com `AMBIENTE=homolog` num banco
  `*homolog*`.

Comandos (no servidor):

```bash
cd ~/atps-homolog/src
bash deploy/homolog/copiar_referencia.sh
C="docker compose -p atps-homolog -f docker-compose.homolog.yml"
HOMOLOG_DIR=~/atps-homolog $C exec -T atps-api python semear_homolog.py --senha 'SENHA' --admin seu@email
HOMOLOG_DIR=~/atps-homolog $C exec -T atps-api python semear_homolog.py --limpar   # apaga os fictícios
```

Para recomeçar do zero: `--limpar`, depois `copiar_referencia.sh` e semear de novo.

Cadastro real na homologação (para testar o fluxo de CPF) usa o Portal da Transparência de
verdade. Prefira testar com o seu CPF e apagar a conta depois.

## Roteiro mínimo de teste

- [ ] Entrar com um perfil fictício (`pessoa001@ficticio.redeatps.org`) e com o admin
- [ ] Busca: por nome, tema, órgão; botão Limpar
- [ ] Perfil: editar lotação, temas, formação; salvar
- [ ] Página de unidade e lista de órgãos
- [ ] Favoritar, ver "Minha rede" e novidades
- [ ] Painel admin: usuários, estatísticas, temas
- [ ] O que a mudança em teste traz de novo
- [ ] Se houve migração: ela rodou no deploy da homologação sem erro

## Configuração (feita uma vez, em 2026-12-04)

- Postgres: usuário e banco `atps_homolog`.
- Cloudflare Tunnel: `homolog.redeatps.org → http://localhost:8523` em
  `/etc/cloudflared/config.yml` + CNAME.
- GitHub: secrets `ENV_HOMOLOG`, `HOMOLOG_USUARIO`, `HOMOLOG_SENHA`.
- O mesmo runner self-hosted de produção roda os dois workflows (um de cada vez).
