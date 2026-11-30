import json
from datetime import datetime
from urllib.parse import urlparse
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator
from cpf_utils import cpf_valido
from models import AcaoConsentimento, NivelFormacao, Role, Turma


SENHA_MIN_CARACTERES = 8
SENHA_MAX_BYTES = 72  # limite do bcrypt: bytes além disso são ignorados


def validar_senha(v: str) -> str:
    if len(v) < SENHA_MIN_CARACTERES:
        raise ValueError(f"A senha deve ter pelo menos {SENHA_MIN_CARACTERES} caracteres")
    if len(v.encode()) > SENHA_MAX_BYTES:
        raise ValueError("A senha é longa demais (máximo de 72 bytes)")
    return v


def validar_portal_url(v: str | None) -> str | None:
    """Só aceita links https de domínios do governo (*.gov.br)."""
    if v is None or v.strip() == "":
        return None
    v = v.strip()
    url = urlparse(v)
    host = (url.hostname or "").lower()
    if url.scheme != "https" or not (host == "gov.br" or host.endswith(".gov.br")):
        raise ValueError("O link deve começar com https:// e ser de um site .gov.br (ex.: SouGov)")
    return v


def _validar_link(v: str | None, esquemas: set[str], dominio: str, mensagem: str) -> str | None:
    if v is None or v.strip() == "":
        return None
    v = v.strip()
    url = urlparse(v)
    host = (url.hostname or "").lower()
    if url.scheme not in esquemas or not (host == dominio or host.endswith(f".{dominio}")):
        raise ValueError(mensagem)
    return v


def validar_linkedin_url(v: str | None) -> str | None:
    """Só aceita links https de linkedin.com."""
    return _validar_link(v, {"https"}, "linkedin.com",
                         "O link do LinkedIn deve começar com https://www.linkedin.com/")


def validar_lattes_url(v: str | None) -> str | None:
    """Só aceita links de lattes.cnpq.br; http:// é convertido para https://."""
    v = _validar_link(v, {"http", "https"}, "lattes.cnpq.br",
                      "O link do Currículo Lattes deve ser de lattes.cnpq.br")
    if v and v.lower().startswith("http://"):
        v = "https://" + v[len("http://"):]
    return v


# --- Formação ---

class FormacaoBase(BaseModel):
    nivel: NivelFormacao
    curso: str
    instituicao: str

class FormacaoOut(FormacaoBase):
    id: int
    model_config = {"from_attributes": True}


# --- Tema de Atuação ---

class TemaBase(BaseModel):
    tema: str
    em_exercicio_atual: bool = True

class TemaOut(TemaBase):
    id: int
    tema_id: int | None = None
    tipo: str = "area"  # area (Áreas de política) | ferramenta (Ferramentas e métodos)
    model_config = {"from_attributes": True}


class TemaCreate(BaseModel):
    """Escolher um tema do catálogo (tema_id) ou digitar um nome. Nome que ainda não existe no
    catálogo só vira tema novo com confirmar_novo=True (antes disso, 409 com os parecidos)."""
    tema_id: int | None = None
    tema: str | None = Field(None, max_length=120)
    tipo: Literal["area", "ferramenta"] = "area"
    em_exercicio_atual: bool = True
    confirmar_novo: bool = False


class TemaSugestaoOut(BaseModel):
    id: int
    nome: str
    tipo: str
    total: int
    apelido: str | None = None  # quando casou por apelido/sigla, qual foi


# --- Analista ---

class AnalistaBase(BaseModel):
    nome: str
    email_pessoal: EmailStr
    telefone_institucional: str | None = None

class AnalistaCreate(AnalistaBase):
    senha: str
    cpf: str
    aceite_termos: bool
    aceite_consulta_cpf: bool
    # Versões dos documentos exibidas ao usuário, por tipo — precisam ser as vigentes.
    versoes: dict[str, int]

    @field_validator("senha")
    @classmethod
    def _valida_senha(cls, v: str) -> str:
        return validar_senha(v)

    @field_validator("cpf")
    @classmethod
    def _valida_cpf(cls, v: str) -> str:
        if not cpf_valido(v):
            raise ValueError("CPF inválido")
        return v

    @field_validator("aceite_termos")
    @classmethod
    def _valida_aceite(cls, v: bool) -> bool:
        if not v:
            raise ValueError(
                "É necessário concordar com o Termo de Consentimento (LGPD) para se cadastrar"
            )
        return v

    @field_validator("aceite_consulta_cpf")
    @classmethod
    def _valida_consulta_cpf(cls, v: bool) -> bool:
        if not v:
            raise ValueError("É necessário autorizar a consulta do CPF para se cadastrar")
        return v


class RegularizarIn(BaseModel):
    """Atualização cadastral exigida no login (CPF e/ou reaceite dos termos)."""
    cpf: str | None = None
    aceite_termos: bool = False
    aceite_consulta_cpf: bool = False
    versoes: dict[str, int] = {}

    @field_validator("cpf")
    @classmethod
    def _valida_cpf(cls, v: str | None) -> str | None:
        if v is not None and not cpf_valido(v):
            raise ValueError("CPF inválido")
        return v

class AnalistaUpdate(BaseModel):
    """Todos os campos opcionais — PUT /perfil/me atualiza só o que vier."""
    nome: str | None = None
    email_pessoal: EmailStr | None = None
    email_institucional: EmailStr | None = None
    telefone_institucional: str | None = None
    celular: str | None = None
    visibilidade_email_pessoal: bool | None = None
    visibilidade_celular: bool | None = None
    perfil_oculto: bool | None = None
    ministerio: str | None = None
    ministerio_sigla: str | None = None
    secretaria: str | None = None
    secretaria_sigla: str | None = None
    departamento: str | None = None
    departamento_sigla: str | None = None
    coordenacao_geral: str | None = None
    coordenacao: str | None = None
    cargo_fce: str | None = None
    portal_url: str | None = None
    linkedin_url: str | None = None
    lattes_url: str | None = None
    turma: Turma | None = None
    pode_ajudar: str | None = None

    @field_validator("pode_ajudar")
    @classmethod
    def _valida_pode_ajudar(cls, v: str | None) -> str | None:
        return validar_pode_ajudar(v)

    @field_validator("portal_url")
    @classmethod
    def _valida_portal_url(cls, v: str | None) -> str | None:
        return validar_portal_url(v)

    @field_validator("linkedin_url")
    @classmethod
    def _valida_linkedin_url(cls, v: str | None) -> str | None:
        return validar_linkedin_url(v)

    @field_validator("lattes_url")
    @classmethod
    def _valida_lattes_url(cls, v: str | None) -> str | None:
        return validar_lattes_url(v)

PODE_AJUDAR_MAXIMO = 600


def validar_pode_ajudar(v: str | None) -> str | None:
    if v is None:
        return None
    v = "\n".join(linha.rstrip() for linha in v.strip().splitlines())
    if len(v) > PODE_AJUDAR_MAXIMO:
        raise ValueError(f"Use no máximo {PODE_AJUDAR_MAXIMO} caracteres.")
    return v or None


class AnalistaPerfil(BaseModel):
    email_institucional: str | None = None
    celular: str | None = None
    visibilidade_email_pessoal: bool = False
    visibilidade_celular: bool = False
    ministerio: str | None = None
    ministerio_sigla: str | None = None
    secretaria: str | None = None
    secretaria_sigla: str | None = None
    departamento: str | None = None
    departamento_sigla: str | None = None
    coordenacao_geral: str | None = None
    coordenacao: str | None = None
    cargo_fce: str | None = None
    portal_url: str | None = None
    linkedin_url: str | None = None
    lattes_url: str | None = None
    turma: Turma | None = None
    pode_ajudar: str | None = None

class AnalistaOut(AnalistaBase, AnalistaPerfil):
    id: int
    role: Role
    ativo: bool
    pendente_revisao: bool = False
    perfil_oculto: bool = False
    pendencias: list[str] = []
    motivo_pendencia: str | None = None
    vinculo_suspenso_em: datetime | None = None
    vinculo_exclusao_em: datetime | None = None
    foto_path: str | None = None
    # "portal": lotação preenchida automaticamente, ainda não alterada pelo titular
    lotacao_origem: str | None = None
    cargo_origem: str | None = None
    turma_origem: str | None = None
    lotacao_siorg_id: int | None = None
    # Mudança vista no Portal aguardando o titular: {"lotacao": {...}, "cargo": "..."}
    sugestao_atualizacao: dict | None = None
    criado_em: datetime
    atualizado_em: datetime
    formacoes: list[FormacaoOut] = []
    temas: list[TemaOut] = []
    model_config = {"from_attributes": True}

    @field_validator("sugestao_atualizacao", mode="before")
    @classmethod
    def _le_sugestao(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except ValueError:
                return None
        return v


class SugestaoIn(BaseModel):
    aceitar: bool


class AnalistaPublico(BaseModel):
    """Campos exibidos para outros analistas — respeita visibilidade."""
    id: int
    nome: str
    email_pessoal: str | None = None
    email_institucional: str | None = None
    telefone_institucional: str | None = None
    celular: str | None = None
    ministerio: str | None = None
    ministerio_sigla: str | None = None
    secretaria: str | None = None
    secretaria_sigla: str | None = None
    departamento: str | None = None
    departamento_sigla: str | None = None
    coordenacao_geral: str | None = None
    coordenacao: str | None = None
    cargo_fce: str | None = None
    portal_url: str | None = None
    linkedin_url: str | None = None
    lattes_url: str | None = None
    turma: Turma | None = None
    pode_ajudar: str | None = None
    foto_path: str | None = None
    formacoes: list[FormacaoOut] = []
    temas: list[TemaOut] = []
    # códigos SIORG da lotação, do órgão à unidade (só em GET /analistas/{id})
    lotacao_ids: list[int] = []
    model_config = {"from_attributes": True}


# --- Busca ---

class LotacaoOut(BaseModel):
    nome: str
    sigla: str | None
    total: int


class TemaCatalogoOut(BaseModel):
    tema: str
    total: int
    tipo: str = "area"


# --- Curadoria de temas (admin) ---

class TemaAdminOut(BaseModel):
    id: int
    nome: str
    tipo: str
    apelidos: list[str]
    revisado: bool
    reprovado: bool = False
    total: int
    criado_em: datetime | None = None
    criado_por: str | None = None


class TemaParOut(BaseModel):
    a: TemaAdminOut
    b: TemaAdminOut
    similaridade: float


class TemasAdminOut(BaseModel):
    temas: list[TemaAdminOut]
    pares: list[TemaParOut]


class TemaAdminIn(BaseModel):
    nome: str = Field(..., min_length=2, max_length=120)
    tipo: Literal["area", "ferramenta"] = "area"
    apelidos: list[str] = []


class TemaAdminUpdate(BaseModel):
    nome: str | None = Field(None, min_length=2, max_length=120)
    tipo: Literal["area", "ferramenta"] | None = None
    apelidos: list[str] | None = None
    revisado: bool | None = None
    reprovado: bool | None = None  # só para desfazer (False); reprovar é POST .../reprovar


class TemaReprovarIn(BaseModel):
    substituto_id: int | None = None  # quem tinha o tema passa a ter este; sem ele, o tema só sai dos perfis


class TemaJuntarIn(BaseModel):
    destino_id: int


class LotacaoComumOut(BaseModel):
    nivel: str  # ministerio | secretaria | departamento | coordenacao_geral | coordenacao
    nome: str


class ProximoOut(BaseModel):
    analista: AnalistaPublico
    temas_comuns: list[str]
    lotacao_comum: LotacaoComumOut | None


class EventoPerfilOut(BaseModel):
    tipo: str
    descricao: str
    criado_em: datetime
    model_config = {"from_attributes": True}


class NovidadesOut(BaseModel):
    analista_id: int
    eventos: list[EventoPerfilOut]


class BuscaResponse(BaseModel):
    items: list[AnalistaPublico]
    total: int
    page: int
    page_size: int
    pages: int
    # True quando nada correspondeu às palavras e os resultados são por semelhança
    aproximado: bool = False


# --- Admin ---

class AnalistaAdminOut(BaseModel):
    id: int
    nome: str
    email_pessoal: str
    email_institucional: str | None = None
    telefone_institucional: str | None = None
    celular: str | None = None
    ministerio: str | None = None
    ministerio_sigla: str | None = None
    secretaria: str | None = None
    secretaria_sigla: str | None = None
    departamento: str | None = None
    departamento_sigla: str | None = None
    coordenacao_geral: str | None = None
    coordenacao: str | None = None
    cargo_fce: str | None = None
    portal_url: str | None = None
    linkedin_url: str | None = None
    lattes_url: str | None = None
    turma: Turma | None = None
    foto_path: str | None = None
    role: Role
    ativo: bool
    pendente_revisao: bool = False
    motivo_pendencia: str | None = None
    nome_portal: str | None = None
    perfil_oculto: bool = False
    cpf_verificado_em: datetime | None = None
    vinculo_manual: bool = False
    vinculo_suspenso_em: datetime | None = None
    vinculo_exclusao_em: datetime | None = None
    criado_em: datetime
    atualizado_em: datetime
    formacoes: list[FormacaoOut] = []
    temas: list[TemaOut] = []
    model_config = {"from_attributes": True}


class AnalistaAdminUpdate(BaseModel):
    nome: str | None = None
    email_pessoal: EmailStr | None = None
    email_institucional: EmailStr | None = None
    telefone_institucional: str | None = None
    celular: str | None = None
    ministerio: str | None = None
    ministerio_sigla: str | None = None
    secretaria: str | None = None
    secretaria_sigla: str | None = None
    departamento: str | None = None
    departamento_sigla: str | None = None
    coordenacao_geral: str | None = None
    coordenacao: str | None = None
    cargo_fce: str | None = None
    portal_url: str | None = None
    linkedin_url: str | None = None
    lattes_url: str | None = None
    turma: Turma | None = None
    role: Role | None = None
    ativo: bool | None = None

    @field_validator("portal_url")
    @classmethod
    def _valida_portal_url(cls, v: str | None) -> str | None:
        return validar_portal_url(v)

    @field_validator("linkedin_url")
    @classmethod
    def _valida_linkedin_url(cls, v: str | None) -> str | None:
        return validar_linkedin_url(v)

    @field_validator("lattes_url")
    @classmethod
    def _valida_lattes_url(cls, v: str | None) -> str | None:
        return validar_lattes_url(v)


class PaginatedAdminUsers(BaseModel):
    items: list[AnalistaAdminOut]
    total: int
    page: int
    page_size: int
    pages: int


class MotivoPendencia(BaseModel):
    motivo: str
    total: int


class PendenciasAdminOut(BaseModel):
    revisao: int  # cadastros esperando aprovação manual
    revisao_motivos: list[MotivoPendencia]
    vinculo: int  # vínculo suspenso ou alerta da reverificação
    conflitos: int  # conflitos de CPF não resolvidos
    temas: int  # temas novos esperando revisão da curadoria
    bloqueadas: int  # contas com login bloqueado agora por tentativas erradas


class ConflitoCadastroOut(BaseModel):
    id: int
    analista_id: int
    analista_nome: str
    analista_email: str
    nome_informado: str
    email_informado: str
    resolvido: bool
    criado_em: datetime


# --- Documentos legais e consentimentos ---

class DocumentoOut(BaseModel):
    tipo: str
    versao: int
    vigente_desde: str
    titulo: str
    texto: str
    hash: str


class ConsentimentoOut(BaseModel):
    tipo: str
    acao: AcaoConsentimento
    documento_versao: int | None = None
    criado_em: datetime
    model_config = {"from_attributes": True}


# --- Auth ---

class RegistroOut(BaseModel):
    """Resposta do cadastro. Não devolve o perfil, para que um CPF já cadastrado
    produza a mesma resposta de um cadastro pendente."""
    ativo: bool
    motivo: str | None = None

class LoginIn(BaseModel):
    email: EmailStr
    senha: str

class EsqueciSenhaIn(BaseModel):
    email: EmailStr

class RedefinirSenhaIn(BaseModel):
    token: str
    senha: str

    @field_validator("senha")
    @classmethod
    def _valida_senha(cls, v: str) -> str:
        return validar_senha(v)

class ExcluirContaIn(BaseModel):
    senha: str


# --- Painel de cobertura e números públicos ---

class CoberturaOrgao(BaseModel):
    orgao_id: int
    nome: str
    sigla: str | None
    universo: int  # ATPS ativos em exercício no órgão (cópia local da base do Portal)
    rede: int  # contas ativas na Rede


class CoberturaOut(BaseModel):
    referencia: str | None  # AAAAMM da cópia local
    total_universo: int
    total_rede: int
    orgaos: list[CoberturaOrgao]
    sem_orgao_universo: int
    sem_orgao_rede: int


# --- Páginas de unidade ---

class UnidadeEncontrada(BaseModel):
    id: int
    nome: str
    sigla: str | None
    caminho: list[str]  # siglas do órgão até o nível acima
    membros: int  # pessoas da Rede na unidade e abaixo dela
    motivo: str  # nome | pessoas | competencia
    trecho: str | None  # item da competência, quando o motivo é ela
    pessoas_que_fazem: int  # lotados ali com o termo nos temas ou no "Em que posso ajudar"


class BuscaUnidadesOut(BaseModel):
    total: int
    itens: list[UnidadeEncontrada]


class OrgaoResumoOut(BaseModel):
    id: int
    nome: str
    sigla: str | None
    membros: int


class UnidadeRef(BaseModel):
    id: int
    nome: str
    sigla: str | None


class OpcaoUnidade(BaseModel):
    id: int
    nome: str
    sigla: str | None
    membros: int  # pessoas visíveis na unidade e abaixo dela


class NivelFiltroUnidade(BaseModel):
    pai: UnidadeRef | None  # unidade escolhida no nível de cima (None no nível dos órgãos)
    escolhida: int | None
    opcoes: list[OpcaoUnidade]


class FiltroUnidadesOut(BaseModel):
    unidade: int | None  # a escolhida mais funda (a que filtra a busca)
    niveis: list[NivelFiltroUnidade]


class SubunidadeOut(UnidadeRef):
    membros: int


class ContatoUnidade(BaseModel):
    telefones: list[str] = []
    emails: list[str] = []
    sites: list[str] = []


class UnidadeOut(BaseModel):
    id: int
    nome: str
    sigla: str | None
    profundidade: int
    nivel: str  # ministerio | secretaria | departamento | coordenacao_geral | coordenacao
    caminho: list[UnidadeRef]  # do órgão até o nível acima
    subunidades: list[SubunidadeOut]
    competencia: str | None
    contato: ContatoUnidade | None
    endereco: str | None
    membros_aqui: int
    membros_total: int  # na unidade e nas de baixo
    membros: list[AnalistaPublico]
    temas: list[TemaCatalogoOut]


# --- Novidades da rede ---

class NovidadesRedeOut(BaseModel):
    unidade: str | None  # onde "chegou gente nova" é contado: secretaria ou ministério
    chegaram_unidade: list[AnalistaPublico]
    turma: str | None
    chegaram_turma: list[AnalistaPublico]


# --- Página "Minha rede" ---

class PessoaOrbita(BaseModel):
    analista: AnalistaPublico
    temas_comuns: list[str]
    favorito: bool
    recente: bool  # entrou na Rede nos últimos 30 dias


class AnelOut(BaseModel):
    chave: str  # coordenacao | coordenacao_geral | departamento | secretaria | ministerio | temas | favoritos
    titulo: str
    unidade: str | None  # nome da sua unidade naquele nível (anéis de lotação)
    total: int
    pessoas: list[PessoaOrbita]


class MinhaRedePaginaOut(BaseModel):
    eu: AnalistaPublico
    aneis: list[AnelOut]
    recentes: list[AnalistaPublico]


class AcessoOut(BaseModel):
    id: int
    quando: datetime | None
    tipo: str  # rede | sobre
    analista_id: int | None = None
    nome: str | None = None
    orgao: str | None = None
    excluida: bool = False  # acesso de uma conta que já foi excluída


class AcessosOut(BaseModel):
    total: int
    itens: list[AcessoOut]
