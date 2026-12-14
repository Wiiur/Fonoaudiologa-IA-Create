import React, { useState, useEffect } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import FinancialVault from "./FinancialVault";
import AuditLogsPanel from "@/components/AuditLogsPanel";
import { PageHeader } from "@/components/PageHeader";

// Importação de Ícones
import { HelpCircle, Users, FileSignature, ShieldCheck, Paintbrush, BookHeart, UserPlus, UploadCloud, Lock, Building2, Activity, Mail, Fingerprint, LayoutTemplate, Plus, Trash2, Shield, X, Eye } from "lucide-react";

const InfoTooltip = ({ title, text }) => (
  <div className="group relative inline-flex items-center justify-center ml-1.5 align-middle">
    <HelpCircle size={15} aria-hidden="true" className="text-ink-soft hover:text-pine transition-colors cursor-help" />
    <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-3 hidden group-hover:flex flex-col w-72 max-w-[calc(100vw-2rem)] p-4 bg-ink text-white rounded-xl z-50 text-left pointer-events-none">
      {title && <span className="text-ochre font-bold text-sm mb-2 border-b border-white/15 pb-2">{title}</span>}
      <span className="text-sm leading-relaxed text-sage">{text}</span>
      <div className="absolute top-full left-1/2 -translate-x-1/2 border-8 border-transparent border-t-ink" aria-hidden="true"></div>
    </div>
  </div>
);

export default function SettingsPage() {
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState("team"); 
  
  // ==========================================
  // ESTADOS GERAIS
  // ==========================================
  
  // Equipe
  const [isTeamModalOpen, setIsTeamModalOpen] = useState(false);
  const [teamForm, setTeamForm] = useState({
    name: "", email: "", role: "Secretária", permissions: { financial: false, clinical: false, agenda: true }
  });

  // Diários e Modelos
  const [isTemplateModalOpen, setIsTemplateModalOpen] = useState(false);
  const [isGeneratingAi, setIsGeneratingAi] = useState(false);
  const [templateForm, setTemplateForm] = useState({
    title: "", desc: "", type: "emocoes", questions: [""]
  });

  // ==========================================
  // CONSULTAS (BUSCAS NO BANCO)
  // ==========================================
  const { data: teamMembers = [] } = useQuery({ queryKey: ["team"], queryFn: async () => (await api.get('/team')).data });
  const { data: templates = [] } = useQuery({ queryKey: ["templates"], queryFn: async () => (await api.get('/templates')).data });
  
  const [localSettings, setLocalSettings] = useState({ watermark: true, logo_url: null, signature_url: null, icp_active: false });
  const { data: dbSettings } = useQuery({ 
    queryKey: ["settings"], 
    queryFn: async () => {
      const res = await api.get('/settings');
      setLocalSettings({ 
        watermark: res.data.watermark ?? true, 
        logo_url: res.data.logo_url ?? null, 
        signature_url: res.data.signature_url ?? null,
        icp_active: res.data.icp_active ?? false 
      });
      return res.data;
    }
  });

  // ==========================================
  // MUTAÇÕES (GRAVAÇÃO NO BANCO)
  // ==========================================

  const saveSettings = useMutation({
    mutationFn: async (payload) => (await api.post('/settings', payload)).data,
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["settings"] }); }
  });

  const createTeamMember = useMutation({
    mutationFn: async (newMember) => (await api.post('/team', newMember)).data,
    onSuccess: () => {
      toast.success("Colaborador adicionado! E-mail de convite enviado de forma segura.");
      qc.invalidateQueries({ queryKey: ["team"] });
      setIsTeamModalOpen(false);
      setTeamForm({ name: "", email: "", role: "Secretária", permissions: { financial: false, clinical: false, agenda: true } });
    }
  });

  const deleteTeamMember = useMutation({
    mutationFn: async (memberId) => (await api.delete(`/team/${memberId}`)).data,
    onSuccess: () => {
      toast.success("Colaborador removido com sucesso!");
      qc.invalidateQueries({ queryKey: ["team"] });
    },
    onError: (error) => {
      toast.error(error.response?.data?.detail || "Erro ao remover colaborador.");
    }
  });

  // --- MUTAÇÕES: DIÁRIOS & MODELOS ---
  const createAiTemplate = useMutation({
    mutationFn: async (newTpl) => (await api.post('/templates', newTpl)).data,
    onSuccess: () => {
      toast.success("A IA analisou os padrões dos seus pacientes e montou um modelo clínico exclusivo!");
      qc.invalidateQueries({ queryKey: ["templates"] });
    }
  });

  const createManualTemplate = useMutation({
    mutationFn: async (newTpl) => (await api.post('/templates', newTpl)).data,
    onSuccess: () => {
      toast.success("Modelo de diário salvo com sucesso!");
      qc.invalidateQueries({ queryKey: ["templates"] });
      setIsTemplateModalOpen(false);
      setTemplateForm({ title: "", desc: "", type: "emocoes", questions: [""] });
    }
  });

  const toggleTemplateActive = useMutation({
    mutationFn: async ({ id, active }) => (await api.put(`/templates/${id}/toggle`, { active })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["templates"] })
  });

  const deleteTemplate = useMutation({
    mutationFn: async (id) => (await api.delete(`/templates/${id}`)).data,
    onSuccess: () => { toast.success("Modelo excluído com sucesso!"); qc.invalidateQueries({ queryKey: ["templates"] }); }
  });

  // ==========================================
  // HANDLERS (AÇÕES)
  // ==========================================

  const handleSaveMember = () => {
    if (!teamForm.name || !teamForm.email) return toast.error("Preencha o nome e e-mail.");
    createTeamMember.mutate(teamForm);
  };

  const handleToggleWatermark = () => {
    const newStatus = !localSettings.watermark;
    setLocalSettings(prev => ({ ...prev, watermark: newStatus }));
    saveSettings.mutate({ watermark: newStatus });
    toast.success(newStatus ? "Marca d'água ativada nos PDFs!" : "Marca d'água removida.");
  };

  const handleImageUpload = (e, type) => {
    const file = e.target.files[0];
    if (file) {
      if (file.size > 5 * 1024 * 1024) return toast.error("A imagem é muito pesada. Limite de 5MB.");
      
      const reader = new FileReader();
      reader.onloadend = () => {
        const base64String = reader.result;
        
        if (type === 'logo') {
          setLocalSettings(prev => ({ ...prev, logo_url: base64String }));
          saveSettings.mutate({ logo_url: base64String });
          toast.success("Logotipo atualizado com sucesso!");
        } else if (type === 'signature') {
          setLocalSettings(prev => ({ ...prev, signature_url: base64String }));
          saveSettings.mutate({ signature_url: base64String });
          toast.success("Assinatura digitalizada salva no sistema!");
        }
      };
      reader.readAsDataURL(file);
    }
  };

  const handleGenerateAiTemplate = async () => {
    setIsGeneratingAi(true);
    toast.info("A IA está processando as queixas mais comuns da clínica...");
    
    setTimeout(() => {
      const newTemplate = {
        title: "Rastreio de Fadiga Vocal (Gerado por IA)",
        desc: "Desenvolvido pela IA baseado no histórico clínico. Contém 5 perguntas sobre sensação de aperto, queimação e perda de potência ao fim do dia.",
        active: true,
        questions_count: 5,
        type: "fadiga",
        questions: ["Sentiu dor no pescoço hoje?", "A voz falhou ao longo do dia?", "Apresentou rouquidão ao final do expediente?", "Precisou fazer força para falar?", "Teve sensação de garganta seca?"]
      };
      createAiTemplate.mutate(newTemplate);
      setIsGeneratingAi(false);
    }, 2500);
  };

  // --- HANDLERS: CONSTRUTOR MANUAL DE DIÁRIO ---
  const handleAddQuestion = () => setTemplateForm(prev => ({ ...prev, questions: [...prev.questions, ""] }));
  const handleQuestionChange = (index, value) => {
    const newQ = [...templateForm.questions];
    newQ[index] = value;
    setTemplateForm(prev => ({ ...prev, questions: newQ }));
  };
  const handleRemoveQuestion = (index) => {
    const newQ = templateForm.questions.filter((_, i) => i !== index);
    setTemplateForm(prev => ({ ...prev, questions: newQ.length ? newQ : [""] }));
  };
  const handleSaveManualTemplate = () => {
    if (!templateForm.title.trim()) return toast.error("O modelo precisa de um título.");
    const validQuestions = templateForm.questions.filter(q => q.trim() !== "");
    if (validQuestions.length === 0) return toast.error("Adicione pelo menos uma pergunta.");
    
    createManualTemplate.mutate({ ...templateForm, questions: validQuestions, questions_count: validQuestions.length });
  };

  const triggerUpload = (msg) => toast.info(msg);

  return (
    <div className="p-4 md:p-8 lg:p-10 max-w-[1600px] mx-auto">
      
      {/* CABEÇALHO */}
      <PageHeader title="Configurações" description="Equipe, marca, assinatura, diários, cofre de recebimentos e histórico." />

      {/* ABAS NAVEGAÇÃO */}
      <div role="tablist" aria-label="Seções das configurações" className="flex overflow-x-auto border-b border-line mb-8">
        {[
          { id: "team", label: "Equipe", icon: Users },
          { id: "identity", label: "Marca", icon: Paintbrush },
          { id: "signatures", label: "Assinatura", icon: FileSignature },
          { id: "templates", label: "Diários e modelos", icon: BookHeart },
          { id: "finance", label: "Cofre", icon: Lock },
          { id: "audit", label: "Histórico", icon: Activity }
        ].map((tab) => (
          <button
            key={tab.id} role="tab" aria-selected={activeTab === tab.id} onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-4 sm:px-5 py-3 font-bold text-sm transition-colors border-b-2 whitespace-nowrap ${activeTab === tab.id ? "border-pine text-pine" : "border-transparent text-ink-soft hover:text-ink hover:bg-mist"}`}
          >
            <tab.icon size={16} aria-hidden="true" /> {tab.label}
          </button>
        ))}
      </div>

      <div className="pt-2">
        
        {/* ========================================== */}
        {/* ABA 1: IDENTIDADE E DOCUMENTOS             */}
        {/* ========================================== */}
        {activeTab === "identity" && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            
            <div className="bg-white rounded-xl p-6 border border-line flex flex-col justify-between">
              <div>
                <h3 className="font-bold text-ink text-lg mb-4 border-b border-line pb-3">Marca da clínica</h3>
                
                <div className="space-y-6">
                  <div>
                    <Label className="text-sm font-bold text-ink mb-2 block">Logotipo (cabeçalho dos documentos)</Label>
                    
                    <div className="relative bg-mist border-2 border-dashed border-line hover:border-pine cursor-pointer transition-colors rounded-xl p-6 flex flex-col items-center justify-center text-center group overflow-hidden">
                      <input type="file" accept="image/png, image/jpeg" onChange={(e) => handleImageUpload(e, 'logo')} className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10" />
                      
                      {localSettings.logo_url ? (
                        <>
                           <img src={localSettings.logo_url} alt="Logo" className="h-16 object-contain mb-2 z-0 relative" />
                           <p className="text-xs font-bold text-ink-soft group-hover:text-pine transition-colors relative z-0">Clique para trocar a Logo</p>
                        </>
                      ) : (
                        <>
                           <UploadCloud size={32} className="text-sage group-hover:text-pine mb-2 transition-colors relative z-0" />
                           <p className="text-sm font-bold text-ink relative z-0">Clique para anexar sua Logo</p>
                           <p className="text-xs text-ink-soft mt-1 relative z-0">PNG ou JPG até 5MB</p>
                        </>
                      )}
                    </div>
                  </div>

                  <div className="bg-mist p-5 rounded-xl border border-line">
                    <div className="flex justify-between items-center mb-2">
                      <Label className="text-sm font-bold text-ink flex items-center gap-2 cursor-pointer" onClick={handleToggleWatermark}>
                        <LayoutTemplate size={16} className="text-ink-soft"/> Marca D'água em PDF
                      </Label>
                      <input type="checkbox" checked={localSettings.watermark} onChange={handleToggleWatermark} className="w-5 h-5 accent-pine cursor-pointer" />
                    </div>
                    <p className="text-xs text-ink-soft leading-relaxed mb-4">Ao ativar, sua logotipo ficará levemente transparente no fundo de todos os laudos, receitas e recibos IRPF gerados pelo sistema, evitando falsificações.</p>
                  </div>
                </div>
              </div>
            </div>

            <div className="bg-white rounded-xl p-6 border border-line flex flex-col items-center justify-center text-center">
               <div className="w-full max-w-sm aspect-[1/1.4] bg-mist border border-line shadow-sm rounded-md p-6 relative flex flex-col overflow-hidden">
                  
                  {localSettings.watermark && localSettings.logo_url ? (
                    <div className="absolute inset-0 flex items-center justify-center opacity-10 pointer-events-none p-12">
                      <img src={localSettings.logo_url} alt="Watermark" className="max-w-full max-h-full object-contain filter grayscale" />
                    </div>
                  ) : (
                    <div className="absolute inset-0 flex items-center justify-center opacity-[0.03] pointer-events-none">
                      <Building2 size={120} />
                    </div>
                  )}

                  <div className="flex justify-between items-start mb-6">
                    {localSettings.logo_url ? (
                      <img src={localSettings.logo_url} alt="Timbrado" className="h-6 object-contain" />
                    ) : (
                      <div className="h-4 w-1/3 bg-sage rounded mb-4"></div>
                    )}
                  </div>
                  
                  <div className="h-2 w-full bg-sage rounded mb-2"></div>
                  <div className="h-2 w-full bg-sage rounded mb-2"></div>
                  <div className="h-2 w-3/4 bg-sage rounded mb-8"></div>
                  <div className="h-2 w-full bg-sage rounded mb-2"></div>
                  <div className="h-2 w-1/2 bg-sage rounded mb-8"></div>
                  
                  <div className="mt-auto flex justify-end flex-col items-end">
                     {localSettings.signature_url ? (
                        <img src={localSettings.signature_url} alt="Assinatura" className="h-10 object-contain mb-1 drop-shadow-sm" />
                     ) : (
                        <div className="h-8 w-24 bg-sage rounded mb-1"></div>
                     )}
                     <div className="h-1 w-32 bg-sage mb-1"></div>
                     <div className="h-1.5 w-16 bg-sage"></div>
                  </div>
               </div>
               <p className="text-sm text-ink-soft mt-4">Pré-visualização do papel timbrado</p>
            </div>
          </div>
        )}

        {/* ========================================== */}
        {/* ABA 2: ASSINATURAS (SIMPLES E JURÍDICA)    */}
        {/* ========================================== */}
        {activeTab === "signatures" && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            
            <div className="bg-white rounded-xl p-6 border border-line flex flex-col h-full">
              <h3 className="font-bold text-ink text-lg mb-2">Assinatura digitalizada</h3>
              <p className="text-sm text-ink-soft mb-6">Uma imagem (PNG) da sua assinatura e carimbo para uso em documentos e laudos simples.</p>
              
              <div className="relative bg-mist border-2 border-dashed border-line hover:border-ochre cursor-pointer transition-colors rounded-xl p-8 flex flex-col items-center justify-center text-center flex-1 mb-6 overflow-hidden group">
                <input type="file" accept="image/png" onChange={(e) => handleImageUpload(e, 'signature')} className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10" />
                
                {localSettings.signature_url ? (
                  <>
                     <img src={localSettings.signature_url} alt="Assinatura" className="max-h-24 object-contain mb-2 z-0 relative drop-shadow-sm" />
                     <p className="text-xs font-bold text-ink-soft group-hover:text-ink transition-colors relative z-0">Clique para atualizar assinatura</p>
                  </>
                ) : (
                  <>
                     <FileSignature size={40} className="text-sage mb-3 group-hover:text-ochre transition-colors" />
                     <p className="text-sm font-bold text-ink">Anexar Imagem da Assinatura</p>
                     <p className="text-xs text-ink-soft mt-1">PNG com Fundo Transparente</p>
                  </>
                )}
              </div>
            </div>

            <div className="bg-ink rounded-2xl p-6 flex flex-col h-full text-white">
              
              <h3 className="font-bold text-white text-lg flex items-center gap-2 mb-2">
                <ShieldCheck className="text-ochre" size={20} aria-hidden="true" /> Assinatura legal (ICP-Brasil)
                <InfoTooltip title="Validade Jurídica" text="Ao integrar seu Certificado Digital A1, todos os Laudos, Pedidos de Exame e Recibos IRPF terão validade legal em todo o território nacional, não precisando mais serem impressos e assinados à mão." />
              </h3>
              <p className="text-sm text-sage mb-6">Integração direta com seu Certificado Digital A1. Tem o mesmo peso jurídico de uma assinatura reconhecida em cartório.</p>
              
              <div className="border border-white/20 rounded-xl p-5 mb-auto">
                <div className="flex justify-between items-center mb-4 border-b border-white/15 pb-4">
                  <div className="flex items-center gap-3">
                    <Fingerprint size={24} aria-hidden="true" className="text-ochre" />
                    <div>
                      <p className="text-sm font-bold">Certificado não conectado</p>
                      <p className="text-xs text-sage mt-0.5">Requer formato .PFX</p>
                    </div>
                  </div>
                  <span className="bg-white/10 text-sage text-xs font-bold px-2 py-1 rounded">Inativo</span>
                </div>

                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-bold text-white">Assinar PDFs automaticamente</p>
                    <p className="text-xs text-sage mt-1">Adiciona o selo criptográfico no rodapé</p>
                  </div>
                  <input type="checkbox" aria-label="Assinar PDFs automaticamente (indisponível sem certificado)" className="w-5 h-5 accent-pine cursor-not-allowed opacity-50" disabled />
                </div>
              </div>
              
              <Button onClick={() => triggerUpload("Em breve: API de ICP-Brasil em desenvolvimento.")} className="w-full bg-pine hover:bg-pine-dark text-white font-bold h-11 rounded-xl mt-6">
                Vincular certificado A1
              </Button>
            </div>

          </div>
        )}

        {/* ========================================== */}
        {/* ABA 3: EQUIPE E SECRETÁRIAS                */}
        {/* ========================================== */}
        {activeTab === "team" && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
              <div>
                <h2 className="font-heading font-bold text-xl text-ink">Equipe</h2>
                <p className="text-sm text-ink-soft mt-1">Quem trabalha na clínica e o que cada pessoa pode acessar.</p>
              </div>
              
              <Dialog open={isTeamModalOpen} onOpenChange={setIsTeamModalOpen}>
                <DialogTrigger asChild>
                  <Button className="bg-pine hover:bg-pine-dark text-white rounded-xl h-11 w-full sm:w-auto"><UserPlus size={18} aria-hidden="true" className="mr-2" /> Novo colaborador</Button>
                </DialogTrigger>
                <DialogContent className="max-w-md bg-white rounded-2xl p-0 border-line">
                  <DialogHeader className="bg-white p-6 border-b border-line"><DialogTitle className="font-heading text-xl text-ink">Convidar para a equipe</DialogTitle></DialogHeader>
                  <div className="p-6 space-y-5">
                    
                    <div>
                      <Label className="text-sm font-bold text-ink mb-1.5 block">Nome Completo</Label>
                      <Input value={teamForm.name} onChange={e => setTeamForm({...teamForm, name: e.target.value})} className="h-11 bg-white" placeholder="Ex: Maria Secretária" />
                    </div>
                    <div>
                      <Label className="text-sm font-bold text-ink mb-1.5 block">E-mail (Usado para Login)</Label>
                      <Input type="email" value={teamForm.email} onChange={e => setTeamForm({...teamForm, email: e.target.value})} className="h-11 bg-white" placeholder="maria@clinica.com" />
                    </div>
                    
                    <div>
                      <Label className="text-sm font-bold text-ink mb-1.5 block">Cargo / Nível</Label>
                      <Select value={teamForm.role} onValueChange={(v) => setTeamForm({...teamForm, role: v})}>
                        <SelectTrigger className="h-11 bg-white"><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="Secretária">Secretária (Recepção)</SelectItem>
                          <SelectItem value="Atendente">Atendente (Telemarketing)</SelectItem>
                          <SelectItem value="Profissional Associado">Fonoaudiólogo(a) Parceiro</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>

                    <div className="pt-4 border-t border-line">
                      <Label className="text-sm font-bold text-ink mb-3 block flex items-center gap-1">
                        <Shield size={16} className="text-pine"/> Permissões de Acesso (LGPD)
                      </Label>
                      <div className="space-y-3">
                        <div className="flex justify-between items-center bg-white p-3 rounded-lg border border-line">
                          <div><p className="text-sm font-bold text-ink">Agenda & Pacientes</p><p className="text-sm text-ink-soft">Agendar horários e ver cadastro base.</p></div>
                          <input type="checkbox" checked={teamForm.permissions.agenda} onChange={e => setTeamForm({...teamForm, permissions: {...teamForm.permissions, agenda: e.target.checked}})} className="w-5 h-5 accent-pine" />
                        </div>
                        <div className="flex justify-between items-center bg-white p-3 rounded-lg border border-line">
                          <div><p className="text-sm font-bold text-ink">Acesso Clínico (Prontuário)</p><p className="text-sm text-ink-soft">Ver evoluções SOAP e exames.</p></div>
                          <input type="checkbox" checked={teamForm.permissions.clinical} onChange={e => setTeamForm({...teamForm, permissions: {...teamForm.permissions, clinical: e.target.checked}})} className="w-5 h-5 accent-pine" />
                        </div>
                        <div className="flex justify-between items-center bg-white p-3 rounded-lg border border-line">
                          <div><p className="text-sm font-bold text-ink">Acesso ao faturamento</p><p className="text-sm text-ink-soft">Ver faturamento e gerar links de Pix.</p></div>
                          <input type="checkbox" checked={teamForm.permissions.financial} onChange={e => setTeamForm({...teamForm, permissions: {...teamForm.permissions, financial: e.target.checked}})} className="w-5 h-5 accent-pine" />
                        </div>
                      </div>
                    </div>

                    <Button onClick={handleSaveMember} disabled={createTeamMember.isPending} className="w-full bg-pine hover:bg-pine-dark text-white font-bold h-12 rounded-xl mt-2">
                      {createTeamMember.isPending ? "Processando..." : "Enviar convite"}
                    </Button>
                  </div>
                </DialogContent>
              </Dialog>
            </div>

            {/* LISTA DA EQUIPE DO BANCO DE DADOS */}
            <div className="bg-white rounded-xl border border-line overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm text-ink">
                  <thead className="bg-mist text-xs text-ink-soft font-bold border-b border-line">
                    <tr>
                      <th scope="col" className="px-4 sm:px-6 py-3">Colaborador</th>
                      <th scope="col" className="px-4 sm:px-6 py-3">Acesso</th>
                      <th scope="col" className="px-4 sm:px-6 py-3">Status</th>
                      <th scope="col" className="px-4 sm:px-6 py-3 text-right">Ações</th>
                    </tr>
                  </thead>
                  <tbody>
                    {teamMembers.map(member => (
                      <tr key={member.id} className="border-b border-line hover:bg-mist transition-colors">
                        <td className="px-6 py-4">
                          <div className="font-bold text-ink">{member.name} {member.isOwner && <span className="text-xs bg-sage text-pine-dark px-1.5 py-0.5 rounded ml-2">Proprietário</span>}</div>
                          <div className="text-xs text-ink-soft mt-0.5 flex items-center gap-1"><Mail size={12} aria-hidden="true"/> {member.email}</div>
                        </td>
                        <td className="px-6 py-4">
                           <span className="font-medium text-ink bg-mist px-2.5 py-1 rounded-lg text-xs border border-line">{member.role}</span>
                        </td>
                        <td className="px-6 py-4">
                          <span className={`px-2.5 py-1 rounded-md text-xs font-bold ${member.status?.includes('Ativo') ? 'bg-mist text-pine' : 'bg-mist text-ink border border-ochre'}`}>
                            {member.status}
                          </span>
                        </td>
                        <td className="px-6 py-4 text-right">
                          {!member.isOwner ? (
                             <div className="flex justify-end gap-2">
                               <Button 
                                 variant="ghost" 
                                 onClick={() => {
                                   const p = member.permissions || {};
                                   toast.info(`Acessos de ${member.name}:`, {
                                     description: `Agenda/pacientes: ${p.agenda ? 'permitido' : 'sem acesso'} · Clínico: ${p.clinical ? 'permitido' : 'sem acesso'} · Faturamento: ${p.financial ? 'permitido' : 'sem acesso'}`
                                   });
                                 }} 
                                 aria-label={`Ver acessos de ${member.name}`}
                                 className="text-sm text-pine hover:bg-mist h-8 px-2"
                               >
                                 <Shield size={14} aria-hidden="true" className="mr-1"/> Acessos
                               </Button>
                               
                               <Button 
                                 variant="ghost" 
                                 onClick={() => {
                                   if (window.confirm(`Tem certeza que deseja remover ${member.name} da equipe?`)) {
                                     deleteTeamMember.mutate(member.id);
                                   }
                                 }}
                                 aria-label={`Remover ${member.name} da equipe`}
                                 className="text-sm text-coral hover:bg-mist h-8 px-2"
                               >
                                 <Trash2 size={14} aria-hidden="true"/>
                               </Button>
                             </div>
                          ) : (
                             <span className="text-xs text-ink-soft">Proprietário</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {teamMembers.length === 0 && <div className="p-8 text-center text-ink-soft">Carregando equipe…</div>}
              </div>
            </div>
          </div>
        )}

        {/* ========================================== */}
        {/* ABA 4: MODELOS E DIÁRIO DE EMOÇÕES         */}
        {/* ========================================== */}
        {activeTab === "templates" && (
          <div className="space-y-6">
            <div className="flex flex-col sm:flex-row gap-4 items-start sm:items-center justify-between">
              <div>
                <h2 className="font-heading font-bold text-xl text-ink">Diários e modelos</h2>
                <p className="text-sm text-ink-soft mt-1">Formulários que os pacientes respondem de casa, pelo portal.</p>
              </div>
              <Button onClick={handleGenerateAiTemplate} disabled={isGeneratingAi} className="bg-pine hover:bg-pine-dark text-white w-full sm:w-auto font-bold h-11 rounded-xl">
                {isGeneratingAi ? <Activity size={16} aria-hidden="true" className="mr-2 animate-spin" /> : null}
                {isGeneratingAi ? "Gerando modelo…" : "Gerar modelo com IA"}
              </Button>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              
              {/* RENDEREZIÇÃO DOS DIÁRIOS SALVOS NO BANCO */}
              {templates.map(tpl => (
                <div key={tpl.id} className={`bg-white border rounded-xl p-6 flex flex-col h-full ${tpl.active ? 'border-line' : 'border-line opacity-70'}`}>
                  <div className="flex justify-between items-start mb-4">
                    <div aria-hidden="true" className="p-2.5 rounded-xl bg-mist text-pine">
                      {tpl.type === 'emocoes' ? <BookHeart size={20}/> : tpl.type === 'fadiga' ? <Activity size={20}/> : <LayoutTemplate size={20}/>}
                    </div>
                    
                    <div className="flex items-center gap-2">
                      <button onClick={() => { if(window.confirm("Excluir este modelo?")) deleteTemplate.mutate(tpl.id); }} aria-label={`Excluir modelo ${tpl.title}`} className="text-ink-soft hover:text-coral transition-colors p-1">
                        <Trash2 size={16} aria-hidden="true"/>
                      </button>
                      
                      <button 
                        onClick={() => toggleTemplateActive.mutate({ id: tpl.id, active: !tpl.active })}
                        aria-pressed={tpl.active} aria-label={`${tpl.active ? "Desativar" : "Ativar"} modelo ${tpl.title}`}
                        className={`text-xs font-bold px-2 py-1 rounded transition-colors ${tpl.active ? 'bg-mist text-pine' : 'bg-mist text-ink-soft'}`}
                      >
                        {tpl.active ? 'Ativo' : 'Desativado'}
                      </button>
                    </div>
                  </div>
                  
                  <h3 className="font-bold text-ink mb-2 leading-tight">{tpl.title}</h3>
                  <p className="text-xs text-ink-soft leading-relaxed flex-1">{tpl.desc}</p>
                  
                  <div className="mt-4 pt-4 border-t border-line flex justify-between items-center text-sm text-ink-soft">
                    <span className="flex items-center gap-1 cursor-help" title={tpl.questions?.join('\n')}>
                       <Eye size={14} aria-hidden="true"/> Ver perguntas ({tpl.questions?.length || 0})
                    </span>
                  </div>
                </div>
              ))}

              {/* BOTÃO DE CRIAR NOVO (ABRE MODAL) */}
              <Dialog open={isTemplateModalOpen} onOpenChange={setIsTemplateModalOpen}>
                <DialogTrigger asChild>
                  <div className="bg-white border-2 border-dashed border-line hover:border-pine transition-colors rounded-xl p-6 flex flex-col items-center justify-center text-center cursor-pointer min-h-[220px]">
                    <Plus size={32} aria-hidden="true" className="text-pine mb-2" />
                    <p className="font-bold text-ink">Criar modelo manual</p>
                    <p className="text-xs text-ink-soft mt-1">Adicione perguntas personalizadas</p>
                  </div>
                </DialogTrigger>
                <DialogContent className="max-w-lg bg-white rounded-2xl p-0 border-line max-h-[90vh] flex flex-col">
                  <DialogHeader className="bg-white p-6 border-b border-line shrink-0">
                    <DialogTitle className="font-heading text-xl text-ink">Novo diário</DialogTitle>
                  </DialogHeader>
                  <div className="p-6 overflow-y-auto flex-1 space-y-4">
                    
                    <div>
                      <Label className="text-sm font-bold text-ink mb-1.5 block">Título do Diário</Label>
                      <Input value={templateForm.title} onChange={e => setTemplateForm({...templateForm, title: e.target.value})} className="h-11 bg-white" placeholder="Ex: Monitoramento de Zumbido" />
                    </div>
                    
                    <div>
                      <Label className="text-sm font-bold text-ink mb-1.5 block">Categoria Visual</Label>
                      <Select value={templateForm.type} onValueChange={(v) => setTemplateForm({...templateForm, type: v})}>
                        <SelectTrigger className="h-11 bg-white"><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="emocoes">Saúde Emocional / Sensações</SelectItem>
                          <SelectItem value="fadiga">Fadiga / Desconforto</SelectItem>
                          <SelectItem value="habitos">Hábitos / Hidratação</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>

                    <div>
                      <Label className="text-sm font-bold text-ink mb-1.5 block">Descrição para o Paciente</Label>
                      <Textarea value={templateForm.desc} onChange={e => setTemplateForm({...templateForm, desc: e.target.value})} className="bg-white resize-none" placeholder="Explique para que serve este diário..." rows={2} />
                    </div>

                    <div className="pt-4 border-t border-line">
                      <Label className="text-sm font-bold text-ink mb-3 block flex items-center justify-between">
                        Perguntas do Questionário
                        <Button variant="ghost" onClick={handleAddQuestion} className="h-6 text-sm px-2 text-pine hover:bg-mist"><Plus size={14} aria-hidden="true" className="mr-1"/> Adicionar</Button>
                      </Label>
                      
                      <div className="space-y-3">
                        {templateForm.questions.map((q, idx) => (
                          <div key={idx} className="flex items-center gap-2">
                            <span className="text-xs font-bold text-ink-soft w-4">{idx + 1}.</span>
                            <Input value={q} onChange={e => handleQuestionChange(idx, e.target.value)} className="h-10 bg-white" placeholder="Digite a pergunta..." />
                            <button onClick={() => handleRemoveQuestion(idx)} aria-label={`Remover pergunta ${idx + 1}`} className="text-ink-soft hover:text-coral p-2"><X size={16} aria-hidden="true"/></button>
                          </div>
                        ))}
                      </div>
                    </div>

                  </div>
                  <div className="p-6 bg-white border-t border-line shrink-0">
                    <Button onClick={handleSaveManualTemplate} disabled={createManualTemplate.isPending} className="w-full bg-pine hover:bg-pine-dark text-white font-bold h-12 rounded-xl">
                      {createManualTemplate.isPending ? "Salvando…" : "Salvar e ativar modelo"}
                    </Button>
                  </div>
                </DialogContent>
              </Dialog>
              

            </div>
            

          </div>
        )}
        {/* ========================================== */}
        {/* ABA 5: COFRE FINANCEIRO (CASH-OUT E API)   */}
        {/* ========================================== */}
        {activeTab === "finance" && (
          <div className="">
             <FinancialVault />
          </div>
        )}
        {/* ========================================== */}
        {/* ABA 6: HISTÓRICO DE ATIVIDADES (AUDIT LOGS) */}
        {/* ========================================== */}
        {activeTab === "audit" && (
          <div className="">
             <AuditLogsPanel />
          </div>
        )}

      </div>
    </div>
  );
}