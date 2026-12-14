"""Workstream C — Consentimentos (P0.2), plano terapêutico mensurável (P0.6)
e anamnese estruturada por área (P0.7). Ver docs/GAP-ANALYSIS-2026-12-14.md
e docs/LEGAL-RISKS-BR-2026-12-14.md.

Regras deste módulo:
- Textos de consentimento são MINUTAS versionadas: precisam de revisão por
  advogado/DPO antes do uso real (marcado no próprio texto e na API/UI).
- Consentimentos são granulares e separados (tele, LGPD, gravação,
  compartilhamento, responsável por menor), revogáveis, com registro de
  timestamp, IP, user-agent, versão+hash do texto e quem aceitou.
- Anamnese: perguntas genéricas e originais de história clínica. NENHUM item,
  escore ou norma de protocolo licenciado (ABFW, EAT-10, AMIOFE etc.).
- Nenhuma sugestão automática de diagnóstico/CID/conduta em lugar nenhum:
  plano e objetivos são escritos e decididos pelo profissional.
"""
import hashlib
import uuid
from datetime import datetime, timezone, date
from typing import Optional, Literal, Dict, Any, List

from fastapi import APIRouter, HTTPException, Request, Depends
from pydantic import BaseModel, Field, field_validator, model_validator

import core
from core import (
    User, get_current_user, log_audit_access, verify_patient_ownership,
    tenant_id, tenant_filter, stamp_tenant, require_roles, BRT_TZ,
)

clinical_router = APIRouter()

MINUTA_BANNER = (
    "MINUTA — revisar com advogado/DPO antes do uso real. "
    "Este texto ainda não foi validado juridicamente.\n\n"
)
CONSENT_TEMPLATE_VERSION = "2026-12-14.1"
ANAMNESE_TEMPLATE_VERSION = "2026-12-14.1"

# ==========================================
# 1. CONSENTIMENTOS — textos-modelo (MINUTA)
# ==========================================
CONSENT_TEMPLATES: Dict[str, dict] = {
    "tele_tcle": {
        "title": "TCLE — Telefonoaudiologia (atendimento a distância)",
        "legal_refs": ["Resolução CFFa nº 580/2020", "Lei nº 14.510/2022 (telessaúde)",
                       "LGPD (Lei nº 13.709/2018)"],
        "body": MINUTA_BANNER + (
            "Termo de Consentimento Livre e Esclarecido para atendimento "
            "fonoaudiológico a distância (telefonoaudiologia), prestado por "
            "[nome do(a) profissional/clínica, nº de registro no CRFa e endereço "
            "físico — preencher antes do uso].\n\n"
            "1. O que é: sessões de avaliação e/ou terapia fonoaudiológica por "
            "audiochamada ou videochamada, de forma síncrona, assíncrona ou "
            "híbrida, conforme combinado com o(a) profissional.\n"
            "2. Diferenças e limites: o atendimento a distância pode não permitir "
            "todas as observações e procedimentos do atendimento presencial. Se o(a) "
            "profissional julgar necessário, poderá indicar atendimento presencial "
            "ou encaminhamento a outro serviço.\n"
            "3. Seus direitos: você pode recusar o atendimento a distância e pedir "
            "atendimento presencial, sem prejuízo do cuidado. Pode interromper uma "
            "sessão e pode revogar este consentimento a qualquer momento, com "
            "efeitos para o futuro.\n"
            "4. Tecnologia e falhas: é necessário um ambiente reservado, conexão "
            "estável e equipamento com câmera/microfone quando solicitado. Em caso "
            "de falha técnica que impeça a sessão, ela será reagendada ou "
            "convertida conforme combinado.\n"
            "5. Acompanhante/facilitador: quando houver outra pessoa presente "
            "durante a sessão (familiar, cuidador, professor), isso será "
            "registrado no prontuário.\n"
            "6. Registro e sigilo: as sessões são registradas no prontuário, "
            "guardado sob sigilo profissional pelo prazo legal (mínimo de 20 anos "
            "do último registro). A gravação de áudio/vídeo, quando ocorrer, "
            "depende de consentimento específico e separado.\n"
            "7. Responsabilidades: manter seus dados de contato atualizados, "
            "comparecer no horário combinado e informar intercorrências de saúde "
            "relevantes ao atendimento.\n\n"
            "Ao aceitar, você declara que leu (ou que lhe foi lido/explicado) este "
            "termo, tirou suas dúvidas e concorda com o atendimento a distância "
            "nas condições acima."
        ),
    },
    "lgpd_sensitive": {
        "title": "LGPD — Tratamento de dados pessoais sensíveis de saúde",
        "legal_refs": ["LGPD (Lei nº 13.709/2018), arts. 5º, 11, 14 e 18"],
        "body": MINUTA_BANNER + (
            "Informações e consentimento sobre o tratamento de dados pessoais "
            "sensíveis de saúde por [nome da clínica/profissional controlador(a) "
            "dos dados e contato do encarregado/DPO — preencher antes do uso].\n\n"
            "1. Quais dados: dados de identificação e contato, história clínica, "
            "avaliações, evoluções de sessão, plano terapêutico, relatórios e, "
            "quando houver consentimento específico, gravações de voz/imagem.\n"
            "2. Para quê: prestação do cuidado fonoaudiológico, agendamento, "
            "comunicação sobre o atendimento, faturamento e cumprimento de "
            "obrigações legais e do conselho profissional. O cuidado em si se "
            "apoia na tutela da saúde (art. 11, II, 'f', da LGPD); este "
            "consentimento cobre os usos que dependem da sua autorização "
            "específica e destacada.\n"
            "3. Com quem pode ser compartilhado: apenas com quem for necessário "
            "ao cuidado e à operação do serviço (equipe da clínica e fornecedores "
            "de tecnologia sob contrato), ou com terceiros que você autorizar em "
            "consentimento separado (ex.: escola, outros profissionais).\n"
            "4. O que NÃO será feito sem autorização específica: venda de dados, "
            "uso para publicidade, ou uso de gravações/prontuário para treinar "
            "modelos de inteligência artificial.\n"
            "5. Por quanto tempo: o prontuário é guardado pelo prazo legal mínimo "
            "de 20 anos do último registro; demais dados, pelo tempo necessário às "
            "finalidades acima ou exigido por lei.\n"
            "6. Seus direitos (art. 18 da LGPD): confirmar e acessar seus dados, "
            "corrigir dados incompletos ou desatualizados, pedir anonimização, "
            "bloqueio ou eliminação de dados desnecessários, saber com quem foram "
            "compartilhados e revogar consentimentos, observados os prazos legais "
            "de guarda do prontuário.\n\n"
            "Ao aceitar, você declara estar ciente das informações acima e "
            "autoriza os tratamentos que dependem do seu consentimento."
        ),
    },
    "recording": {
        "title": "Gravação de áudio e vídeo das sessões",
        "legal_refs": ["LGPD (Lei nº 13.709/2018), art. 11, I",
                       "Resolução CFFa nº 580/2020"],
        "body": MINUTA_BANNER + (
            "Consentimento específico para gravação de áudio e/ou vídeo durante "
            "avaliações e sessões fonoaudiológicas, por [nome da "
            "clínica/profissional — preencher antes do uso].\n\n"
            "1. Finalidade: registrar amostras de voz/fala/linguagem para análise "
            "clínica pelo(a) profissional responsável, comparação ao longo do "
            "tratamento e registro no prontuário.\n"
            "2. Quem acessa: o(a) profissional responsável e, quando necessário ao "
            "cuidado, a equipe clínica autorizada. As gravações não serão "
            "publicadas nem usadas em publicidade, pesquisa ou treinamento de "
            "inteligência artificial sem consentimento específico e separado.\n"
            "3. Guarda: gravações que fazem parte do prontuário seguem o prazo "
            "legal de guarda (mínimo de 20 anos do último registro); as demais "
            "serão eliminadas quando não forem mais necessárias à finalidade.\n"
            "4. Voluntariedade: você pode recusar a gravação ou pedir para "
            "interrompê-la a qualquer momento, sem prejuízo do atendimento. Pode "
            "revogar este consentimento a qualquer momento, com efeitos para o "
            "futuro (gravações já incorporadas ao prontuário seguem o prazo legal "
            "de guarda).\n\n"
            "Ao aceitar, você autoriza a gravação nas condições acima."
        ),
    },
    "sharing_school_team": {
        "title": "Compartilhamento com escola e equipe multiprofissional",
        "legal_refs": ["LGPD (Lei nº 13.709/2018), art. 11, I",
                       "Código de Ética da Fonoaudiologia (sigilo profissional)"],
        "body": MINUTA_BANNER + (
            "Consentimento específico para compartilhamento de informações do "
            "atendimento fonoaudiológico com escola e/ou equipe multiprofissional.\n\n"
            "1. O que pode ser compartilhado: apenas as informações necessárias à "
            "finalidade indicada no campo de escopo deste aceite (ex.: relatório "
            "de evolução, orientações para a escola, contato com outro "
            "profissional que acompanha o caso).\n"
            "2. Com quem: somente os destinatários indicados no campo de escopo "
            "deste aceite (nome da escola/instituição e/ou profissionais). Novo "
            "destinatário exige novo consentimento.\n"
            "3. Limites: o compartilhamento respeita o sigilo profissional e se "
            "limita ao necessário. Você pode pedir cópia do que foi enviado.\n"
            "4. Revogação: você pode revogar este consentimento a qualquer "
            "momento, com efeitos para o futuro; compartilhamentos já realizados "
            "não podem ser desfeitos.\n\n"
            "Ao aceitar e indicar os destinatários e a finalidade no campo de "
            "escopo, você autoriza o compartilhamento nas condições acima."
        ),
    },
    "guardian_minor": {
        "title": "Responsável legal — atendimento de criança/adolescente",
        "legal_refs": ["LGPD (Lei nº 13.709/2018), art. 14",
                       "Estatuto da Criança e do Adolescente (Lei nº 8.069/1990)"],
        "body": MINUTA_BANNER + (
            "Consentimento do responsável legal para atendimento fonoaudiológico "
            "de criança ou adolescente, prestado por [nome da "
            "clínica/profissional — preencher antes do uso].\n\n"
            "1. Quem aceita: o pai, a mãe ou o responsável legal, que declara ter "
            "legitimidade para autorizar o atendimento e o tratamento dos dados "
            "da criança/adolescente, sempre no seu melhor interesse.\n"
            "2. Abrangência: avaliação e terapia fonoaudiológicas (presencial "
            "e/ou a distância, conforme os demais consentimentos), registro em "
            "prontuário guardado sob sigilo pelo prazo legal (mínimo de 20 anos "
            "do último registro) e comunicações com o responsável sobre o "
            "atendimento.\n"
            "3. Participação da família: o responsável pode ser convidado a "
            "participar de sessões, receber orientações para casa e ser chamado "
            "em caso de intercorrência. A presença de acompanhante/facilitador "
            "em sessão a distância será registrada no prontuário.\n"
            "4. Gravação e compartilhamento: gravar áudio/vídeo e compartilhar "
            "informações com escola/equipe dependem de consentimentos específicos "
            "e separados, também assinados pelo responsável.\n"
            "5. Revogação: este consentimento pode ser revogado a qualquer "
            "momento, com efeitos para o futuro, observada a guarda legal do "
            "prontuário já produzido.\n\n"
            "Ao aceitar e informar seu nome e parentesco/vínculo, você autoriza o "
            "atendimento da criança/adolescente nas condições acima."
        ),
    },
}

def consent_template_payload(consent_type: str) -> dict:
    tpl = CONSENT_TEMPLATES[consent_type]
    return {
        "consent_type": consent_type,
        "title": tpl["title"],
        "version": CONSENT_TEMPLATE_VERSION,
        "legal_refs": tpl["legal_refs"],
        "body": tpl["body"],
        "text_hash": hashlib.sha256(tpl["body"].encode("utf-8")).hexdigest(),
        "is_draft_minuta": True,
        "draft_warning": "MINUTA — revisar com advogado/DPO antes do uso real.",
    }

# ==========================================
# 2. ANAMNESE POR ÁREA — perguntas originais e genéricas
# (história clínica; sem itens/escores/normas de protocolos licenciados)
# ==========================================
def _f(fid, label, ftype="textarea", options=None, required=False, help_text=None):
    field = {"id": fid, "label": label, "type": ftype, "required": required}
    if options:
        field["options"] = options
    if help_text:
        field["help"] = help_text
    return field

_SIM_NAO = ["Sim", "Não", "Não sei"]
_FREQ = ["Nunca", "Raramente", "Às vezes", "Frequentemente", "Sempre"]

ANAMNESE_TEMPLATES: Dict[str, dict] = {
    "voz": {
        "title": "Anamnese — Voz",
        "fields": [
            _f("queixa_principal", "Qual é a queixa principal em relação à voz?", required=True),
            _f("inicio", "Quando a alteração de voz começou e como evoluiu desde então?"),
            _f("situacoes_piora", "Em quais situações a voz piora (ex.: falar muito, ambiente ruidoso, fim do dia)?"),
            _f("situacoes_melhora", "O que costuma melhorar a voz (repouso, hidratação, outros)?"),
            _f("sintomas_associados", "Há sintomas associados? Descreva (dor, ardor, pigarro, tosse, cansaço ao falar, perda de voz)."),
            _f("uso_profissional_voz", "Como é o uso da voz no trabalho/estudos (horas por dia, falar alto, cantar, atender telefone)?"),
            _f("habitos", "Hábitos relevantes: tabagismo, álcool, refluxo, alergias, ingestão de água ao longo do dia."),
            _f("saude_geral_medicamentos", "Problemas de saúde e medicamentos em uso que possam afetar a voz."),
            _f("avaliacoes_anteriores", "Já fez avaliação com otorrinolaringologista ou fonoaudiólogo? O que foi relatado/encontrado?"),
            _f("cirurgias_intubacao", "Já passou por cirurgia, intubação ou trauma na região do pescoço/garganta?", "select", _SIM_NAO),
            _f("impacto_rotina", "Como a alteração de voz afeta trabalho, estudos e vida social?"),
            _f("expectativas", "O que você espera do atendimento?"),
        ],
    },
    "linguagem": {
        "title": "Anamnese — Linguagem",
        "fields": [
            _f("queixa_principal", "Qual é a queixa principal em relação à fala/linguagem?", required=True),
            _f("quem_percebeu", "Quem percebeu a dificuldade primeiro e quando (família, escola, profissional de saúde)?"),
            _f("gestacao_nascimento", "Como foram a gestação e o nascimento? Houve intercorrências?"),
            _f("desenvolvimento_inicial", "Como foi o desenvolvimento inicial (sentar, andar, primeiras palavras, primeiras frases)?"),
            _f("comunicacao_atual", "Como a pessoa se comunica hoje (gestos, palavras, frases, escrita, recursos alternativos)?"),
            _f("compreensao", "Como é a compreensão do que os outros falam no dia a dia?"),
            _f("interacao_social", "Como é a interação com outras pessoas/crianças (brincar, conversar, fazer amigos)?"),
            _f("escola_aprendizagem", "Como está o desempenho na escola/trabalho e na aprendizagem (leitura, escrita, atenção)?"),
            _f("audicao_visao", "Audição e visão já foram avaliadas? Houve otites de repetição ou uso de óculos?"),
            _f("saude_historico", "Histórico de saúde relevante (convulsões, internações, síndromes, medicamentos)."),
            _f("ambiente_linguagem", "Quais línguas são faladas em casa e quanto tempo passa em telas por dia?"),
            _f("atendimentos_anteriores", "Já fez terapia fonoaudiológica ou outras terapias? Por quanto tempo e com que resultado percebido?"),
            _f("expectativas_familia", "O que a família/paciente espera do atendimento?"),
        ],
    },
    "motricidade_orofacial": {
        "title": "Anamnese — Motricidade Orofacial",
        "fields": [
            _f("queixa_principal", "Qual é a queixa principal (respiração, mastigação, fala, estética facial, outro)?", required=True),
            _f("respiracao", "Como é a respiração no dia a dia e durante o sono (pelo nariz, pela boca, ronco, apneia relatada)?"),
            _f("mastigacao_degluticao", "Como são a mastigação e a deglutição (dificuldade com alguma consistência, engasgos, demora para comer)?"),
            _f("habitos_orais", "Há hábitos orais (chupeta, mamadeira, sucção de dedo, roer unhas, bruxismo)? Por quanto tempo?"),
            _f("denticao_ortodontia", "Histórico dentário: dentição, mordida, uso de aparelho ortodôntico, extrações."),
            _f("fala_articulacao", "Há dificuldade para pronunciar algum som da fala? Quais?"),
            _f("dores_face_atm", "Há dor na face, na articulação da mandíbula, estalos ou dificuldade para abrir a boca?"),
            _f("cirurgias_traumas", "Cirurgias ou traumas na face, boca ou pescoço? Quais e quando?"),
            _f("alimentacao_infancia", "Como foi a alimentação na infância (amamentação, introdução de alimentos sólidos)?"),
            _f("avaliacoes_anteriores", "Avaliações anteriores (dentista, ortodontista, otorrino, fono) e o que foi relatado."),
            _f("expectativas", "O que você espera do atendimento?"),
        ],
    },
    "disfagia": {
        "title": "Anamnese — Disfagia (deglutição)",
        "fields": [
            _f("queixa_principal", "Qual é a queixa principal ao engolir?", required=True),
            _f("inicio_causa", "Quando a dificuldade começou e houve algum evento associado (doença, cirurgia, internação)?"),
            _f("consistencias_dificeis", "Com quais alimentos/bebidas a dificuldade é maior (líquidos, pastosos, sólidos, comprimidos)?"),
            _f("sinais_durante_refeicao", "O que acontece durante as refeições (tosse, engasgo, voz molhada, escape de alimento, demora)?"),
            _f("tempo_refeicao", "Quanto tempo dura uma refeição típica e é preciso ajuda de outra pessoa?"),
            _f("alimentacao_atual", "Como é a alimentação atual (via oral, sonda, adaptações feitas em casa)? Descreva com suas palavras."),
            _f("peso_nutricao", "Houve perda de peso, desidratação ou mudança de apetite nos últimos meses?"),
            _f("infeccoes_respiratorias", "Houve pneumonia ou infecções respiratórias recentes? Quantas vezes no último ano?"),
            _f("saude_medicamentos", "Problemas de saúde e medicamentos em uso (incluindo os que causam boca seca ou sonolência)."),
            _f("saude_bucal", "Como está a saúde bucal (dentes, prótese, higiene, feridas na boca)?"),
            _f("avaliacoes_anteriores", "Exames/avaliações já realizados sobre a deglutição e o que foi relatado."),
            _f("expectativas_cuidador", "O que paciente/família espera do atendimento e quem acompanha as refeições?"),
        ],
    },
    "fluencia": {
        "title": "Anamnese — Fluência",
        "fields": [
            _f("queixa_principal", "Qual é a queixa principal em relação à fluência da fala?", required=True),
            _f("inicio_evolucao", "Quando as disfluências começaram e como evoluíram (constantes, em fases, piorando/melhorando)?"),
            _f("descricao_disfluencias", "Como são as disfluências percebidas (repetições, prolongamentos, bloqueios, esforço ao falar)? Descreva com exemplos."),
            _f("situacoes", "Em quais situações a fala é mais difícil e em quais é mais fácil?"),
            _f("reacoes", "Como a pessoa reage ao gaguejar (evita palavras/situações, tensão, constrangimento)? E como os outros reagem?"),
            _f("historico_familiar", "Há familiares com gagueira ou outras alterações de fala/linguagem? Quem?"),
            _f("desenvolvimento_linguagem", "Como foi o desenvolvimento da linguagem (primeiras palavras/frases, trocas de sons)?"),
            _f("impacto", "Como a fluência afeta escola, trabalho e vida social?"),
            _f("atendimentos_anteriores", "Já fez terapia para fluência? Por quanto tempo e com que resultado percebido?"),
            _f("saude_geral", "Histórico de saúde relevante e medicamentos em uso."),
            _f("expectativas", "O que você/família espera do atendimento?"),
        ],
    },
    "audiologia": {
        "title": "Anamnese — Audiologia",
        "fields": [
            _f("queixa_principal", "Qual é a queixa principal em relação à audição?", required=True),
            _f("inicio_evolucao", "Quando a dificuldade auditiva começou, foi súbita ou gradual, em um ou nos dois ouvidos?"),
            _f("situacoes_dificuldade", "Em quais situações é mais difícil ouvir (conversa em grupo, telefone, TV, ambiente ruidoso)?"),
            _f("zumbido", "Há zumbido no ouvido? Como ele é e com que frequência aparece?", "select", _FREQ),
            _f("tontura_equilibrio", "Há tontura, vertigem ou desequilíbrio? Descreva."),
            _f("dor_secrecao", "Há dor de ouvido, secreção, coceira ou sensação de ouvido tampado?"),
            _f("historico_otologico", "Histórico de otites, cirurgias no ouvido, perfuração de tímpano ou trauma na cabeça."),
            _f("exposicao_ruido", "Exposição a ruído intenso (trabalho, música alta, fones de ouvido): quanto tempo por dia e há quantos anos?"),
            _f("aparelho_auditivo", "Já usa ou usou aparelho auditivo/implante? Há quanto tempo e como é a adaptação?"),
            _f("historico_familiar", "Há familiares com perda auditiva? Quem e em que idade começou?"),
            _f("saude_medicamentos", "Problemas de saúde e medicamentos em uso (incluindo tratamentos longos com antibióticos ou quimioterapia)."),
            _f("exames_anteriores", "Exames auditivos já realizados e o que foi relatado."),
            _f("expectativas", "O que você espera do atendimento?"),
        ],
    },
}

def anamnese_template_payload(area: str) -> dict:
    tpl = ANAMNESE_TEMPLATES[area]
    return {
        "area": area,
        "title": tpl["title"],
        "version": ANAMNESE_TEMPLATE_VERSION,
        "fields": tpl["fields"],
        "notice": ("Perguntas genéricas de história clínica, elaboradas para este "
                   "sistema. Não reproduzem itens, escores ou normas de "
                   "protocolos licenciados e não substituem a avaliação do "
                   "profissional."),
    }

def validate_anamnese_answers(area: str, answers: Dict[str, Any], status: str) -> None:
    fields = {f["id"]: f for f in ANAMNESE_TEMPLATES[area]["fields"]}
    unknown = sorted(set(answers) - set(fields))
    if unknown:
        raise HTTPException(status_code=422,
                            detail=f"Campos desconhecidos para a área '{area}': {', '.join(unknown)}")
    for fid, value in answers.items():
        if value is None or value == "":
            continue
        ftype = fields[fid]["type"]
        if ftype in ("text", "textarea", "date"):
            if not isinstance(value, str):
                raise HTTPException(status_code=422, detail=f"Campo '{fid}' deve ser texto.")
        elif ftype == "select":
            if value not in fields[fid].get("options", []):
                raise HTTPException(status_code=422,
                                    detail=f"Campo '{fid}': opção inválida '{value}'.")
        elif ftype == "boolean":
            if not isinstance(value, bool):
                raise HTTPException(status_code=422, detail=f"Campo '{fid}' deve ser sim/não.")
        elif ftype == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise HTTPException(status_code=422, detail=f"Campo '{fid}' deve ser número.")
        elif ftype == "multiselect":
            if not isinstance(value, list) or not set(value) <= set(fields[fid].get("options", [])):
                raise HTTPException(status_code=422, detail=f"Campo '{fid}': opções inválidas.")
    if status == "completed":
        missing = [f["label"] for f in fields.values()
                   if f["required"] and not str(answers.get(f["id"]) or "").strip()]
        if missing:
            raise HTTPException(status_code=422,
                                detail="Campos obrigatórios não preenchidos: " + "; ".join(missing))

# ==========================================
# 3. MODELOS
# ==========================================
ConsentType = Literal["tele_tcle", "lgpd_sensitive", "recording",
                      "sharing_school_team", "guardian_minor"]
AnamneseArea = Literal["voz", "linguagem", "motricidade_orofacial",
                       "disfagia", "fluencia", "audiologia"]

class ConsentAccept(BaseModel):
    consent_type: ConsentType
    accepted_by_role: Literal["patient", "guardian"]
    accepted_by_name: str = Field(min_length=2, max_length=200)
    relationship: Optional[str] = Field(default=None, max_length=120)
    scope_notes: Optional[str] = Field(default=None, max_length=1000)
    acknowledged: bool
    template_version: Optional[str] = None

    @field_validator("accepted_by_name")
    @classmethod
    def _name_not_blank(cls, v):
        if not v.strip():
            raise ValueError("Informe o nome de quem está aceitando.")
        return v.strip()

    @model_validator(mode="after")
    def _checks(self):
        if not self.acknowledged:
            raise ValueError("É preciso confirmar a leitura e a concordância com o termo.")
        if self.accepted_by_role == "guardian" and not (self.relationship or "").strip():
            raise ValueError("Informe o parentesco/vínculo do responsável.")
        if self.consent_type == "guardian_minor" and self.accepted_by_role != "guardian":
            raise ValueError("Este termo só pode ser aceito pelo responsável legal.")
        if self.consent_type == "sharing_school_team" and not (self.scope_notes or "").strip():
            raise ValueError("Informe os destinatários e a finalidade do compartilhamento (escopo).")
        return self

class ConsentRevoke(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=1000)

def _check_date(value: Optional[str], field: str) -> Optional[str]:
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        raise ValueError(f"Campo '{field}' deve ser uma data válida (AAAA-MM-DD).")

class TherapeuticPlanCreate(BaseModel):
    patient_id: str
    title: Optional[str] = Field(default=None, max_length=200)
    start_date: Optional[str] = None
    reassessment_date: Optional[str] = None
    discharge_criterion: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=4000)
    status: Literal["active", "completed", "discontinued"] = "active"

    @field_validator("start_date", "reassessment_date", mode="before")
    @classmethod
    def _dates(cls, v, info):
        return _check_date(v, info.field_name)

    @model_validator(mode="after")
    def _order(self):
        if self.start_date and self.reassessment_date and self.reassessment_date < self.start_date:
            raise ValueError("A data de reavaliação não pode ser anterior ao início do plano.")
        return self

class TherapeuticPlanUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    start_date: Optional[str] = None
    reassessment_date: Optional[str] = None
    discharge_criterion: Optional[str] = Field(default=None, max_length=2000)
    notes: Optional[str] = Field(default=None, max_length=4000)
    status: Optional[Literal["active", "completed", "discontinued"]] = None

    @field_validator("start_date", "reassessment_date", mode="before")
    @classmethod
    def _dates(cls, v, info):
        return _check_date(v, info.field_name)

class TherapeuticGoalCreate(BaseModel):
    description: str = Field(min_length=3, max_length=1000)
    term: Literal["short", "long"] = "short"
    baseline: Optional[str] = Field(default=None, max_length=2000)
    target_criterion: Optional[str] = Field(default=None, max_length=2000)
    deadline: Optional[str] = None
    status: Literal["active", "achieved", "partially_achieved",
                    "not_achieved", "discontinued"] = "active"
    progress_notes: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("deadline", mode="before")
    @classmethod
    def _deadline(cls, v):
        return _check_date(v, "deadline")

class TherapeuticGoalUpdate(BaseModel):
    description: Optional[str] = Field(default=None, min_length=3, max_length=1000)
    term: Optional[Literal["short", "long"]] = None
    baseline: Optional[str] = Field(default=None, max_length=2000)
    target_criterion: Optional[str] = Field(default=None, max_length=2000)
    deadline: Optional[str] = None
    status: Optional[Literal["active", "achieved", "partially_achieved",
                             "not_achieved", "discontinued"]] = None
    progress_notes: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("deadline", mode="before")
    @classmethod
    def _deadline(cls, v):
        return _check_date(v, "deadline")

class AnamneseCreate(BaseModel):
    patient_id: str
    area: AnamneseArea
    answers: Dict[str, Any] = Field(default_factory=dict)
    filled_by: Literal["professional", "patient", "guardian"] = "professional"
    status: Literal["draft", "completed"] = "draft"

class AnamneseUpdate(BaseModel):
    answers: Optional[Dict[str, Any]] = None
    filled_by: Optional[Literal["professional", "patient", "guardian"]] = None
    status: Optional[Literal["draft", "completed"]] = None

# ==========================================
# 4. HELPERS
# ==========================================
def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def _today_brt() -> date:
    return datetime.now(BRT_TZ).date()

def _client_ip(request: Request) -> Optional[str]:
    # Atrás de proxy reverso confiável, o primeiro IP do X-Forwarded-For é o
    # cliente; sem proxy, cai para o IP da conexão. Registrado como evidência
    # do aceite (não como prova isolada de identidade).
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        return xff.split(",")[0].strip() or None
    return request.client.host if request.client else None

def _clean(doc: Optional[dict]) -> Optional[dict]:
    if doc:
        doc.pop("_id", None)
    return doc

def _plan_view(plan: dict, goals: List[dict]) -> dict:
    plan = dict(plan)
    plan.pop("_id", None)
    reassessment = plan.get("reassessment_date")
    overdue = bool(plan.get("status") == "active" and reassessment
                   and reassessment < _today_brt().isoformat())
    plan["reassessment_overdue"] = overdue
    plan["reassessment_days_overdue"] = (
        (_today_brt() - date.fromisoformat(reassessment)).days if overdue else 0)
    view_goals = []
    for goal in goals:
        g = dict(goal)
        g.pop("_id", None)
        deadline = g.get("deadline")
        g["deadline_overdue"] = bool(g.get("status") == "active" and deadline
                                     and deadline < _today_brt().isoformat())
        view_goals.append(g)
    plan["goals"] = view_goals
    return plan

async def _get_plan(user: User, plan_id: str) -> dict:
    plan = await core.db.therapeutic_plans.find_one(
        tenant_filter(user, {"plan_id": plan_id}))
    if not plan:
        raise HTTPException(status_code=404, detail="Plano terapêutico não encontrado.")
    return plan

# ==========================================
# 5. ROTAS — CONSENTIMENTOS
# ==========================================
@clinical_router.get("/consents/templates")
async def list_consent_templates(user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "secretary", "patient")
    return [consent_template_payload(t) for t in CONSENT_TEMPLATES]

@clinical_router.get("/patients/{patient_id}/consents")
async def list_patient_consents(patient_id: str, user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "secretary", "patient")
    await verify_patient_ownership(patient_id, user)
    docs = await core.db.consents.find(
        tenant_filter(user, {"patient_id": patient_id})).sort("accepted_at", -1).to_list(200)
    consents = [_clean(d) for d in docs]
    summary = {}
    for consent_type in CONSENT_TEMPLATES:
        latest = next((c for c in consents if c["consent_type"] == consent_type), None)
        summary[consent_type] = {
            "status": latest["status"] if latest else "never_accepted",
            "latest_consent_id": latest["consent_id"] if latest else None,
            "accepted_at": latest.get("accepted_at") if latest else None,
            "template_version": latest.get("template_version") if latest else None,
            "current_template_version": CONSENT_TEMPLATE_VERSION,
            "needs_new_acceptance": bool(
                latest and latest["status"] == "active"
                and latest.get("template_version") != CONSENT_TEMPLATE_VERSION),
        }
    return {"patient_id": patient_id, "summary": summary, "consents": consents,
            "templates": [consent_template_payload(t) for t in CONSENT_TEMPLATES]}

@clinical_router.post("/patients/{patient_id}/consents", status_code=201)
async def accept_consent(patient_id: str, payload: ConsentAccept, request: Request,
                         user: User = Depends(get_current_user)):
    # Paciente/responsável aceita pelo portal; profissional registra aceite
    # colhido presencialmente (channel distingue os dois casos).
    require_roles(user, "doctor", "patient")
    await verify_patient_ownership(patient_id, user)
    if payload.template_version and payload.template_version != CONSENT_TEMPLATE_VERSION:
        raise HTTPException(
            status_code=409,
            detail="O texto do termo foi atualizado. Recarregue e leia a versão atual antes de aceitar.")
    tpl = consent_template_payload(payload.consent_type)
    doc = {
        "consent_id": f"con_{uuid.uuid4().hex[:12]}",
        "patient_id": patient_id,
        "consent_type": payload.consent_type,
        "title": tpl["title"],
        "template_version": tpl["version"],
        "text_hash": tpl["text_hash"],
        "is_draft_minuta": True,
        "status": "active",
        "accepted_by_role": payload.accepted_by_role,
        "accepted_by_name": payload.accepted_by_name,
        "relationship": payload.relationship,
        "scope_notes": payload.scope_notes,
        "channel": "portal" if user.role == "patient" else "presencial_registrado_pelo_profissional",
        "registered_by_user_id": user.user_id,
        "registered_by_role": user.role,
        "accepted_at": _now_iso(),
        "ip_address": _client_ip(request),
        "user_agent": request.headers.get("user-agent"),
        "revoked_at": None,
        "revoked_by_user_id": None,
        "revocation_reason": None,
    }
    stamp_tenant(doc, user)
    await core.db.consents.insert_one(doc)
    await log_audit_access(
        user, "CONSENTIMENTO_ACEITO", patient_id,
        custom_description=(f"Consentimento '{tpl['title']}' aceito por "
                            f"{payload.accepted_by_name} ({payload.accepted_by_role}), "
                            f"versão {tpl['version']}."))
    return _clean(doc)

@clinical_router.post("/patients/{patient_id}/consents/{consent_id}/revoke")
async def revoke_consent(patient_id: str, consent_id: str, payload: ConsentRevoke,
                         request: Request, user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "patient")
    await verify_patient_ownership(patient_id, user)
    doc = await core.db.consents.find_one(
        tenant_filter(user, {"patient_id": patient_id, "consent_id": consent_id}))
    if not doc:
        raise HTTPException(status_code=404, detail="Consentimento não encontrado.")
    if doc.get("status") != "active":
        raise HTTPException(status_code=409, detail="Este consentimento já foi revogado.")
    updates = {
        "status": "revoked",
        "revoked_at": _now_iso(),
        "revoked_by_user_id": user.user_id,
        "revoked_by_role": user.role,
        "revocation_reason": payload.reason,
        "revocation_ip_address": _client_ip(request),
        "revocation_user_agent": request.headers.get("user-agent"),
    }
    await core.db.consents.update_one(
        tenant_filter(user, {"patient_id": patient_id, "consent_id": consent_id}),
        {"$set": updates})
    doc.update(updates)
    await log_audit_access(
        user, "CONSENTIMENTO_REVOGADO", patient_id,
        custom_description=f"Consentimento '{doc.get('title')}' revogado.")
    return _clean(doc)

# ==========================================
# 6. ROTAS — PLANO TERAPÊUTICO MENSURÁVEL
# (objetivos escritos pelo profissional; sem sugestão automática)
# ==========================================
@clinical_router.get("/patients/{patient_id}/therapeutic-plans")
async def list_therapeutic_plans(patient_id: str, user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "patient")
    await verify_patient_ownership(patient_id, user)
    plans = await core.db.therapeutic_plans.find(
        tenant_filter(user, {"patient_id": patient_id})).sort("created_at", -1).to_list(100)
    result = []
    for plan in plans:
        goals = await core.db.therapeutic_goals.find(
            tenant_filter(user, {"plan_id": plan["plan_id"]})).sort("created_at", 1).to_list(200)
        result.append(_plan_view(plan, goals))
    return result

@clinical_router.post("/therapeutic-plans", status_code=201)
async def create_therapeutic_plan(payload: TherapeuticPlanCreate,
                                  user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    await verify_patient_ownership(payload.patient_id, user)
    doc = payload.model_dump()
    doc.update({"plan_id": f"plan_{uuid.uuid4().hex[:12]}",
                "author_user_id": user.user_id,
                "created_at": _now_iso(), "updated_at": _now_iso()})
    stamp_tenant(doc, user)
    await core.db.therapeutic_plans.insert_one(doc)
    await log_audit_access(user, "PLANO_TERAPEUTICO_CRIADO", payload.patient_id,
                           custom_description="Plano terapêutico criado pelo profissional.")
    return _plan_view(doc, [])

@clinical_router.patch("/therapeutic-plans/{plan_id}")
async def update_therapeutic_plan(plan_id: str, payload: TherapeuticPlanUpdate,
                                  user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    plan = await _get_plan(user, plan_id)
    updates = {k: v for k, v in payload.model_dump(exclude_unset=True).items()}
    merged = {**plan, **updates}
    if (merged.get("start_date") and merged.get("reassessment_date")
            and merged["reassessment_date"] < merged["start_date"]):
        raise HTTPException(status_code=422,
                            detail="A data de reavaliação não pode ser anterior ao início do plano.")
    updates["updated_at"] = _now_iso()
    await core.db.therapeutic_plans.update_one(
        tenant_filter(user, {"plan_id": plan_id}), {"$set": updates})
    plan.update(updates)
    goals = await core.db.therapeutic_goals.find(
        tenant_filter(user, {"plan_id": plan_id})).sort("created_at", 1).to_list(200)
    return _plan_view(plan, goals)

@clinical_router.post("/therapeutic-plans/{plan_id}/goals", status_code=201)
async def create_therapeutic_goal(plan_id: str, payload: TherapeuticGoalCreate,
                                  user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    plan = await _get_plan(user, plan_id)
    doc = payload.model_dump()
    doc.update({"goal_id": f"goal_{uuid.uuid4().hex[:12]}", "plan_id": plan_id,
                "patient_id": plan["patient_id"], "author_user_id": user.user_id,
                "created_at": _now_iso(), "updated_at": _now_iso(),
                "achieved_at": _now_iso() if payload.status == "achieved" else None})
    stamp_tenant(doc, user)
    await core.db.therapeutic_goals.insert_one(doc)
    return _clean(doc)

@clinical_router.patch("/therapeutic-plans/{plan_id}/goals/{goal_id}")
async def update_therapeutic_goal(plan_id: str, goal_id: str,
                                  payload: TherapeuticGoalUpdate,
                                  user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    await _get_plan(user, plan_id)
    goal = await core.db.therapeutic_goals.find_one(
        tenant_filter(user, {"plan_id": plan_id, "goal_id": goal_id}))
    if not goal:
        raise HTTPException(status_code=404, detail="Objetivo não encontrado.")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("status") == "achieved" and goal.get("status") != "achieved":
        updates["achieved_at"] = _now_iso()
    elif "status" in updates and updates["status"] != "achieved":
        updates["achieved_at"] = None
    updates["updated_at"] = _now_iso()
    await core.db.therapeutic_goals.update_one(
        tenant_filter(user, {"plan_id": plan_id, "goal_id": goal_id}), {"$set": updates})
    goal.update(updates)
    return _clean(goal)

@clinical_router.delete("/therapeutic-plans/{plan_id}/goals/{goal_id}")
async def delete_therapeutic_goal(plan_id: str, goal_id: str,
                                  user: User = Depends(get_current_user)):
    require_roles(user, "doctor")
    await _get_plan(user, plan_id)
    result = await core.db.therapeutic_goals.delete_one(
        tenant_filter(user, {"plan_id": plan_id, "goal_id": goal_id}))
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="Objetivo não encontrado.")
    return {"ok": True}

# ==========================================
# 7. ROTAS — ANAMNESE POR ÁREA
# ==========================================
@clinical_router.get("/anamnese/templates")
async def list_anamnese_templates(user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "patient")
    return [anamnese_template_payload(a) for a in ANAMNESE_TEMPLATES]

@clinical_router.get("/patients/{patient_id}/anamneses")
async def list_patient_anamneses(patient_id: str, user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "patient")
    await verify_patient_ownership(patient_id, user)
    docs = await core.db.anamneses.find(
        tenant_filter(user, {"patient_id": patient_id})).sort("created_at", -1).to_list(100)
    return [_clean(d) for d in docs]

@clinical_router.post("/anamneses", status_code=201)
async def create_anamnese(payload: AnamneseCreate, user: User = Depends(get_current_user)):
    # Profissional preenche na sessão; paciente/responsável pode pré-preencher
    # pelo portal (P0.7) apenas na própria ficha.
    require_roles(user, "doctor", "patient")
    await verify_patient_ownership(payload.patient_id, user)
    if user.role == "patient" and payload.filled_by == "professional":
        raise HTTPException(status_code=403,
                            detail="Paciente/responsável não pode registrar preenchimento como profissional.")
    validate_anamnese_answers(payload.area, payload.answers, payload.status)
    doc = payload.model_dump()
    doc.update({"anamnese_id": f"ana_{uuid.uuid4().hex[:12]}",
                "template_version": ANAMNESE_TEMPLATE_VERSION,
                "author_user_id": user.user_id,
                "created_at": _now_iso(), "updated_at": _now_iso()})
    stamp_tenant(doc, user)
    await core.db.anamneses.insert_one(doc)
    await log_audit_access(
        user, "ANAMNESE_REGISTRADA", payload.patient_id,
        custom_description=f"Anamnese de {ANAMNESE_TEMPLATES[payload.area]['title']} registrada ({payload.status}).")
    return _clean(doc)

@clinical_router.patch("/anamneses/{anamnese_id}")
async def update_anamnese(anamnese_id: str, payload: AnamneseUpdate,
                          user: User = Depends(get_current_user)):
    require_roles(user, "doctor", "patient")
    doc = await core.db.anamneses.find_one(
        tenant_filter(user, {"anamnese_id": anamnese_id}))
    if not doc:
        raise HTTPException(status_code=404, detail="Anamnese não encontrada.")
    await verify_patient_ownership(doc["patient_id"], user)
    updates = payload.model_dump(exclude_unset=True)
    if user.role == "patient" and updates.get("filled_by") == "professional":
        raise HTTPException(status_code=403,
                            detail="Paciente/responsável não pode registrar preenchimento como profissional.")
    answers = updates.get("answers", doc.get("answers") or {})
    status = updates.get("status", doc.get("status") or "draft")
    validate_anamnese_answers(doc["area"], answers, status)
    updates["updated_at"] = _now_iso()
    await core.db.anamneses.update_one(
        tenant_filter(user, {"anamnese_id": anamnese_id}), {"$set": updates})
    doc.update(updates)
    return _clean(doc)
