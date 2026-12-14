import React, { useState, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Search, Plus, User, Phone, MessageSquare, FileText, X, Camera, FolderOpen } from 'lucide-react';
import { toast } from 'sonner';
import api from '@/lib/api';
import { PageHeader } from '@/components/PageHeader';
import { EmptyState } from '@/components/EmptyState';

const calculateAge = (birthDate) => {
  if (!birthDate) return null;
  const today = new Date();
  const birth = new Date(birthDate);
  let age = today.getFullYear() - birth.getFullYear();
  const monthDiff = today.getMonth() - birth.getMonth();
  if (monthDiff < 0 || (monthDiff === 0 && today.getDate() < birth.getDate())) {
    age--;
  }
  return age >= 0 ? age : null;
};

const initialForm = {
  name: '',
  birth_date: '',
  rg_cpf: '',
  biological_sex: '',
  gender_identity: '',
  email: '',
  phone: '',
  address: '',
  has_responsible: false,
  responsible: { name: '', relationship: '', cpf: '' },
  profession_vocal_demand: '',
  chief_complaint: '',
  otorrhoea_diagnosis: '',
  interests: ''
};

export default function Patients() {
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('active');
  const [ageGroupFilter, setAgeGroupFilter] = useState('all');

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [formData, setFormData] = useState(initialForm);
  const [photoPreview, setPhotoPreview] = useState(null);

  const { data: patients = [], isLoading } = useQuery({
    queryKey: ['patients'],
    queryFn: async () => (await api.get('/patients')).data || []
  });

  const toggleStatusMutation = useMutation({
    mutationFn: async ({ patientId, newStatus }) => (await api.patch(`/patients/${patientId}`, { status: newStatus })).data,
    onSuccess: (_, { newStatus }) => {
      toast.success(newStatus === 'active' ? 'Paciente reativado!' : 'Paciente marcado como inativo.');
      qc.invalidateQueries({ queryKey: ['patients'] });
      qc.invalidateQueries({ queryKey: ['dashboard-stats'] });
    },
    onError: () => toast.error('Erro ao alterar status do paciente.')
  });

  const createPatientMutation = useMutation({
    mutationFn: async (payload) => (await api.post('/patients', payload)).data,
    onSuccess: () => {
      toast.success('Paciente cadastrado com sucesso!');
      setIsModalOpen(false);
      setFormData(initialForm);
      setPhotoPreview(null);
      qc.invalidateQueries({ queryKey: ['patients'] });
      qc.invalidateQueries({ queryKey: ['dashboard-stats'] });
    },
    onError: () => toast.error('Erro ao cadastrar paciente.')
  });

  const handleToggleStatus = (patient, e) => {
    e.stopPropagation();
    const newStatus = patient.status === 'active' ? 'inactive' : 'active';
    toggleStatusMutation.mutate({ patientId: patient.patient_id, newStatus });
  };

  const handleCreatePatient = (e) => {
    e.preventDefault();
    if (!formData.name.trim()) return toast.error('O Nome Completo é obrigatório.');
    const { has_responsible, ...fields } = formData;
    createPatientMutation.mutate({
      ...fields,
      responsible: has_responsible && formData.responsible.name.trim()
        ? formData.responsible : null,
      photo_url: photoPreview || ''
    });
  };

  const handlePhotoUpload = (event) => {
    const file = event.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => setPhotoPreview(reader.result);
      reader.readAsDataURL(file);
    }
  };

  const filteredPatients = useMemo(() => {
    return patients.filter(p => {
      const matchesSearch =
        p.name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
        p.chief_complaint?.toLowerCase().includes(searchTerm.toLowerCase()) ||
        p.rg_cpf?.includes(searchTerm);

      const matchesStatus = statusFilter === 'all' || p.status === statusFilter;

      const age = calculateAge(p.birth_date) ?? p.age ?? null;
      let matchesAgeGroup = true;
      if (ageGroupFilter === 'child') matchesAgeGroup = age !== null && age <= 12;
      else if (ageGroupFilter === 'teen') matchesAgeGroup = age !== null && age >= 13 && age <= 17;
      else if (ageGroupFilter === 'adult') matchesAgeGroup = age !== null && age >= 18 && age <= 59;
      else if (ageGroupFilter === 'senior') matchesAgeGroup = age !== null && age >= 60;

      return matchesSearch && matchesStatus && matchesAgeGroup;
    });
  }, [patients, searchTerm, statusFilter, ageGroupFilter]);

  return (
    <div className="page-shell space-y-5 animate-in fade-in duration-500">
      
      <PageHeader
        title="Pacientes"
        description={(
          <span aria-live="polite">
            {filteredPatients.length} de {patients.length} paciente(s)
            {statusFilter !== 'all' ? ` · ${statusFilter === 'active' ? 'somente ativos' : 'somente inativos'}` : ''}
          </span>
        )}
        actions={(
          <button
            type="button"
            onClick={() => setIsModalOpen(true)}
            className="inline-flex min-h-[44px] items-center justify-center gap-2 bg-pine hover:bg-pine-dark text-white px-5 py-3 rounded-xl font-semibold transition-colors cursor-pointer"
          >
            <Plus size={18} aria-hidden="true" /> Novo paciente
          </button>
        )}
      />

      {/* BARRA DE FILTROS E BUSCA */}
      <div className="card-clinical p-3 sm:p-4 flex flex-col md:flex-row gap-3 justify-between md:items-center">
        <div className="relative w-full md:w-96">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-soft" size={18} />
          <input
            type="search"
            aria-label="Buscar por nome, queixa ou CPF"
            placeholder="Buscar por nome, queixa ou CPF..."
            value={searchTerm}
            onChange={e => setSearchTerm(e.target.value)}
            className="w-full min-h-[44px] pl-10 pr-4 py-2.5 bg-white border border-line rounded-xl text-sm text-ink outline-none focus:border-pine transition-colors"
          />
        </div>

        <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
          <select
            aria-label="Filtrar por status"
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
            className="min-h-[44px] flex-1 md:flex-none bg-white border border-line text-ink text-sm font-medium rounded-xl px-3 py-2.5 outline-none focus:border-pine"
          >
            <option value="all">Todos os status ({patients.length})</option>
            <option value="active">Somente ativos ({patients.filter(p => p.status === 'active').length})</option>
            <option value="inactive">Somente inativos ({patients.filter(p => p.status !== 'active').length})</option>
          </select>

          <select
            aria-label="Filtrar por faixa etária"
            value={ageGroupFilter}
            onChange={e => setAgeGroupFilter(e.target.value)}
            className="min-h-[44px] flex-1 md:flex-none bg-white border border-line text-ink text-sm font-medium rounded-xl px-3 py-2.5 outline-none focus:border-pine"
          >
            <option value="all">Todas as Idades</option>
            <option value="child">Infantil (0 - 12 anos)</option>
            <option value="teen">Adolescente (13 - 17 anos)</option>
            <option value="adult">Adulto (18 - 59 anos)</option>
            <option value="senior">Idoso (60+ anos)</option>
          </select>
        </div>
      </div>

      {/* GALERIA EM GRID */}
      {isLoading ? (
        <div className="card-clinical text-center py-16 text-ink-soft animate-pulse font-medium" role="status">
          Carregando lista de pacientes…
        </div>
      ) : filteredPatients.length === 0 ? (
        <EmptyState
          icon={User}
          title={patients.length === 0 ? 'Nenhum paciente cadastrado ainda' : 'Nenhum paciente com esses filtros'}
          description={patients.length === 0 ? 'Cadastre o primeiro paciente para começar o prontuário.' : 'Ajuste a busca ou os filtros para ver outros pacientes.'}
          action={patients.length === 0 ? (
            <button type="button" onClick={() => setIsModalOpen(true)} className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-pine px-4 text-sm font-semibold text-white hover:bg-pine-dark">
              <Plus size={16} aria-hidden="true" /> Novo paciente
            </button>
          ) : undefined}
        />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
          {filteredPatients.map(patient => {
            const age = calculateAge(patient.birth_date) ?? patient.age ?? null;
            const isActive = patient.status === 'active';
            const cleanPhone = patient.phone?.replace(/\D/g, '');
            const waLink = cleanPhone ? `https://wa.me/55${cleanPhone}` : null;

            return (
              <article
                key={patient.patient_id}
                onClick={() => navigate(`/patients/${patient.patient_id}`)}
                onKeyDown={(e) => { if (e.key === 'Enter') navigate(`/patients/${patient.patient_id}`); }}
                tabIndex={0}
                aria-label={`Abrir prontuário de ${patient.name}`}
                className={`bg-white rounded-2xl border transition-colors duration-200 cursor-pointer flex flex-col justify-between relative overflow-hidden group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pine ${
                  isActive
                    ? 'border-line hover:border-pine'
                    : 'border-line bg-mist/60 opacity-80'
                }`}
              >
                <div className="p-4 sm:p-5">
                  <div className="flex items-start justify-between gap-3 mb-3">
                    <div className="relative shrink-0">
                      {patient.photo_url ? (
                        <img
                          src={patient.photo_url}
                          alt={patient.name}
                          className="w-12 h-12 rounded-full object-cover border border-line"
                        />
                      ) : (
                        <div className="w-12 h-12 rounded-full bg-mist text-pine-dark flex items-center justify-center font-semibold text-lg border border-pine/20 font-heading">
                          {patient.name?.charAt(0).toUpperCase()}
                        </div>
                      )}
                      <span
                        className={`absolute bottom-0 right-0 w-3.5 h-3.5 rounded-full border-2 border-white ${
                          isActive ? 'bg-emerald-500' : 'bg-rose-500'
                        }`}
                        title={isActive ? "Paciente Ativo" : "Paciente Inativo"}
                      />
                    </div>

                    {waLink && (
                      <a
                        href={waLink}
                        target="_blank"
                        rel="noreferrer"
                        onClick={e => e.stopPropagation()}
                        className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center p-2 text-ink-soft hover:text-pine-dark hover:bg-mist rounded-lg transition-colors"
                        aria-label={`Abrir WhatsApp de ${patient.name}`}
                        title="Abrir WhatsApp"
                      >
                        <MessageSquare size={18} />
                      </a>
                    )}
                  </div>

                  <h3 className="font-semibold text-ink text-base line-clamp-1 group-hover:text-pine transition-colors">
                    {patient.name}
                  </h3>
                  <p className="text-xs text-ink-soft mt-0.5 font-medium flex items-center gap-1 capitalize">
                    <User size={12} /> {age !== null && age !== undefined ? `${age} anos` : 'Idade não inf.'}{patient.biological_sex ? ` • ${patient.biological_sex}` : ''}
                  </p>

                  <div className="mt-4 pt-3 border-t border-line">
                    <p className="text-xs font-medium uppercase tracking-wide text-ink-soft">Queixa Principal</p>
                    <p className="text-xs text-ink-soft mt-0.5 line-clamp-2 leading-relaxed italic">
                      "{patient.chief_complaint || 'Nenhuma queixa registrada.'}"
                    </p>
                  </div>
                </div>

                <div className="px-5 py-3 bg-mist/80 border-t border-line flex items-center justify-between text-xs">
                  <span className="text-xs text-ink-soft font-mono">
                    ID: {patient.patient_id?.slice(-6)}
                  </span>
                  <button
                    onClick={(e) => handleToggleStatus(patient, e)}
                    className={`min-h-[44px] px-3 py-1 rounded-lg text-xs font-semibold transition-colors ${
                      isActive
                        ? 'bg-rose-100 text-rose-700 hover:bg-rose-200'
                        : 'bg-emerald-100 text-emerald-700 hover:bg-emerald-200'
                    }`}
                  >
                    {isActive ? 'Ativo · Desativar' : 'Inativo · Ativar'}
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* MODAL DE CADASTRO COMPLETO DE PACIENTE */}
      {isModalOpen && (
        <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4 animate-in fade-in">
          <div className="bg-white w-full max-w-3xl max-h-[92dvh] rounded-2xl overflow-hidden flex flex-col border border-line">
            
            <div className="p-6 border-b border-line flex justify-between items-center bg-mist">
              <div>
                <h2 className="text-xl font-semibold text-ink font-heading">Cadastrar Novo Paciente</h2>
                <p className="text-xs text-ink-soft mt-0.5">Preencha os dados clínicos e demográficos completos.</p>
              </div>
              <button
                type="button"
                aria-label="Fechar cadastro de paciente"
                onClick={() => setIsModalOpen(false)}
                className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center p-2 text-ink-soft hover:text-ink hover:bg-mist rounded-full transition-colors"
              >
                <X size={20} />
              </button>
            </div>

            <form onSubmit={handleCreatePatient} className="p-6 overflow-y-auto space-y-6 flex-1">
              
              {/* FOTO */}
              <div className="flex flex-col items-center justify-center mb-2">
                <div className="w-24 h-24 rounded-full border-2 border-dashed border-line flex items-center justify-center bg-mist overflow-hidden">
                  {photoPreview ? (
                    <img src={photoPreview} alt="Preview" className="w-full h-full object-cover" />
                  ) : (
                    <span className="text-ink-soft text-xs font-semibold text-center px-2">Sem Foto</span>
                  )}
                </div>
                <div className="flex gap-4 mt-3">
                  <label className="inline-flex min-h-[44px] items-center gap-1.5 cursor-pointer text-sm text-pine-dark hover:text-pine font-semibold transition-colors">
                    <Camera size={16} aria-hidden="true" /> Tirar foto
                    <input type="file" accept="image/*" capture="user" className="hidden" onChange={handlePhotoUpload} />
                  </label>
                  <label className="inline-flex min-h-[44px] items-center gap-1.5 cursor-pointer text-sm text-ink-soft hover:text-ink font-semibold transition-colors">
                    <FolderOpen size={16} aria-hidden="true" /> Enviar arquivo
                    <input type="file" accept="image/*" className="hidden" onChange={handlePhotoUpload} />
                  </label>
                </div>
              </div>

              {/* SEÇÃO 1: Dados Pessoais */}
              <div>
                <h3 className="text-xs font-medium uppercase tracking-wide text-pine mb-3 flex items-center gap-1.5">
                  <User size={14} /> 1. Informações Pessoais
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="md:col-span-2">
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Nome Completo *</label>
                    <input
                      type="text"
                      required
                      placeholder="Ex: Maria Clara de Souza"
                      value={formData.name}
                      onChange={e => setFormData({ ...formData, name: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Data de Nascimento</label>
                    <input
                      type="date"
                      value={formData.birth_date}
                      onChange={e => setFormData({ ...formData, birth_date: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine text-ink"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-ink-soft block mb-1">RG / CPF</label>
                    <input
                      type="text"
                      placeholder="000.000.000-00"
                      value={formData.rg_cpf}
                      onChange={e => setFormData({ ...formData, rg_cpf: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Sexo Biológico (Fonoaudiológico)</label>
                    <select
                      value={formData.biological_sex}
                      onChange={e => setFormData({ ...formData, biological_sex: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    >
                      <option value="">Não informado</option>
                      <option value="feminino">Feminino</option>
                      <option value="masculino">Masculino</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Identidade de Gênero</label>
                    <select
                      value={formData.gender_identity}
                      onChange={e => setFormData({ ...formData, gender_identity: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    >
                      <option value="">Não informado</option>
                      <option value="Cisgênero">Cisgênero</option>
                      <option value="Transgênero">Transgênero</option>
                      <option value="Não-Binário">Não-Binário</option>
                      <option value="Outro">Outro</option>
                    </select>
                  </div>
                </div>
              </div>

              {/* SEÇÃO 2: Contato */}
              <div className="pt-4 border-t border-line">
                <h3 className="text-xs font-medium uppercase tracking-wide text-pine mb-3 flex items-center gap-1.5">
                  <Phone size={14} /> 2. Contato & Localização
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="text-xs font-semibold text-ink-soft block mb-1">E-mail</label>
                    <input
                      type="email"
                      placeholder="paciente@email.com"
                      value={formData.email}
                      onChange={e => setFormData({ ...formData, email: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Telefone (WhatsApp)</label>
                    <input
                      type="text"
                      placeholder="(19) 99999-9999"
                      value={formData.phone}
                      onChange={e => setFormData({ ...formData, phone: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    />
                  </div>
                  <div className="md:col-span-2">
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Endereço Residencial</label>
                    <input
                      type="text"
                      placeholder="Rua, número, bairro, cidade - UF"
                      value={formData.address}
                      onChange={e => setFormData({ ...formData, address: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    />
                  </div>
                </div>
              </div>

              {/* SEÇÃO 3: Responsável Legal */}
              <div className="pt-4 border-t border-line">
                <div className="flex items-center gap-2 mb-3">
                  <input
                    type="checkbox"
                    id="has_resp"
                    checked={formData.has_responsible}
                    onChange={e => setFormData({ ...formData, has_responsible: e.target.checked })}
                    className="w-4 h-4 rounded accent-pine"
                  />
                  <label htmlFor="has_resp" className="text-xs font-semibold text-ink cursor-pointer">
                    Paciente possui Responsável Legal (Menor de idade ou Dependente)
                  </label>
                </div>

                {formData.has_responsible && (
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3 p-4 bg-mist/40 rounded-2xl border border-pine/30 animate-in fade-in">
                    <div>
                      <label className="text-xs font-semibold text-ink-soft block mb-1">Nome do Responsável</label>
                      <input
                        type="text"
                        placeholder="Nome completo"
                        value={formData.responsible.name}
                        onChange={e => setFormData({ ...formData, responsible: { ...formData.responsible, name: e.target.value } })}
                        className="w-full bg-white border border-line rounded-lg min-h-[44px] p-2 text-sm text-ink outline-none focus:border-pine"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-semibold text-ink-soft block mb-1">Parentesco</label>
                      <input
                        type="text"
                        placeholder="Mãe, Pai, Tutor..."
                        value={formData.responsible.relationship}
                        onChange={e => setFormData({ ...formData, responsible: { ...formData.responsible, relationship: e.target.value } })}
                        className="w-full bg-white border border-line rounded-lg min-h-[44px] p-2 text-sm text-ink outline-none focus:border-pine"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-semibold text-ink-soft block mb-1">CPF do Responsável</label>
                      <input
                        type="text"
                        placeholder="000.000.000-00"
                        value={formData.responsible.cpf}
                        onChange={e => setFormData({ ...formData, responsible: { ...formData.responsible, cpf: e.target.value } })}
                        className="w-full bg-white border border-line rounded-lg min-h-[44px] p-2 text-sm text-ink outline-none focus:border-pine"
                      />
                    </div>
                  </div>
                )}
              </div>

              {/* SEÇÃO 4: Demanda Clínica */}
              <div className="pt-4 border-t border-line">
                <h3 className="text-xs font-medium uppercase tracking-wide text-pine mb-3 flex items-center gap-1.5">
                  <FileText size={14} /> 3. Demanda clínica
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Profissão / Demanda Vocal</label>
                    <input
                      type="text"
                      placeholder="Ex: Professor (uso vocal intenso 8h/dia)"
                      value={formData.profession_vocal_demand}
                      onChange={e => setFormData({ ...formData, profession_vocal_demand: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Diagnóstico Otorrinolaringológico</label>
                    <input
                      type="text"
                      placeholder="Ex: Fenda Glótica, Nódulos..."
                      value={formData.otorrhoea_diagnosis}
                      onChange={e => setFormData({ ...formData, otorrhoea_diagnosis: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    />
                  </div>
                  <div className="md:col-span-2">
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Queixa Principal *</label>
                    <textarea
                      rows={2}
                      placeholder="Relato principal do paciente sobre a voz..."
                      value={formData.chief_complaint}
                      onChange={e => setFormData({ ...formData, chief_complaint: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine resize-none"
                    />
                  </div>
                  <div className="md:col-span-2">
                    <label className="text-xs font-semibold text-ink-soft block mb-1">Interesses do paciente</label>
                    <input
                      type="text"
                      placeholder="Ex: Futebol, música, jogos, dinossauros..."
                      value={formData.interests}
                      onChange={e => setFormData({ ...formData, interests: e.target.value })}
                      className="w-full bg-mist border border-line rounded-xl min-h-[44px] p-2.5 text-sm text-ink outline-none focus:border-pine"
                    />
                  </div>
                </div>
              </div>

              <div className="pt-4 border-t border-line flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="min-h-[44px] px-5 py-2.5 rounded-xl border border-line text-ink-soft font-semibold text-sm hover:bg-mist transition-colors"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={createPatientMutation.isPending}
                  className="min-h-[44px] px-6 py-2.5 rounded-xl bg-pine hover:bg-pine-dark text-white font-semibold text-sm transition-colors disabled:opacity-50"
                >
                  {createPatientMutation.isPending ? 'Salvando...' : 'Cadastrar Paciente'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}