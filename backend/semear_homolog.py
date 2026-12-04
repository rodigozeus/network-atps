"""Dados fictícios para a homologação.

Cria perfis inventados (nomes, e-mails @ficticio.redeatps.org, CPFs gerados) lotados em unidades
reais do SIORG, com temas do catálogo, formações e alguns favoritos. Nada vem de pessoas reais.

Só roda com AMBIENTE=homolog e com um banco cujo nome contém "homolog", para não tocar em
produção por engano. Pré-requisito: tabelas unidades_siorg e temas preenchidas
(deploy/homolog/copiar_referencia.sh).

Uso (dentro do container da API de homologação):
    python semear_homolog.py --senha SENHA [--quantidade 80] [--admin EMAIL]
    python semear_homolog.py --limpar          # apaga só os perfis fictícios
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.engine import make_url

from auth import hash_password
from consentimentos import registrar
from cpf_utils import cifrar_cpf, hash_cpf
from database import SessionLocal, settings
from documentos_legais import OBRIGATORIOS
from lotacao_auto import CAMPOS
from lotacao_siorg import caminho
from models import (
    AcaoConsentimento, Analista, Favorito, Formacao, NivelFormacao, Role, Tema, TemaAtuacao, Turma,
    UnidadeSiorg,
)

# Subdomínio da Rede sem servidor de e-mail: nada é entregue. (".invalid" seria o natural, mas a
# validação de e-mail da API recusa domínios reservados.)
DOMINIO = "@ficticio.redeatps.org"

PRENOMES = [
    "Ana", "Beatriz", "Carla", "Daniela", "Eduarda", "Fernanda", "Gabriela", "Helena", "Isabela",
    "Juliana", "Larissa", "Mariana", "Natália", "Paula", "Renata", "Sofia", "Tatiana", "Vanessa",
    "André", "Bruno", "Caio", "Diego", "Eduardo", "Felipe", "Gustavo", "Henrique", "Igor",
    "João", "Leonardo", "Marcelo", "Nelson", "Otávio", "Pedro", "Rafael", "Sérgio", "Tiago",
]
SOBRENOMES = [
    "Almeida", "Barbosa", "Cardoso", "Dias", "Esteves", "Farias", "Gomes", "Holanda", "Lacerda",
    "Machado", "Nogueira", "Oliveira", "Pacheco", "Queiroz", "Ribeiro", "Siqueira", "Teixeira",
    "Vasconcelos", "Xavier", "Zanetti",
]
MINISTERIOS = ["MMULHERES", "MCTI", "MDS", "MGI", "MEC", "MS", "MTE", "MIR", "MMA", "MDHC", "MPO",
               "MF", "MDA", "MPI", "MCID", "MinC"]
CURSOS = [
    ("Ciências Sociais", "Universidade de Brasília"),
    ("Economia", "Universidade Federal de Minas Gerais"),
    ("Políticas Públicas", "Universidade Federal do ABC"),
    ("Administração Pública", "Fundação Getulio Vargas"),
    ("Serviço Social", "Universidade Federal de Pernambuco"),
    ("Direito", "Universidade Federal da Bahia"),
    ("Saúde Coletiva", "Universidade Federal do Rio de Janeiro"),
    ("Estatística", "Universidade de São Paulo"),
]
AJUDA = [
    "Posso ajudar com desenho de indicadores e monitoramento.",
    "Tenho experiência com articulação federativa e pactuação com estados e municípios.",
    "Conheço bem o ciclo orçamentário e o PPA.",
    "Posso ajudar com avaliação de impacto e desenho de pesquisas.",
    "Trabalho com gestão de parcerias e termos de fomento.",
    None, None,
]


def _cpf_ficticio(rng: random.Random) -> str:
    """CPF com dígitos verificadores válidos, gerado ao acaso (não é de ninguém conhecido)."""
    base = [rng.randint(0, 9) for _ in range(9)]
    for tamanho in (9, 10):
        soma = sum(d * p for d, p in zip(base, range(tamanho + 1, 1, -1)))
        resto = (soma * 10) % 11
        base.append(0 if resto == 10 else resto)
    return "".join(map(str, base))


def _conferir_ambiente() -> None:
    banco = make_url(settings.database_url).database or ""
    if settings.ambiente != "homolog" or "homolog" not in banco:
        sys.exit(f"Recusado: AMBIENTE={settings.ambiente!r}, banco={banco!r}. "
                 "Este script só roda na homologação.")


def _unidades_por_ministerio(db) -> dict[str, list[UnidadeSiorg]]:
    orgaos = db.scalars(select(UnidadeSiorg).where(
        UnidadeSiorg.profundidade == 0, UnidadeSiorg.sigla.in_(MINISTERIOS))).all()
    resultado = {}
    for orgao in orgaos:
        unidades = db.scalars(select(UnidadeSiorg).where(
            UnidadeSiorg.orgao_id == orgao.id, UnidadeSiorg.profundidade.between(1, 3))).all()
        if unidades:
            resultado[orgao.sigla] = unidades
    return resultado


def _lotar(db, a: Analista, unidade: UnidadeSiorg) -> None:
    a.lotacao_siorg_id = unidade.id
    for u in caminho(db, unidade.id):
        if u.profundidade in CAMPOS:
            c_nome, c_sigla = CAMPOS[u.profundidade]
            setattr(a, c_nome, u.nome[:200])
            if c_sigla:
                setattr(a, c_sigla, (u.sigla or "")[:30] or None)


def limpar(db) -> int:
    ids = db.scalars(select(Analista.id).where(Analista.email_pessoal.like(f"%{DOMINIO}"))).all()
    for a in db.scalars(select(Analista).where(Analista.id.in_(ids))).all():
        db.query(Favorito).filter((Favorito.analista_id == a.id) | (Favorito.favorito_id == a.id)).delete()
        db.delete(a)
    db.commit()
    return len(ids)


def semear(db, quantidade: int, senha: str, admin: str | None, semente: int) -> None:
    rng = random.Random(semente)
    unidades = _unidades_por_ministerio(db)
    if not unidades:
        sys.exit("Sem unidades do SIORG no banco. Rode antes deploy/homolog/copiar_referencia.sh.")
    temas = db.scalars(select(Tema).where(Tema.revisado.is_(True), Tema.reprovado.is_(False))).all()
    senha_hash = hash_password(senha)
    agora = datetime.now(timezone.utc)

    criados: list[Analista] = []
    usados: set[str] = set()
    for i in range(1, quantidade + 1):
        while True:
            nome = f"{rng.choice(PRENOMES)} {rng.choice(SOBRENOMES)} {rng.choice(SOBRENOMES)}"
            if nome not in usados:
                usados.add(nome)
                break
        cpf = _cpf_ficticio(rng)
        a = Analista(
            nome=nome,
            senha_hash=senha_hash,
            cpf_hash=hash_cpf(cpf),
            cpf_cifrado=cifrar_cpf(cpf),
            cpf_verificado_em=agora,
            vinculo_manual=True,
            email_pessoal=f"pessoa{i:03d}{DOMINIO}",
            email_institucional=f"pessoa{i:03d}.inst{DOMINIO}",
            visibilidade_email_pessoal=rng.random() < 0.3,
            turma=rng.choice(list(Turma)),
            cargo_fce=rng.choice([None, None, "FCE 1.10", "FCE 1.13", "FCE 2.10"]),
            pode_ajudar=rng.choice(AJUDA),
        )
        _lotar(db, a, rng.choice(unidades[rng.choice(list(unidades))]))
        curso, instituicao = rng.choice(CURSOS)
        a.formacoes.append(Formacao(nivel=NivelFormacao.graduacao, curso=curso, instituicao=instituicao))
        if rng.random() < 0.6:
            pos_curso, pos_inst = rng.choice(CURSOS)
            a.formacoes.append(Formacao(nivel=rng.choice([NivelFormacao.mestrado, NivelFormacao.doutorado]),
                                        curso=pos_curso, instituicao=pos_inst))
        for t in rng.sample(temas, k=min(len(temas), rng.randint(1, 4))):
            a.temas.append(TemaAtuacao(tema=t.nome, tema_id=t.id, em_exercicio_atual=rng.random() < 0.8))
        for tipo in OBRIGATORIOS:
            registrar(a, tipo, AcaoConsentimento.aceito, com_documento=True)
        db.add(a)
        criados.append(a)

    if admin:
        cpf = _cpf_ficticio(rng)
        a = Analista(nome="Administração da Homologação", senha_hash=senha_hash, role=Role.admin,
                     cpf_hash=hash_cpf(cpf), cpf_cifrado=cifrar_cpf(cpf), cpf_verificado_em=agora,
                     vinculo_manual=True, email_pessoal=admin.strip().lower(), perfil_oculto=True)
        for tipo in OBRIGATORIOS:
            registrar(a, tipo, AcaoConsentimento.aceito, com_documento=True)
        db.add(a)
    db.flush()

    for a in criados:
        for b in rng.sample(criados, k=rng.randint(0, 4)):
            if b.id != a.id:
                db.add(Favorito(analista_id=a.id, favorito_id=b.id))
    db.commit()
    print(f"{len(criados)} perfis fictícios criados" + (f"; admin {admin}" if admin else "") + ".")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--senha", help="senha de todos os perfis fictícios (e do admin)")
    p.add_argument("--quantidade", type=int, default=80)
    p.add_argument("--admin", help="e-mail de uma conta admin para testar o painel")
    p.add_argument("--semente", type=int, default=2026)
    p.add_argument("--limpar", action="store_true", help="apaga os perfis fictícios e sai")
    args = p.parse_args()

    _conferir_ambiente()
    with SessionLocal() as db:
        if args.limpar:
            print(f"{limpar(db)} perfis fictícios apagados.")
            return
        if not args.senha:
            sys.exit("Informe --senha.")
        if args.admin and db.scalar(select(Analista.id).where(Analista.email_pessoal == args.admin.strip().lower())):
            sys.exit(f"Já existe conta com {args.admin}. Rode --limpar antes ou use outro e-mail.")
        if db.scalar(select(Analista.id).where(Analista.email_pessoal.like(f"%{DOMINIO}")).limit(1)):
            sys.exit("Já há perfis fictícios. Rode --limpar antes de semear de novo.")
        semear(db, args.quantidade, args.senha, args.admin, args.semente)


if __name__ == "__main__":
    main()
