# VoxIntelligence — Brazilian legal/regulatory risks (research note, 2026-12-14)

> **Not legal advice.** This is a web-research map for product decisions. Before charging clinics/patients or processing real patient data, Willian needs a Brazilian lawyer (health + data protection) and a named DPO/encarregado to validate roles, contracts, consent texts, and the ANVISA classification of each AI/voice feature. Rules below were checked against official sources where available on 2026-12-14; council/ANPD rules change — re-check at launch.

**Assumed product:** multi-clinic SaaS for speech therapy (fonoaudiologia): scheduling/finance (Asaas), SOAP/prontuário, telehealth, patient portal, AI-generated/adapted clinical activities, acoustic voice analysis (recordings + measures), possibly physicians in some clinics.

## Executive summary — top launch blockers

1. **ANVISA SaMD boundary is the #1 product blocker.** Admin/finance, scheduling, record-keeping and telehealth plumbing are generally outside SaMD; software intended to diagnose, triage, suggest diagnosis/treatment, classify risk, or drive therapy from voice/AI analysis can be a regulated medical device (SaMD) requiring regularização before commercialization. Intended-use wording in UI/marketing matters as much as the algorithm. [3][4][5]
2. **LGPD role split must be contractual before onboarding clinics.** Clinic/therapist is normally controller of patient care data; VoxIntelligence is operator for that data, but controller for its own account, billing, security-log, support and product-analytics data. If Vox reuses clinical data to train models, benchmark across clinics, or decides purposes, it risks becoming (co-)controller with direct liability. Health/voice data are sensitive data; legitimate interest is **not** an available basis for sensitive data. [1]
3. **Do not rely on “small company” LGPD relief or on consent alone.** High-risk processing (sensitive data / children / innovative AI at scale or significantly affecting rights) can remove small-agent differentiated treatment, including the DPO waiver. Name an encarregado anyway, publish contact, do a RIPD before launch. [1][7][8][9]
4. **Prontuário cannot be deleted on normal SaaS churn.** Minimum 20 years from last record (Lei 13.787/2018); CFFa Res. 777/2025: electronic prontuário = permanent custody, eliminable only 20 years after last record; electronic entries need professional ID + electronic signature (advanced/qualified per secondary summaries of art. 6 — verify text with CRFa/lawyer). Contract must say who keeps/exports the record for 20 years if clinic or Vox shuts down. [2][11]
5. **Telehealth + recording + AI are three separate consents/authorizations**, on top of the LGPD legal basis: telessaúde consent (Lei 14.510/2022; CFFa 580/2020 TCLE in prontuário), recording/transcription consent, and specific highlighted consent for optional uses (AI training, marketing, research, sharing beyond care). Bundling them into Terms of Use is a classic failure. [10][12]
6. **Children are likely core users.** Best-interest rule, parental/guardian involvement, no dark-pattern engagement, extra care with voice recordings and AI profiling; document the legal basis per activity (ANPD Enunciado 1/2023 nuance below). [1]
7. **If physicians use it, CFM rules stack on top** — telemedicine Res. 2.314/2022 (NGS2/ICP-Brasil, platform/company registration issues) and AI Res. 2.454/2026 (in force 26 Aug 2026: physician remains responsible, risk classification, inform patient, record AI decision-support use). Selling “for clinics” without deciding physician scope is risky. [13][14]
8. **Breach clock is short:** controller notifies ANPD + affected data subjects in 3 business days from knowledge that personal data were affected (relevant-risk incidents); Vox as operator must alert clinics contractually much faster (e.g. ≤24–48h) or clinics cannot comply. [6]

---

## 1. LGPD — sensitive health data (Lei 13.709/2018)

Official text: Presidência/Planalto compilation. [1]

### 1.1 What is sensitive here
- Health data and biometric data linked to a person are **dados pessoais sensíveis** (art. 5, II). [1]
- In Vox: diagnosis, SOAP notes, therapy plan, session audio/video, voice recordings and acoustic features (jitter/shimmer/F0, intelligibility scores), AI activity performance, portal messages, guardian data, payment-linked-to-treatment data. Voice is at minimum health data in this context; if used to identify/authenticate a speaker, also biometric.
- Consequence: stricter legal bases (art. 11), higher breach relevance, RIPD/high-risk analysis, tighter sharing limits. Sharing health data between controllers for economic advantage is prohibited except health-care provision exceptions benefiting the data subject (art. 11, §§4–5) — so **selling/licensing patient datasets, ad targeting, or insurer/employer sharing is a red line** without specific legal review. [1]

### 1.2 Roles in multi-clinic tenancy (decide per data flow, not per company)
| Flow | Likely controller | Vox role | Risk note |
|---|---|---|---|
| Patient record, SOAP, telehealth, activities prescribed by therapist | Clinic / autonomous fonoaudiólogo | **Operator** (art. 5, VII; art. 39: act only on controller instructions) | DPA + subprocessor list + tenant isolation; Vox support access = processing, must be logged/authorized |
| Clinic account, SaaS billing, admin users, security logs, fraud prevention | Vox | **Controller** | Own privacy notice, legal bases (contract, legal obligation, legitimate interest for non-sensitive), DPO |
| Patient portal account where patient contracts directly with Vox / AI activities sold B2C | Vox (possibly co-controller with clinic) | Controller | CDC + direct LGPD duties to patient; do not hide behind clinic |
| Product analytics, model training, cross-clinic benchmarking, research | Whoever decides purpose — if Vox, Vox | Controller/co-controller | Needs its own art. 11 basis; anonymization claims must survive re-identification test (voice is inherently identifying) |
| Asaas payments | Clinic/Vox + Asaas per contract | Operator/controller slices | Card data should stay with PSP; finance data linked to diagnosis becomes sensitive in context |

Joint controllership and “operator that exceeds instructions becomes controller/liable” (arts. 42–45 liability regime) are fact-specific — lawyer must map each flow. Tenant isolation failure (clinic A sees clinic B patients) is both a security incident and evidence of inadequate measures (art. 46).

### 1.3 Legal bases — art. 11 only for sensitive data
Sensitive-data processing only under art. 11: **(I)** specific, highlighted consent for specific purposes; or **(II)** without consent: legal/regulatory obligation; public policy; research (anonymized whenever possible); regular exercise of rights in proceedings; protection of life; **tutela da saúde, exclusively in procedures by health professionals/services/authorities (II, f)**; fraud prevention/security of identification/authentication systems. [1]

Practical mapping (to validate):
- Core care record/telehealth/therapist-prescribed activities: usually **tutela da saúde (art. 11, II, f)** by the clinic as controller + contract/legal obligation for non-sensitive slices. Do **not** make care conditional on marketing/training consent.
- Recording sessions, AI transcription/analysis beyond what is necessary for care, sharing with family/school/other professionals, testimonials/photos: **specific highlighted consent (art. 11, I)** or another clear basis; revocable, granular, logged (who/when/text version).
- Model training / product improvement with identifiable voice/notes: **not** covered by tutela da saúde for Vox's own purpose. Default: **off**. Only with specific consent or truly anonymized data (art. 12) + RIPD + ethics review if research.
- Legitimate interest (art. 7, IX) and contract (art. 7, V) do **not** authorize sensitive data by themselves.
- Consent quality: free, informed, unequivocal, specific purpose (art. 5, XII; art. 8); generic/authorizations bundled in adhesion terms are vulnerable; burden of proof on controller; revocation must be free/easy and propagate to processors.

### 1.4 Children/adolescents (art. 14)
Processing must be in the child's/adolescent's **best interest**. Art. 14, §1 requires specific highlighted consent of at least one parent/guardian for children; ANPD Enunciado CD/ANPD 1/2023 clarifies other art. 7/11 bases can apply where appropriate, with best interest prevailing and documented case-by-case. [1] Product implications: guardian account + child profile separation, age-appropriate transparency, no behavioral advertising/profiling, careful school/family sharing permissions, retention/deletion when patient reaches majority (contract/policy decision), safeguarding escalation paths. Speech therapy skews pediatric — treat this as core, not edge case.

### 1.5 Automated decisions / AI recommendations (art. 20)
Data subject may request review of decisions taken **solely** by automated processing affecting their interests, and clear information on criteria/procedures (trade secrets preserved). [1] Keep a qualified professional in the loop for diagnosis, discharge, therapy progression, risk flags; log AI inputs/outputs/model version/professional override; provide explanation + human-review channel in portal. “AI decided” must never be the final clinical actor — also a CFFa/CFM ethics and ANVISA issue.

### 1.6 DPO/encarregado, records, RIPD
- Controller must appoint encarregado and publicly disclose identity/contact, preferably on website (LGPD art. 41). ANPD Res. 18/2024: formal written dated/signed appointment, named substitute, public clear contact on site, no conflict of interest; operator appointment is optional but good practice — for Vox, appoint anyway because it is controller for its own data and clinics will demand a contact. [8]
- Small-agent relief (Res. 2/2022) can waive encarregado for small agents **not** doing high-risk processing; high risk = ≥1 general criterion (large scale **or** significant effect on rights) **+** ≥1 specific criterion (emerging tech, solely-automated decisions, sensitive data, or data of children/adolescents/elderly). A multi-clinic AI voice platform will plausibly meet this as it scales — **do not design around the waiver**. [7]
- Maintain processing records (art. 37, ROPA) for controller and operator activities.
- **RIPD** (art. 5, XVII; art. 38): ANPD may require it; ANPD guidance recommends preparing it **before** high-risk processing, covering data types, methodology/security, safeguards/mitigation. For Vox, a pre-launch RIPD (plus AI/voice annex) is effectively a launch gate and sales asset. [9]
- Privacy by design/default (art. 46, §2 logic + principles art. 6: purpose, adequacy, necessity/minimization, transparency, security, prevention, accountability).

### 1.7 Security (art. 46) — what “adequate” looks like for this product
LGPD does not list controls; ANPD/courts judge proportionality. Minimum credible baseline for sensitive multi-tenant health SaaS: encryption in transit/at rest, tenant isolation tests, MFA for professionals/admins, least-privilege RBAC, audit logs of record access/export/support impersonation, signed URLs/short-lived media links, backups + restore tests, vulnerability management/pentest, secrets management, session controls, anti-enumeration on portal, secure deletion, vendor security review. Voice files and exports are crown jewels. Professional secrecy duties also apply via council ethics codes.

### 1.8 Breach notification (art. 48 + Res. CD/ANPD 15/2024)
Controller must notify ANPD and affected data subjects of incidents that may cause relevant risk/harm. Res. 15/2024: **3 business days** from controller knowledge that personal data were affected (preliminary notice can be complemented within 20 business days); same 3-day clock to data subjects; keep records of **all** incidents ≥5 years. Sensitive/children/financial/authentication/large-scale data are relevant-risk criteria. [6] Contracts must oblige Vox (operator) and subprocessors to notify controllers immediately/within a short fixed window, preserve evidence, and assist — otherwise clinics miss the legal clock. Pre-register/know the SEI-ANPD filing path and templates before an incident.

### 1.9 Patient rights (arts. 18–22) vs. prontuário retention
Rights: confirmation/access, correction, anonymization/blocking/deletion of unnecessary/excessive/non-compliant data, portability (regulated), deletion of consent-based data, information on sharing, revocation, review of automated decisions; access in simplified form immediately or complete declaration within 15 days (art. 19, subject to small-agent extensions where applicable). [1]
Limits: deletion does **not** override legal retention (prontuário 20 years, fiscal records, Marco Civil logs) — respond with partial fulfillment + legal ground, restrict processing to retention purpose, and stop optional uses. Portal should expose export/access request, consent management, and correction-request flows routed to the clinic-controller, with Vox assisting as operator.

### 1.10 Processors, subprocessors, AI providers, international transfer
- Every vendor touching patient data (cloud, DB, storage, video, transcription, LLM/AI, email/SMS/WhatsApp, analytics, support tools, Asaas) needs: DPA/operator clauses, purpose limitation, confidentiality, security measures, subprocessor authorization + change notice, incident notice window, return/deletion at end, audit/evidence, prohibition on training on customer data (verify provider terms — many consumer AI tiers train/retain; use enterprise/no-train configs).
- **International transfer** (arts. 33–36): allowed only under a valid mechanism — adequacy decision, ANPD standard contractual clauses (Res. CD/ANPD 19/2024, Annex II adopted integrally without alteration), approved specific clauses/global corporate rules, specific highlighted consent with information on international nature, etc. [15] Remote support access from abroad and foreign-hosted AI inference can be transfers. Prefer Brazil-region hosting/inference where feasible; otherwise map each transfer, execute SCCs, disclose in notices, and give data subjects clause access on request.
- Transfer mechanism ≠ legal basis: still need art. 11 basis for sensitive data.
- Sanctions exposure (art. 52): warning, fine up to 2% of Brazil revenue capped at R$50M per infraction, daily fine, publicization, blocking/deletion, suspension/prohibition of processing — plus civil liability and council/consumer claims. [1]

### 1.11 Retention matrix (starting point — lawyer/accountant to finalize)
| Data | Keep | Then |
|---|---|---|
| Prontuário (SOAP, plans, laudos, TCLE, telehealth record) | ≥20 years from last record [2][11] | Eliminate securely or return to patient; document |
| Session recordings / voice samples that are part of prontuário | Same as prontuário if clinically filed; otherwise shortest necessary + consent terms | Delete/anonymize; do not keep “just in case” for training |
| AI prompts/outputs filed in record | With prontuário; raw vendor logs minimized | Vendor deletion + internal log policy |
| Access logs (Marco Civil) | 6 months minimum for application access logs (see §6); security/audit logs per risk/policy | Delete/aggregate |
| Incident records | ≥5 years [6] | Review/delete |
| Billing/fiscal (Asaas, NF) | Per tax/commercial law (accountant) | — |
| Marketing leads/consents | Until revocation/purpose end + proof retention | Delete/suppress |

---

## 2. CFFa — telefonoaudiologia + prontuário

- **Res. CFFa 580/2020** regulates Telefonoaudiologia (sync/async/hybrid): teleconsulta, teleinterconsulta, teleconsultoria, telemonitoramento, interpretive services/second opinion; professional freedom to require in-person care; identify self with full name + professional registration; adequate face-to-face (audio/video equivalent) evaluation before diagnosing/treating; record teleconsulta/teleinterconsulta/telemonitoramento in prontuário; service within national territory under the resolution. Secondary summaries add: declaration to CRFa of training/experience, physical address in initial contract, signed TCLE filed in prontuário describing services, differences/limitations vs in-person, data/image storage, tech-failure plan, responsibilities (verify current text incl. Res. 615/2021 amendments with CRFa). [12]
- **Lei 14.510/2022** (telessaúde, all regulated health professions): professional autonomy, free/informed patient consent, right to refuse telehealth and get in-person care, confidentiality, digital responsibility; must obey Marco Civil, Ato Médico, LGPD, CDC, and Lei do Prontuário Eletrônico where applicable; federal councils set ethics rules; no secondary registration for exclusively-telehealth practice in another jurisdiction. [10]
- **Res. CFFa 777/2025** (prontuário fonoaudiológico, physical/electronic, digitalization, informatized systems): professional must not delegate own prescriptions/notes; legible clear notes with professional identification; electronic prontuário: name, profession, CRFa number, electronic signature; custodian protects against unauthorized access; physical ≥20 years after last record; electronic permanent custody, eliminable 20 years after last record, storage kept technologically updated; minimum opening/first/subsequent record content incl. date/time and platform used for remote care, procedures/evolution, tests, absences. Verify signature level (advanced/qualified) and full text on CFFa/DOU before promising compliance. [11]
- Product duties: verify CRFa registration of professionals, show name/registration/address to patient, TCLE workflow + versioning, platform identification in each remote record, facilitator (family/teacher/caregiver) presence logging, in-person referral flag, no AI auto-signing in professional's name.
- Also check: Código de Ética da Fonoaudiologia (advertising, secrecy, records, AI/social media), clinic licensing/alvará sanitário, responsável técnico requirements, and whether Vox itself (if it intermediates care or employs therapists) needs CRFa company registration — fact-specific, lawyer/CRFa question. Do not market diagnosis/cure promises.

## 3. ANVISA — SaMD boundary (RDC 657/2022)

RDC 657/2022 governs regularização of Software as a Medical Device. SaMD = software meeting the medical-device definition, intended for one/more medical indications, without being part of device hardware — expressly including subscription/centrally-hosted SaaS. **Excluded:** wellness software; products on ANVISA non-regulated list; software used **exclusively** for administrative/financial management in health services; demographic/epidemiological processing without clinical diagnostic/therapeutic purpose; embedded software. [3][4] ANVISA Q&A (Sep 2022, summarized in secondary sources): electronic record that only registers/displays is not SaMD; scheduling/communication/telemedicine platform is not SaMD even with images/exams in record; it becomes SaMD when adding automatic diagnosis, triage, diagnostic suggestion, treatment suggestion; using AI/ML alone is not determinative — **intended use** is. [5]

| Vox feature | Likely side of line | Why / caution |
|---|---|---|
| Scheduling, finance/Asaas, reminders, portal messaging | Outside | Admin/financial exclusion — if truly exclusive |
| SOAP editor, templates, e-signature, record storage/export | Outside | Register/display only |
| Telehealth video, file sharing | Outside | Communication platform; recording/transcription for record-keeping similar |
| AI scribe: transcribe + organize what professional said into SOAP draft for review/sign | Probably outside, if purely documentary | Must not add diagnoses/recommendations not stated; professional reviews/signs |
| Therapist selects activities from library; patient does exercises; scores shown to therapist | Borderline | Generic educational/rehabilitation content vs prescribed therapy; claims + adaptivity matter |
| AI generates/adapts therapy plan, progression, discharge readiness from patient data | **SaMD risk** | Treatment suggestion/decision support |
| Acoustic analysis reporting measures (F0, jitter) with reference ranges/interpretation | **SaMD risk** | Measurement + clinical interpretation for diagnosis/monitoring; raw recording playback alone is lower risk |
| Voice-based screening: “possible dysphonia / refer to ENT”, risk score, triage priority | **SaMD** | Diagnosis/triage suggestion |
| AI chat answering patient clinical questions, symptom checker | **SaMD + professional-practice risk** | Avoid in v1 or fence to admin/education with escalation |

If SaMD: classification under device rules (RDC 751/2022 successor framework to RDC 185/2001), regularização (notification/registration by class), labeling/instructions, quality/lifecycle, post-market surveillance, change control for model updates — a major timeline/cost item, and commercialization before regularização is the violation. In-house exemption (classes I–II, exclusive internal use) does **not** help a SaaS sold to clinics. [3]
**Launch strategy options:** (a) v1 fenced as non-SaMD (admin + record + telehealth + documentary AI + therapist-chosen activities, no diagnostic/therapeutic inference, marketing disciplined); (b) pursue ANVISA consultation/classification for voice/AI modules before selling them; (c) partner/white-label an already-regularized SaMD. Get a written regulatory opinion per feature + intended-use statement; do not let sales copy (“detecta distúrbios”, “diagnóstico por voz”) create a SaMD by claim.

## 4. CFM — only if physicians are users/providers

- **Res. CFM 2.314/2022 (telemedicina):** record in prontuário/SRES meeting **NGS2** in ICP-Brasil pattern or other legally accepted standard; patient consent for telemedicine + data/image transmission filed in record; remote reports/prescriptions need physician ID/CRM/address, patient ID/location, date/time, ICP-Brasil digital signature, telemedicine modality note; platforms/legal entities providing telemedicine/communication/archiving may need Brazil headquarters + CRM registration with physician technical responsible — check applicability to a pure SaaS vendor vs care intermediary. [13]
- **Res. CFM 2.454/2026 (AI in medicine, published 27 Feb 2026, in force 26 Aug 2026):** AI as support, physician retains final responsibility; preliminary risk assessment and classification (low/medium/high/unacceptable) informed to user; inform/explain AI use to patient; record AI decision-support use in prontuário; governance/audit/monitoring/training duties for institutions/physicians developing or contracting AI. [14] If Vox sells to physician-led clinics, expect procurement to demand risk classification, validation evidence, transparency docs, and audit logs.
- Ato Médico (Lei 12.842/2013) boundaries: fonoaudiologia scope vs medical diagnosis/prescription — AI must not blur who diagnoses what.

## 5. Prontuário, signature, ICP-Brasil (Lei 13.787/2018)

Lei 13.787/2018 + LGPD govern digitalization and informatized systems for patient records: integrity, authenticity, confidentiality; digitalization uses ICP-Brasil certificate or other legally accepted standard; storage protected against unauthorized access/use/alteration/reproduction/destruction; elimination only after minimum **20 years from last record** (paper, digitized, and born-electronic records), or return to patient; differentiated periods may be set by regulation. [2]
- Distinguish: (i) digitizing paper then destroying originals (ICP-Brasil + review commission formalities) vs (ii) born-electronic notes signed by professional (CFFa 777 electronic signature; CFM NGS2/ICP-Brasil for physicians). A simple login + “sign” click may not suffice for all document types (prescriptions, atestados, laudos have stricter rules — Lei 14.063/2020 signature levels). Design for qualified/advanced signature integration and immutable audit trail (hash, timestamp, signer ID, version history; corrections as addenda, never silent overwrite).
- Exit/portability: clinic must be able to export complete prontuário in usable format during and after contract; Vox must not hold records hostage for unpaid SaaS fees. Escrow/long-term archive plan if Vox closes.

## 6. Marco Civil da Internet (Lei 12.965/2014)

Application providers organized professionally/for economic purposes must keep **application access logs** (date/time of use from an IP) under secrecy in controlled secure environment for **6 months** (art. 15); disclosure generally requires court order; retention can be extended by precautionary request; user rights include privacy, data protection, and deletion of provided personal data at relationship end subject to mandatory retention (art. 7). Do not log content/clinical data into access logs; separate security logs, protect and time-limit them; have a law-enforcement/court-order handling procedure (verify order, minimize disclosure, notify clinic unless prohibited).

## 7. CDC, SaaS contracts, Asaas payments

- Clinics buying SaaS as business input: primarily Civil Code/contract law, but CDC can apply where clinic is final consumer/vulnerable (small autonomous professionals) and **patients are consumers** of clinic (and of Vox if B2C portal/AI sold directly). Telessaúde law expressly invokes CDC. [10]
- E-commerce (Decreto 7.962/2013) + CDC art. 49: clear supplier ID/CNPJ/address, essential characteristics, total price/fees, contract summary, error-correction, support channel, and **7-day withdrawal right** for off-premises/online contracting with immediate refund — design signup/cancel/refund flows accordingly; clauses waiving it are void. Abusive-clause risk (CDC art. 51): unilateral changes, disproportionate liability caps for health-data harm, auto-renewal traps, record hostage, forced arbitration/venue far from consumer.
- SaaS contract stack: Terms, DPA (LGPD roles/subprocessors/SCC), SLA/support, security exhibit, AI-use exhibit (intended use, human oversight, no-training, model change notice), prontuário custody/export/exit exhibit, price/adjustment/cancellation, liability/insurance. Marketing claims = offer binding under CDC (arts. 30–35): no unvalidated efficacy/diagnosis claims.
- Asaas/payments: use PSP checkout/tokenization (never store card PAN/CVV), KYC/anti-fraud, chargeback/refund/boleto/Pix reconciliation, split/marketplace rules if Vox intermediates clinic-patient payments (who is seller, tax/NF-e/NFS-e, withholding — accountant), transparent fees, dunning that never blocks patient record access in a way that harms care. If Vox holds third-party funds beyond PSP split, payment-institution/BCB analysis needed — avoid.
- Also: consumer SAC/support records, accessibility of checkout, Portuguese-language contracts/notices.

## 8. Accessibility — LBI (Lei 13.146/2015)

Art. 63: accessibility is mandatory on websites maintained by companies headquartered/represented in Brazil, per international best practices/guidelines, with accessibility symbol in prominence. No single sanction/technical standard in the article itself; WCAG 2.2 AA and ABNT NBR 17225:2025 are the practical benchmarks. For a speech/hearing/communication product, accessibility is also clinical safety: captions/transcripts for telehealth and activities, keyboard/screen-reader operability, contrast, adjustable timing, plain language, alternatives to voice-only tasks (patients may have voice/speech impairments), guardian-assisted modes. Budget WCAG audit before public launch; document conformance + feedback channel.

## 9. AI-specific horizon

No general Brazilian AI statute in force as of late Nov/Dec 2026: PL 2338/2023 passed Senate (Dec 2024) and was awaiting rapporteur opinion in the Chamber special commission in Nov 2026 — **not law**, do not cite as obligation, but design toward risk-based duties (impact assessment, transparency, human oversight, bias/validation) since health AI is treated as high-risk in the bill and already governed today by LGPD + ANVISA + council rules. [16] Validate AI clinically (population, Portuguese/Brazilian speech varieties, children, comorbidities), monitor drift/bias, version models, keep human override, disclose AI involvement to patients/professionals.

---

## Launch gates (P0 = before real patient data / charging)

**P0**
- [ ] Lawyer + encarregado named; LGPD flow map (controller/operator per flow), ROPA, RIPD, privacy notices (clinic, professional, patient/guardian), DPA + subprocessor list + SCCs where needed.
- [ ] Written ANVISA intended-use opinion per AI/voice feature; v1 scope fenced or regularização path/timeline decided; marketing claims reviewed.
- [ ] Consent architecture: telessaúde TCLE, recording/transcription, optional AI/training/marketing — separate, versioned, revocable, filed in prontuário.
- [ ] Prontuário compliance: CFFa 777 fields, e-signature level, immutable audit, 20-year custody/export/exit contract, backup/restore proof.
- [ ] Security baseline + tenant-isolation test + incident response plan with 3-business-day clock, operator→clinic alert SLA, templates, SEI-ANPD path.
- [ ] Contracts: SaaS terms, DPA, AI exhibit, SLA, CDC/e-commerce flows (7-day withdrawal, cancel/refund), Asaas seller/tax setup.
- [ ] Children/guardian flows + best-interest assessment; professional CRFa verification; in-person escalation.

**P1 (before scale / physician clinics / B2C)**
- [ ] CFM 2.314/2022 + 2.454/2026 gap analysis if physicians; AI risk classification + validation dossier.
- [ ] WCAG 2.2 AA / NBR 17225 audit + accessibility statement/symbol.
- [ ] Pentest, vendor security reviews, insurance (cyber/professional liability), model bias/drift monitoring.
- [ ] ANVISA consultation filing for borderline modules; council (CRFa/CRM) company-registration analysis.

## Questions for lawyer/DPO/regulatory consultant
1. Per-flow controller/operator/co-controller map, esp. portal B2C, analytics, training, support access?
2. Is tutela da saúde sufficient for each AI/voice processing, or is specific consent required?
3. SaMD classification + class for acoustic measures, adaptive activities, AI recommendations — and exact intended-use wording that keeps v1 non-SaMD?
4. CFFa 777 signature level in practice; CRFa company registration for Vox/clinics; responsável técnico?
5. If physicians join: CRM platform registration, NGS2 certification need, CFM AI governance evidence pack?
6. International transfer mechanism for each AI/cloud vendor; Brazil-region alternatives?
7. 20-year archive: who pays/holds if clinic churns or Vox closes; export format?
8. Asaas split model: seller of record, taxes, refunds/chargebacks, CDC withdrawal handling?

## Sources
[1] Lei 13.709/2018 (LGPD), Presidência da República — https://portaldalegislacao.presidencia.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm
[2] Lei 13.787/2018 (prontuário), Presidência da República — https://portaldalegislacao.presidencia.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13787.htm
[3] ANVISA RDC 657/2022 (SaMD), text via SES Sorocaba — https://estante-ses.sorocaba.sp.gov.br/attachments/960?open=true
[4] ANVISA, Produtos não regularizados como dispositivos médicos — https://www.gov.br/anvisa/pt-br/setorregulado/regularizacao/produtos-para-saude/produtos-nao-regulados
[5] ANVISA Q&A RDC 657/2022 as summarized (secondary) — https://cliniqmais.com/blog/software-como-dispositivo-medico-quando-a-ia-precisa-de-registro-na-anvisa
[6] Res. CD/ANPD 15/2024 incident rules (secondary summaries of official text) — https://www.memphisnetwork.com.br/incidente-de-seguranca-e-anpd-prazos-e-o-que-o-plano-precisa-ter/ ; https://www7.serpro.gov.br/menu/noticias/noticias-2025/incidentes-seguranca-dados-pessoais
[7] Res. CD/ANPD 2/2022 small agents/high risk (DOU text) — https://grauna.org.br/wayback/httpswwwpalmaresgovbr_public/20220707184053mp_/https://www.palmares.gov.br/wp-content/uploads/2010/11/resolucao-CD-ANPD-n2-2022.pdf
[8] Res. CD/ANPD 18/2024 encarregado (DOU text) — https://unygov.com.br/storage/materials/RESOLUÇÃO CD_ANPD Nº 18, DE 16 DE JULHO DE 2024 - RESOLUÇÃO CD_ANPD Nº 18 - Encarregado de Proteção de Dados .pdf
[9] ANPD, RIPD Q&A — https://www.gov.br/anpd/pt-br/canais_atendimento/agente-de-tratamento/relatorio-de-impacto-a-protecao-de-dados-pessoais-ripd/relatorio-de-impacto-a-protecao-de-dados-pessoais?ref=segurancadigital.digitalpress.blog
[10] Lei 14.510/2022 (telessaúde), Planalto — https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2022/lei/l14510.htm
[11] Res. CFFa 777/2025 prontuário (DOU text via secondary host + summary) — https://mail.grsorganizacoes.com.br/s-n/noticias-descricao.php?id_=OTQ2NzU1MDE3MjQ=&o=fc9dc22ccbf2965c1a1d85a3cbd28b7350bdb810c1e057a784da89fe6bfb769aa23f5bc5b4ddf58276c13c4cb08b499dc9277c4de4570429963e77e6e9ebfc84 ; https://ordexa.com.br/prontuario-fonoaudiologia-o-que-registrar
[12] Res. CFFa 580/2020 Telefonoaudiologia (DOU) — https://pesquisa.in.gov.br/imprensa/servlet/INPDFViewer?jornal=515&pagina=131&data=25/08/2020&captchafield=firstAccess
[13] Res. CFM 2.314/2022 telemedicina — https://sistemas.cfm.org.br/normas/arquivos/resolucoes/BR/2022/2314_2022.pdf
[14] Res. CFM 2.454/2026 IA na medicina — https://sistemas.cfm.org.br/normas/arquivos/resolucoes/BR/2026/2454_2026.pdf
[15] Res. CD/ANPD 19/2024 transferência internacional / cláusulas-padrão — https://www.gov.br/anpd/pt-br/acesso-a-informacao/institucional/atos-normativos/regulamentacoes_anpd/resolucao-cd-anpd-no-19-de-23-de-agosto-de-2024
[16] PL 2338/2023 status, Nov 2026 (secondary) — https://tworockstecnologia.com/blog/pl-2338

*Other laws cited by article without URL (official Planalto text to be pulled by counsel): Lei 12.965/2014 (Marco Civil) art. 15; Lei 8.078/1990 (CDC) arts. 30–35, 49, 51; Decreto 7.962/2013; Lei 13.146/2015 (LBI) art. 63; Lei 14.063/2020 (assinaturas); Lei 12.842/2013 (Ato Médico).*
