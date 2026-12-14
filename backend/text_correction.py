"""Motor local de correção de texto em pt-BR (sem rede, determinístico).

Usado como fallback honesto quando não há chave de LLM configurada
(ver llm_provider.py): as sugestões vêm de regras e de um dicionário
ortográfico/clínico, nunca de um modelo simulado.

Contrato: ``suggest_corrections(text, mode)`` recebe texto PURO e devolve
sugestões com offsets (start/end) sobre esse mesmo texto, ordenadas e sem
sobreposição. Cada sugestão: {id, start, end, original, suggestion,
category, reason}. O id é determinístico (hash de start+original+suggestion).

Modos:
- ``ortografia``: espaçamento, pontuação, capitalização, grafia/acentuação
  (dicionário), palavras repetidas e erros gramaticais seguros (crase etc.).
  NÃO reformula frases.
- ``reescrita``: tudo do modo ortografia + melhorias de redação (redundâncias,
  informal -> formal clínico, construções prolixas), categoria ``reescrita``.

Nunca altera números nem nomes próprios: o dicionário só casa tokens
alfabéticos exatos conhecidos como grafia errada, e nenhuma regra mexe em
dígitos. Formas ambíguas (ex.: "esta"/"está", "diagnostico" verbo/substantivo,
"analise" verbo/substantivo) ficam de fora de propósito.
"""
import hashlib
import re
from typing import Dict, List, Tuple

# ---------------------------------------------------------------------------
# Dicionário ortográfico: grafia errada (minúsculas) -> forma correta.
# Inclui vocabulário clínico de fonoaudiologia e acentuação geral.
# ---------------------------------------------------------------------------
_DICTIONARY: Dict[str, str] = {
    # --- vocabulário clínico / fonoaudiologia ---
    "fono-audiologia": "fonoaudiologia",
    "fono-audiologa": "fonoaudióloga",
    "fonoaudiologa": "fonoaudióloga",
    "fonoaudiologo": "fonoaudiólogo",
    "fonoaudiologas": "fonoaudiólogas",
    "fonoaudiologos": "fonoaudiólogos",
    "sessao": "sessão", "sessoes": "sessões",
    "avaliacao": "avaliação", "avaliacoes": "avaliações",
    "reavaliacao": "reavaliação", "reavaliacoes": "reavaliações",
    "coaptacao": "coaptação", "degluticao": "deglutição",
    "fonacao": "fonação", "respiracao": "respiração",
    "mastigacao": "mastigação", "articulacao": "articulação",
    "linguajen": "linguagem", "fluencia": "fluência",
    "prosodia": "prosódia", "entonacao": "entonação",
    "ressonancia": "ressonância", "velofaringeo": "velofaríngeo",
    "emissoes": "emissões", "emissao": "emissão",
    "otoacusticas": "otoacústicas", "otoacustica": "otoacústica",
    "protese": "prótese", "proteses": "próteses",
    "estomatognatico": "estomatognático",
    "oclusao": "oclusão", "aspiracao": "aspiração",
    "penetracao": "penetração", "residuo": "resíduo", "residuos": "resíduos",
    "consistencia": "consistência", "canula": "cânula",
    "ventilacao": "ventilação", "oxigenacao": "oxigenação",
    "saturacao": "saturação", "desnutricao": "desnutrição",
    "hidratacao": "hidratação", "alimentacao": "alimentação",
    "amamentacao": "amamentação", "succao": "sucção",
    "apnéia": "apneia", "vocabulario": "vocabulário",
    "repertorio": "repertório", "silaba": "sílaba", "silabas": "sílabas",
    "compreensao": "compreensão", "expressao": "expressão",
    "producao": "produção", "percepcao": "percepção",
    "discriminacao": "discriminação", "tactil": "tátil",
    "propriocepcao": "propriocepção", "psicologico": "psicológico",
    "psicologica": "psicológica", "neurologico": "neurológico",
    "neurologica": "neurológica", "fisiologico": "fisiológico",
    "anatomico": "anatômico", "terapeutico": "terapêutico",
    "terapeutica": "terapêutica", "diagnosticos": "diagnósticos",
    "prognostico": "prognóstico", "sintomatico": "sintomático",
    "assintomatico": "assintomático", "cronico": "crônico",
    "cronica": "crônica", "estimulacao": "estimulação",
    "reabilitacao": "reabilitação", "habilitacao": "habilitação",
    "prevencao": "prevenção", "intervencao": "intervenção",
    "evolucao": "evolução", "comunicacao": "comunicação",
    "interacao": "interação", "socializacao": "socialização",
    "cognicao": "cognição", "atencao": "atenção", "memoria": "memória",
    "audicao": "audição", "visao": "visão", "coordenacao": "coordenação",
    "equilibrio": "equilíbrio", "tonus": "tônus", "forca": "força",
    "pressao": "pressão", "funcao": "função", "funcoes": "funções",
    "condicao": "condição", "condicoes": "condições",
    "situacao": "situação", "informacao": "informação",
    "informacoes": "informações", "observacao": "observação",
    "observacoes": "observações", "alteracao": "alteração",
    "alteracoes": "alterações", "adequacao": "adequação",
    "adaptacao": "adaptação", "introducao": "introdução",
    "conclusao": "conclusão", "discussao": "discussão",
    "decisao": "decisão", "revisao": "revisão", "supervisao": "supervisão",
    "orientacao": "orientação", "orientacoes": "orientações",
    "recomendacao": "recomendação", "solicitacao": "solicitação",
    "autorizacao": "autorização", "internacao": "internação",
    "hospitalizacao": "hospitalização", "medicacao": "medicação",
    "gestacao": "gestação", "maturacao": "maturação",
    "remarcacao": "remarcação", "adesao": "adesão",
    "manutencao": "manutenção", "intencao": "intenção",
    "obtencao": "obtenção", "contencao": "contenção",
    "admissao": "admissão", "permissao": "permissão",
    "transmissao": "transmissão", "excessao": "exceção",
    "excessoes": "exceções", "discucao": "discussão",
    "frequencia": "frequência", "frequüência": "frequência",
    "sequencia": "sequência", "consequencia": "consequência",
    "conseqüência": "consequência", "experiencia": "experiência",
    "importancia": "importância", "distancia": "distância",
    "infancia": "infância", "adolescencia": "adolescência",
    "ausencia": "ausência", "presenca": "presença",
    "diferenca": "diferença", "doenca": "doença", "mudanca": "mudança",
    "seguranca": "segurança", "confianca": "confiança",
    "lembranca": "lembrança", "competencia": "competência",
    "competencias": "competências", "independencia": "independência",
    "dependencia": "dependência", "sonolencia": "sonolência",
    "insonia": "insônia", "demencia": "demência",
    "sindrome": "síndrome", "disturbio": "distúrbio", "deficit": "déficit",
    "psicologa": "psicóloga", "psicologo": "psicólogo",
    "alzheimer": "Alzheimer", "parkinson": "Parkinson",
    "lingua": "língua", "labio": "lábio", "labios": "lábios",
    "uvula": "úvula", "amigdala": "amígdala", "amigdalas": "amígdalas",
    "mandibula": "mandíbula", "cerebro": "cérebro",
    "musculo": "músculo", "musculos": "músculos", "cranio": "crânio",
    "torax": "tórax", "abdomen": "abdômen", "glandula": "glândula",
    "orgao": "órgão", "orgaos": "órgãos", "carater": "caráter",
    # --- acentuação / grafia geral ---
    "tambem": "também", "nao": "não", "sao": "são", "entao": "então",
    "atraves": "através", "atravez": "através", "apos": "após",
    "ate": "até", "ja": "já", "so": "só", "voce": "você", "voces": "vocês",
    "familia": "família", "crianca": "criança", "criancas": "crianças",
    "mae": "mãe", "maes": "mães", "irmao": "irmão", "irmaos": "irmãos",
    "saude": "saúde", "clinica": "clínica", "clinico": "clínico",
    "medico": "médico", "medica": "médica", "exercicio": "exercício",
    "exercicios": "exercícios", "relatorio": "relatório",
    "relatorios": "relatórios", "historico": "histórico",
    "analises": "análises", "praticas": "práticas",
    "manha": "manhã", "amanha": "amanhã", "mes": "mês",
    "numero": "número", "pagina": "página", "area": "área", "areas": "áreas",
    "serie": "série", "nivel": "nível", "niveis": "níveis",
    "possivel": "possível", "dificil": "difícil", "facil": "fácil",
    "util": "útil", "responsavel": "responsável",
    "responsaveis": "responsáveis", "provavel": "provável",
    "estavel": "estável", "variavel": "variável",
    "otimo": "ótimo", "pessimo": "péssimo", "maximo": "máximo",
    "minimo": "mínimo", "proximo": "próximo", "proxima": "próxima",
    "ultimo": "último", "ultima": "última", "unico": "único",
    "unica": "única", "publico": "público", "tecnico": "técnico",
    "tecnica": "técnica", "metodo": "método", "metodos": "métodos",
    "necessario": "necessário", "necessaria": "necessária",
    "contrario": "contrário", "diario": "diário", "proprio": "próprio",
    "propria": "própria", "varios": "vários", "varias": "várias",
    "alem": "além", "porem": "porém", "estao": "estão",
    "comeco": "começo", "habito": "hábito", "habitos": "hábitos",
    "convenio": "convênio", "preco": "preço", "remedio": "remédio",
    "beneficio": "benefício", "privilegio": "privilégio",
    "previlegio": "privilégio", "anciedade": "ansiedade",
    "exelente": "excelente", "seje": "seja", "esteje": "esteja",
    "menas": "menos", "houveram": "houve",
    "idéia": "ideia", "vôo": "voo", "assembléia": "assembleia",
    "platéia": "plateia", "estréia": "estreia", "jibóia": "jiboia",
    "paranóia": "paranoia", "bóia": "boia", "geléia": "geleia",
    "lingüística": "linguística", "tranqüilo": "tranquilo",
    "agüentar": "aguentar", "auto-estima": "autoestima",
    "auto-imagem": "autoimagem", "infra-estrutura": "infraestrutura",
    "contra-indicação": "contraindicação",
    # --- palavras juntas / trocas comuns ---
    "concerteza": "com certeza", "derrepente": "de repente",
    "derepente": "de repente", "apartir": "a partir",
    "emcima": "em cima", "porisso": "por isso", "oque": "o que",
}

# Frases gramaticais seguras (ortografia): (regex, substituição, motivo).
# Substituição pode usar grupos \1 etc.
_GRAMMAR_PATTERNS: List[Tuple[str, str, str]] = [
    (r"\bà partir de\b", "a partir de",
     "Crase indevida: usa-se 'a partir de', sem crase."),
    (r"\ba medida que\b", "à medida que",
     "Crase obrigatória na locução 'à medida que'."),
    (r"(?m)^as vezes\b", "às vezes",
     "Crase na locução adverbial 'às vezes'."),
    (r"\bas vezes,", "às vezes,",
     "Crase na locução adverbial 'às vezes'."),
    (r"\ba muito tempo\b", "há muito tempo",
     "Tempo decorrido pede o verbo haver: 'há muito tempo'."),
    (r"\ba bastante tempo\b", "há bastante tempo",
     "Tempo decorrido pede o verbo haver: 'há bastante tempo'."),
    (r"\b(faz|fazia) a (\d+) (meses|anos|dias|semanas|horas)\b",
     r"\1 \2 \3",
     "Tempo decorrido: 'faz 3 meses' ou 'há 3 meses', sem a preposição 'a'."),
    (r"(?<!daqui )\ba (\d+) (meses|anos|dias|semanas|horas)\b",
     r"há \1 \2",
     "Tempo decorrido pede o verbo haver (há), não a preposição 'a'."),
    (r"\bfazem (\d+) (anos|meses|dias)\b", r"faz \1 \2",
     "Verbo fazer indicando tempo decorrido é impessoal: 'faz'."),
    (r"\bentre eu e\b", "entre mim e",
     "Após preposição usa-se 'mim': 'entre mim e...'."),
    (r"\bnós foi\b", "nós fomos", "Concordância verbal: 'nós fomos'."),
    (r"\bnós está\b", "nós estamos", "Concordância verbal: 'nós estamos'."),
    (r"\beles foi\b", "eles foram", "Concordância verbal: 'eles foram'."),
    (r"\belas foi\b", "elas foram", "Concordância verbal: 'elas foram'."),
    (r"\ba gente foram\b", "a gente foi",
     "Concordância verbal: 'a gente foi' (verbo na 3ª pessoa do singular)."),
    (r"\ba gente estamos\b", "a gente está",
     "Concordância verbal: 'a gente está' (verbo na 3ª pessoa do singular)."),
]

# Reformulações (somente modo reescrita): redundâncias, informal -> formal
# clínico e construções prolixas. Nenhuma altera números, nomes ou sentido
# clínico; quando a troca exigiria concordância nova, o padrão inclui o verbo.
_REWRITE_PATTERNS: List[Tuple[str, str, str]] = [
    # redundâncias
    (r"\bsubir para cima\b", "subir", "Redundância: 'subir' já indica direção."),
    (r"\bdescer para baixo\b", "descer", "Redundância: 'descer' já indica direção."),
    (r"\bentrar para dentro\b", "entrar", "Redundância: 'entrar' já indica direção."),
    (r"\bsair para fora\b", "sair", "Redundância: 'sair' já indica direção."),
    (r"\bvoltar para trás\b", "voltar", "Redundância: 'voltar' já indica retorno."),
    (r"\bvoltar de volta\b", "voltar", "Redundância: 'voltar' já indica retorno."),
    (r"\bretornar de volta\b", "retornar", "Redundância: 'retornar' já indica retorno."),
    (r"\brepetir de novo\b", "repetir", "Redundância: 'repetir' já indica repetição."),
    (r"\brepetir novamente\b", "repetir", "Redundância: 'repetir' já indica repetição."),
    (r"\bhá (\d+) anos atrás\b", r"há \1 anos",
     "Redundância: 'há' já indica tempo passado."),
    (r"\belo de ligação\b", "elo", "Redundância: 'elo' já é ligação."),
    (r"\bsurpresa inesperada\b", "surpresa", "Redundância: surpresa é inesperada por definição."),
    (r"\bcerteza absoluta\b", "certeza", "Redundância: 'certeza' dispensa o reforço."),
    (r"\bconviver junto\b", "conviver", "Redundância: 'conviver' já indica companhia."),
    (r"\bplanejar antecipadamente\b", "planejar", "Redundância: planejar é antecipar."),
    (r"\bprever antecipadamente\b", "prever", "Redundância: prever é antecipar."),
    (r"\bcontinuar permanecendo\b", "permanecer", "Redundância: 'permanecer' já indica continuidade."),
    (r"\banexar junto\b", "anexar", "Redundância: 'anexar' já indica juntar."),
    (r"\bmas porém\b", "mas", "Redundância: 'mas' e 'porém' têm o mesmo valor adversativo."),
    (r"\bporém contudo\b", "porém", "Redundância: 'porém' e 'contudo' têm o mesmo valor adversativo."),
    (r"\balém disso também\b", "além disso", "Redundância: 'além disso' já acrescenta informação."),
    # prolixidade / formalidade clínica
    (r"\bdevido ao fato de que\b", "porque",
     "Construção prolixa: 'porque' diz o mesmo de forma direta."),
    (r"\bcom o objetivo de\b", "para", "Construção prolixa: 'para' indica finalidade."),
    (r"\bcom a finalidade de\b", "para", "Construção prolixa: 'para' indica finalidade."),
    (r"\bno intuito de\b", "para", "Construção prolixa: 'para' indica finalidade."),
    (r"\ba fim de\b", "para", "Construção prolixa: 'para' indica finalidade."),
    (r"\bno que diz respeito a\b", "quanto a",
     "Construção prolixa: 'quanto a' é mais direto."),
    (r"\ba nível de\b", "em termos de",
     "Uso inadequado de 'a nível de'; prefira 'em termos de'."),
    (r"\bpor conta de\b", "devido a",
     "Registro informal: em relatório clínico, prefira 'devido a'."),
    (r"\btendo em vista que\b", "considerando que",
     "Redação mais direta: 'considerando que'."),
    (r"\bjá que\b", "uma vez que",
     "Registro formal: prefira 'uma vez que' em relatório clínico."),
    (r"\bno decorrer de\b", "durante", "Construção prolixa: 'durante' é mais direto."),
    (r"\bno período de (\d+)", r"durante \1",
     "Construção prolixa: 'durante' é mais direto."),
    (r"\bjuntamente com\b", "com", "Construção prolixa: 'com' basta."),
    (r"\bem conjunto com\b", "com", "Construção prolixa: 'com' basta."),
    (r"\bfoi observado que\b", "observou-se que",
     "Voz passiva prolixa: 'observou-se que' é a forma clínica usual."),
    (r"\bfoi realizada\b", "realizou-se",
     "Voz passiva prolixa: 'realizou-se' é mais direto."),
    (r"\bfoi realizado\b", "realizou-se",
     "Voz passiva prolixa: 'realizou-se' é mais direto."),
    (r"\bforam realizadas\b", "realizaram-se",
     "Voz passiva prolixa: 'realizaram-se' é mais direto."),
    (r"\bforam realizados\b", "realizaram-se",
     "Voz passiva prolixa: 'realizaram-se' é mais direto."),
    (r"\bé importante ressaltar que\b", "ressalta-se que",
     "Construção prolixa: 'ressalta-se que' é mais direto."),
    (r"\bvale ressaltar que\b", "ressalta-se que",
     "Registro informal: prefira 'ressalta-se que'."),
    (r"\bé importante destacar que\b", "destaca-se que",
     "Construção prolixa: 'destaca-se que' é mais direto."),
    (r"\bcabe ressaltar que\b", "ressalta-se que",
     "Construção prolixa: 'ressalta-se que' é mais direto."),
    (r"\bde acordo com o que foi observado\b", "conforme observado",
     "Construção prolixa: 'conforme observado' é mais direto."),
    (r"\bde forma frequente\b", "frequentemente",
     "Locução adverbial pode virar advérbio: 'frequentemente'."),
    (r"\bde maneira frequente\b", "frequentemente",
     "Locução adverbial pode virar advérbio: 'frequentemente'."),
    (r"\bde forma gradual\b", "gradualmente",
     "Locução adverbial pode virar advérbio: 'gradualmente'."),
    (r"\bde maneira gradual\b", "gradualmente",
     "Locução adverbial pode virar advérbio: 'gradualmente'."),
    (r"\bde forma significativa\b", "significativamente",
     "Locução adverbial pode virar advérbio: 'significativamente'."),
    (r"\bde forma adequada\b", "adequadamente",
     "Locução adverbial pode virar advérbio: 'adequadamente'."),
    (r"\bde maneira adequada\b", "adequadamente",
     "Locução adverbial pode virar advérbio: 'adequadamente'."),
    (r"\bde forma satisfatória\b", "satisfatoriamente",
     "Locução adverbial pode virar advérbio: 'satisfatoriamente'."),
    (r"\bde forma independente\b", "independentemente",
     "Locução adverbial pode virar advérbio: 'independentemente'."),
    (r"\bfaz uso de\b", "utiliza", "Construção prolixa: 'utiliza' é mais direto."),
    (r"\bfez uso de\b", "utilizou", "Construção prolixa: 'utilizou' é mais direto."),
    (r"\bfazendo uso de\b", "utilizando", "Construção prolixa: 'utilizando' é mais direto."),
    (r"\bfazer uso de\b", "utilizar", "Construção prolixa: 'utilizar' é mais direto."),
    (r"\bdeu início ao\b", "iniciou o", "Construção prolixa: 'iniciou' é mais direto."),
    (r"\bdeu início à\b", "iniciou a", "Construção prolixa: 'iniciou' é mais direto."),
    (r"\bdeu início a\b", "iniciou a", "Construção prolixa: 'iniciou' é mais direto."),
    (r"\bnos dias de hoje\b", "atualmente",
     "Expressão prolixa: 'atualmente' diz o mesmo."),
    (r"\bhoje em dia\b", "atualmente",
     "Expressão informal: prefira 'atualmente' em relatório clínico."),
    (r"\bcordas vocais\b", "pregas vocais",
     "Terminologia clínica atual: 'pregas vocais'."),
    (r"\bcorda vocal\b", "prega vocal",
     "Terminologia clínica atual: 'prega vocal'."),
    # informal -> formal (com concordância quando necessário)
    (r"\ba gente foi\b", "nós fomos",
     "Registro informal: em relatório clínico, prefira 'nós fomos'."),
    (r"\ba gente está\b", "nós estamos",
     "Registro informal: em relatório clínico, prefira 'nós estamos'."),
    (r"\ba gente estava\b", "nós estávamos",
     "Registro informal: em relatório clínico, prefira 'nós estávamos'."),
    (r"\ba gente vai\b", "nós vamos",
     "Registro informal: em relatório clínico, prefira 'nós vamos'."),
    (r"\ba gente fez\b", "nós fizemos",
     "Registro informal: em relatório clínico, prefira 'nós fizemos'."),
    (r"\ba gente realizou\b", "nós realizamos",
     "Registro informal: em relatório clínico, prefira 'nós realizamos'."),
    (r"\ba gente observou\b", "nós observamos",
     "Registro informal: em relatório clínico, prefira 'nós observamos'."),
    (r"\ba gente percebeu\b", "nós percebemos",
     "Registro informal: em relatório clínico, prefira 'nós percebemos'."),
    (r"\ba gente notou\b", "nós notamos",
     "Registro informal: em relatório clínico, prefira 'nós notamos'."),
    (r"\ba gente verificou\b", "nós verificamos",
     "Registro informal: em relatório clínico, prefira 'nós verificamos'."),
    (r"\ba gente iniciou\b", "nós iniciamos",
     "Registro informal: em relatório clínico, prefira 'nós iniciamos'."),
    (r"\ba gente manteve\b", "nós mantivemos",
     "Registro informal: em relatório clínico, prefira 'nós mantivemos'."),
    (r"\bpara mim (\w+(?:ar|er|ir))\b", r"para eu \1",
     "Antes de infinitivo com sujeito próprio usa-se 'eu': 'para eu fazer'."),
    (r"\bpra\b", "para", "Registro informal: escreva 'para' por extenso."),
    (r"\bpro\b", "para o", "Registro informal: escreva 'para o' por extenso."),
    (r"\bpras\b", "para as", "Registro informal: escreva 'para as' por extenso."),
    (r"\bpros\b", "para os", "Registro informal: escreva 'para os' por extenso."),
    (r"\btá\b", "está", "Registro informal: escreva 'está' por extenso."),
    (r"\btava\b", "estava", "Registro informal: escreva 'estava' por extenso."),
    (r"\btavam\b", "estavam", "Registro informal: escreva 'estavam' por extenso."),
    (r"\bvc\b", "você", "Abreviação informal: escreva 'você' por extenso."),
    (r"\bvcs\b", "vocês", "Abreviação informal: escreva 'vocês' por extenso."),
    (r"\btbm\b", "também", "Abreviação informal: escreva 'também' por extenso."),
    (r"\bpq\b", "porque", "Abreviação informal: escreva 'porque' por extenso."),
    (r"\bqdo\b", "quando", "Abreviação informal: escreva 'quando' por extenso."),
    (r"\bhj\b", "hoje", "Abreviação informal: escreva 'hoje' por extenso."),
    (r"\bmto\b", "muito", "Abreviação informal: escreva 'muito' por extenso."),
    (r"\s*,\s*né\b", "", "Marcador informal ('né') não cabe em relatório clínico."),
]

# Abreviações após as quais minúscula é correta (não capitalizar).
_ABBREVIATIONS = {
    "ex", "etc", "pág", "pag", "obs", "aprox", "fig", "tab", "vol", "ed",
    "cap", "art", "e.g", "i.e", "vs", "cf", "nº", "no",
}
# Repetições legítimas (ênfase) que não são erro de digitação.
_REPEAT_OK = {"muito", "bem", "mais", "já", "não", "sim"}

_TOKEN_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:-[A-Za-zÀ-ÖØ-öø-ÿ]+)*")


def _is_sentence_start(text: str, start: int) -> bool:
    before = text[:start].rstrip()
    if not before:
        return True
    return before[-1] in ".!?\n"


def _match_case(original: str, suggestion: str) -> str:
    if not suggestion:
        return suggestion
    letters = [c for c in original if c.isalpha()]
    if letters and all(c.isupper() for c in letters) and len(letters) > 1:
        return suggestion.upper()
    if original[:1].isupper() and suggestion[:1].islower():
        return suggestion[:1].upper() + suggestion[1:]
    return suggestion


class _Candidate:
    __slots__ = ("start", "end", "suggestion", "category", "reason", "priority")

    def __init__(self, start, end, suggestion, category, reason, priority):
        self.start, self.end = start, end
        self.suggestion, self.category = suggestion, category
        self.reason, self.priority = reason, priority


def _candidates(text: str, mode: str) -> List[_Candidate]:
    cands: List[_Candidate] = []

    def add(start, end, suggestion, category, reason, priority):
        if end < start or text[start:end] == suggestion:
            return
        cands.append(_Candidate(start, end, suggestion, category, reason, priority))

    # --- frases (gramática segura / reescrita): maior prioridade ---
    for pattern, repl, reason in _GRAMMAR_PATTERNS:
        for m in re.finditer(pattern, text, flags=re.IGNORECASE):
            add(m.start(), m.end(), m.expand(repl), "gramatica", reason, 90)
    if mode == "reescrita":
        for pattern, repl, reason in _REWRITE_PATTERNS:
            for m in re.finditer(pattern, text, flags=re.IGNORECASE):
                add(m.start(), m.end(), m.expand(repl), "reescrita", reason, 95)

    # --- dicionário ortográfico ---
    for m in _TOKEN_RE.finditer(text):
        token = m.group(0)
        correct = _DICTIONARY.get(token.lower())
        if correct and correct.lower() != token.lower():
            add(m.start(), m.end(), correct, "ortografia",
                "Grafia/acentuação correta: '{s}'.", 80)

    # --- palavras repetidas ---
    for m in re.finditer(r"\b([A-Za-zÀ-ÖØ-öø-ÿ]+)(\s+)\1\b", text,
                         flags=re.IGNORECASE):
        if m.group(1).lower() in _REPEAT_OK:
            continue
        add(m.start(), m.end(), m.group(1), "ortografia",
            "Palavra repetida: manter uma única ocorrência.", 85)

    # --- espaçamento ---
    for m in re.finditer(r"(?<=\S) {2,}(?=\S)", text):
        add(m.start(), m.end(), " ", "espacamento",
            "Espaços duplicados: usar um único espaço.", 50)
    for m in re.finditer(r" +([,.;:!?])(?!\.)", text):
        if m.start() > 0 and text[m.start() - 1] in ",.;:!?":
            continue
        add(m.start(), m.end(), m.group(1), "espacamento",
            "Sem espaço antes de sinal de pontuação.", 50)
    for m in re.finditer(r"([(\[]) +", text):
        add(m.start(), m.end(), m.group(1), "espacamento",
            "Sem espaço após abertura de parêntese/colchete.", 50)
    for m in re.finditer(r" +([)\]])", text):
        add(m.start(), m.end(), m.group(1), "espacamento",
            "Sem espaço antes de fechamento de parêntese/colchete.", 50)
    # Falta de espaço após pontuação (sem tocar em decimais/horas: dígito
    # antes da pontuação significa número, ex.: "3,5" e "10:30").
    for m in re.finditer(r"([,;:]+)([A-Za-zÀ-ÖØ-öø-ÿ0-9])", text):
        if m.start(1) > 0 and text[m.start(1) - 1].isdigit():
            continue
        add(m.start(1), m.end(1), f"{m.group(1)} ", "espacamento",
            "Falta espaço após sinal de pontuação.", 50)
    for m in re.finditer(r"([.!?])([A-ZÀ-ÖØ-Þ])", text):
        add(m.start(1), m.end(1), f"{m.group(1)} ", "espacamento",
            "Falta espaço após o ponto final.", 50)
    # ".o paciente": falta espaço e a nova frase começa minúscula. Não mexer
    # em domínios/arquivos (exemplo.com, laudo.pdf).
    _not_sentence = {"com", "br", "net", "org", "gov", "edu", "pdf", "docx",
                     "xlsx", "png", "jpg", "jpeg", "mp3", "mp4", "wav",
                     "txt", "html", "app", "io"}
    for m in re.finditer(r" *([.!?])([a-zà-öø-ÿ]+)", text):
        word = m.group(2)
        if word in _not_sentence:
            continue
        if m.start(1) > 0 and text[m.start(1) - 1].isdigit():
            continue
        fixed = _DICTIONARY.get(word, word)
        add(m.start(), m.end(), f"{m.group(1)} {fixed[:1].upper()}{fixed[1:]}",
            "espacamento",
            "Falta espaço após o ponto final e a nova frase começa com maiúscula.", 55)
    for m in re.finditer(r"([A-Za-zÀ-ÖØ-öø-ÿ])(\()", text):
        add(m.start(2), m.end(2), " (", "espacamento",
            "Falta espaço antes do parêntese.", 40)

    # --- pontuação duplicada ---
    for m in re.finditer(r"([!?,;])\1+", text):
        add(m.start(), m.end(), m.group(1), "pontuacao",
            "Sinal de pontuação duplicado.", 60)
    for m in re.finditer(r"(?<!\.)\.\.(?!\.)", text):
        add(m.start(), m.end(), ".", "pontuacao",
            "Dois pontos seguidos: usar um único ponto final (ou reticências).", 60)

    # --- capitalização ---
    # Início do texto / de parágrafo com cara de frase (>= 4 palavras).
    for m in re.finditer(r"(?m)^[ \t]*([a-zà-öø-ÿ])", text):
        line_end = text.find("\n", m.start())
        line = text[m.start(): line_end if line_end != -1 else len(text)]
        if len(line.split()) < 4:
            continue
        s = m.start(1)
        add(s, s + 1, m.group(1).upper(), "capitalizacao",
            "Início de frase/parágrafo com letra maiúscula.", 30)
    # Após . ! ? + espaço (exceto abreviações e reticências).
    for m in re.finditer(r"([.!?])(\s+)([a-zà-öø-ÿ])", text):
        before = text[:m.start(1)]
        if before.endswith("."):  # reticências
            continue
        prev = re.search(r"([\wÀ-ÖØ-öø-ÿ.]+)$", before)
        if prev and prev.group(1).lower() in _ABBREVIATIONS:
            continue
        s = m.start(3)
        add(s, s + 1, m.group(3).upper(), "capitalizacao",
            "Início de frase com letra maiúscula.", 30)

    # --- ponto final faltando no fim de parágrafo-frase ---
    offset = 0
    for paragraph in text.split("\n"):
        stripped = paragraph.rstrip()
        if (len(stripped.split()) >= 5 and stripped
                and stripped[-1].islower() and not stripped.isupper()):
            last = re.search(r"([A-Za-zÀ-ÖØ-öø-ÿ]+)$", stripped)
            if last:
                s = offset + last.start(1)
                add(s, offset + last.end(1), last.group(1) + ".", "pontuacao",
                    "Falta ponto final ao fim do parágrafo.", 20)
        offset += len(paragraph) + 1

    return cands


def suggest_corrections(text: str, mode: str = "ortografia") -> List[dict]:
    """Sugestões de correção sobre o texto puro dado.

    Retorna lista ordenada por ``start``, sem sobreposição, com offsets
    válidos sobre ``text`` (``text[s['start']:s['end']] == s['original']``).
    """
    if mode not in ("ortografia", "reescrita"):
        raise ValueError(f"Modo inválido: {mode!r} (use 'ortografia' ou 'reescrita')")
    if not text or not text.strip():
        return []

    cands = _candidates(text, mode)
    # Maior prioridade primeiro; em empate, trecho mais longo primeiro.
    cands.sort(key=lambda c: (-c.priority, c.start, -(c.end - c.start)))

    accepted: List[_Candidate] = []
    occupied: List[Tuple[int, int]] = []
    for cand in cands:
        if any(cand.start < end and start < cand.end for start, end in occupied):
            continue
        accepted.append(cand)
        occupied.append((cand.start, cand.end))
    accepted.sort(key=lambda c: c.start)

    # Fins de parágrafo-frase sem ponto final: se a última palavra já tem
    # outra correção aceita, o ponto entra na mesma sugestão (sem sobrepor).
    paragraph_ends = set()
    offset = 0
    for paragraph in text.split("\n"):
        stripped = paragraph.rstrip()
        if (len(stripped.split()) >= 5 and stripped
                and stripped[-1].islower() and not stripped.isupper()):
            paragraph_ends.add(offset + len(stripped))
        offset += len(paragraph) + 1

    results = []
    for cand in accepted:
        original = text[cand.start:cand.end]
        suggestion = _match_case(original, cand.suggestion)
        reason = cand.reason
        merged_period = False
        if (cand.end in paragraph_ends and suggestion
                and suggestion[-1].isalpha() and original[-1:].isalpha()
                and cand.category != "pontuacao"):
            suggestion += "."
            merged_period = True
            reason += " Acrescentar o ponto final do parágrafo."
        if (suggestion and suggestion[:1].islower()
                and _is_sentence_start(text, cand.start)
                and cand.category != "espacamento"):
            suggestion = suggestion[:1].upper() + suggestion[1:]
        if suggestion == original:
            continue
        digest = hashlib.sha1(
            f"{cand.start}:{original}:{suggestion}".encode("utf-8")
        ).hexdigest()[:16]
        results.append({
            "id": digest,
            "start": cand.start,
            "end": cand.end,
            "original": original,
            "suggestion": suggestion,
            "category": cand.category,
            "reason": reason.replace(
                "{s}", suggestion[:-1] if merged_period else suggestion),
        })
    return results


def dictionary_size() -> int:
    """Quantidade de entradas do dicionário (para testes/diagnóstico)."""
    return len(_DICTIONARY)
