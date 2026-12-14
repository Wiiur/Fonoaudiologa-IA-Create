import React, { useState, useMemo } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import { toast } from "sonner";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";

// Ícones modernos do Lucide-React
import { 
  CalendarDays, Clock, User, Video, Users, Stethoscope, 
  ChevronLeft, ChevronRight, Calendar as CalendarIcon, 
  Trash2, Plus, AlignLeft, CheckCircle2, 
  ExternalLink, Ban, Repeat, MapPin
} from 'lucide-react';

import { useNavigate } from "react-router-dom";
import { PageHeader } from "@/components/PageHeader";

const startOfWeek = (d) => {
  const x = new Date(d);
  const day = x.getDay(); 
  const diff = (day + 6) % 7;
  x.setDate(x.getDate() - diff);
  x.setHours(0, 0, 0, 0);
  return x;
};

const timeSlots = [
  "08:00", "09:00", "10:00", "11:00", "13:00", "14:00", "15:00", "16:00", "17:00", "18:00"
];

export default function Agenda() { 
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [selectedAppointment, setSelectedAppointment] = useState(null); 
  const [selectedDayInfo, setSelectedDayInfo] = useState(null); 
  const [anchor, setAnchor] = useState(new Date());
  const [open, setOpen] = useState(false);
  
  // O FORMULÁRIO AGORA SUPORTA BLOQUEIOS, SALAS E RECORRÊNCIA
  const [form, setForm] = useState({ 
    patient_id: "", 
    date: new Date().toISOString().split('T')[0],
    time: "09:00", 
    duration: 60,
    type: "paciente", // paciente, reuniao, block
    mode: "clinic", 
    room: "sala_1", // Nova feature: Salas
    recurrence: "none", // Nova feature: none, weekly, biweekly, monthly
    notes: "" 
  });

  const { data: apts = [] } = useQuery({
    queryKey: ["appointments"],
    queryFn: async () => (await api.get("/appointments")).data,
  });
  
  const { data: patients = [] } = useQuery({
    queryKey: ["patients"],
    queryFn: async () => (await api.get("/patients")).data,
  });

  const create = useMutation({
    mutationFn: async () => {
      const startDT = new Date(`${form.date}T${form.time}:00`);
      const endDT = new Date(startDT.getTime() + form.duration * 60000);
      
      let title = "Sessão Fono";
      if (form.type === 'reuniao') title = "Reunião de Equipe";
      if (form.type === 'block') title = "Bloqueio de Agenda";

      const payload = {
        patient_id: form.type === 'paciente' ? form.patient_id : null, 
        title: title,
        start: startDT.toISOString(),
        end: endDT.toISOString(),
        mode: form.mode,
        type: form.type,
        room: form.room,
        recurrence: form.recurrence,
        notes: form.notes
      };
      
      return (await api.post("/appointments", payload)).data;
    },
    onSuccess: () => {
      toast.success(form.type === 'block' ? "Horário bloqueado com sucesso!" : "Agendamento criado com sucesso!");
      qc.invalidateQueries({ queryKey: ["appointments"] });
      setOpen(false);
      setForm({ ...form, patient_id: "", notes: "", type: "paciente", recurrence: "none" });
    },
    onError: () => toast.error("Erro ao agendar evento."),
  });

  const remove = useMutation({
    mutationFn: async (id) => api.delete(`/appointments/${id}`),
    onSuccess: () => {
      toast.success("Evento removido da agenda");
      qc.invalidateQueries({ queryKey: ["appointments"] });
      setSelectedAppointment(null);
    },
  });

  // NOVA FEATURE: Confirmação de Presença
  const updateStatus = useMutation({
    mutationFn: async ({ id, status }) => api.patch(`/appointments/${id}`, { status }),
    onSuccess: () => {
      toast.success("Status atualizado!");
      qc.invalidateQueries({ queryKey: ["appointments"] });
      setSelectedAppointment(null);
    }
  });



  const week = useMemo(() => {
    const s = startOfWeek(anchor);
    return Array.from({ length: 7 }, (_, i) => {
      const d = new Date(s);
      d.setDate(s.getDate() + i);
      return d;
    });
  }, [anchor]);

  const dayApts = (day) =>
    apts
      .filter((a) => {
        const ad = new Date(a.start);
        return (
          ad.getFullYear() === day.getFullYear() &&
          ad.getMonth() === day.getMonth() &&
          ad.getDate() === day.getDate()
        );
      })
      .sort((a, b) => a.start.localeCompare(b.start));

  return (
    <div className="page-shell animate-in fade-in duration-500">
      
      {/* CABEÇALHO */}
      <PageHeader
        title="Agenda da semana"
        description="Sessões, reuniões e bloqueios da semana selecionada."
        actions={(
        <div className="flex flex-wrap items-center gap-3">

          <div className="flex bg-mist rounded-lg p-1">
            <Button variant="ghost" onClick={() => { const d = new Date(anchor); d.setDate(d.getDate() - 7); setAnchor(d); }} aria-label="Semana anterior" className="min-h-[44px] min-w-[44px] px-2 hover:bg-white text-ink-soft hover:text-ink">
              <ChevronLeft size={18} />
            </Button>
            <Button variant="ghost" onClick={() => setAnchor(new Date())} className="min-h-[44px] px-4 text-sm font-semibold text-ink-soft hover:bg-white hover:text-ink">
              Hoje
            </Button>
            <Button variant="ghost" onClick={() => { const d = new Date(anchor); d.setDate(d.getDate() + 7); setAnchor(d); }} aria-label="Próxima semana" className="min-h-[44px] min-w-[44px] px-2 hover:bg-white text-ink-soft hover:text-ink">
              <ChevronRight size={18} />
            </Button>
          </div>
          
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button className="bg-pine hover:bg-pine-dark text-white flex-1 sm:flex-none min-h-[44px]">
                <Plus size={18} className="mr-2" /> Agendar
              </Button>
            </DialogTrigger>
            
            {/* MODAL DE AGENDAMENTO PREMIUM */}
            <DialogContent className="max-w-3xl p-0 overflow-hidden bg-mist rounded-2xl border-line">
              <DialogHeader className="bg-white p-6 border-b border-line">
                <DialogTitle className="font-heading text-2xl text-ink flex items-center gap-2">
                  <CalendarDays className="text-pine" /> Novo Agendamento
                </DialogTitle>
              </DialogHeader>
              
              <div className="p-6">
                {/* 1. Escolha o Tipo de Evento */}
                <div className="mb-6">
                  <Label className="text-xs font-medium text-ink-soft mb-2 block uppercase tracking-wide">Tipo de Ação</Label>
                  <div className="flex flex-wrap md:flex-nowrap gap-2 bg-sage/50 p-1 rounded-xl">
                    <button onClick={() => setForm({...form, type: 'paciente'})} className={`flex-1 flex items-center justify-center gap-2 min-h-[44px] py-2.5 px-2 text-sm font-semibold rounded-lg transition-all ${form.type === 'paciente' ? 'bg-white text-emerald-600 border border-emerald-100' : 'text-ink-soft hover:text-ink hover:bg-sage/80'}`}>
                      <Stethoscope size={16}/> Paciente
                    </button>
                    <button onClick={() => setForm({...form, type: 'reuniao'})} className={`flex-1 flex items-center justify-center gap-2 min-h-[44px] py-2.5 px-2 text-sm font-semibold rounded-lg transition-all ${form.type === 'reuniao' ? 'bg-white text-pine border border-mist' : 'text-ink-soft hover:text-ink hover:bg-sage/80'}`}>
                      <Users size={16}/> Reunião
                    </button>
                    <button onClick={() => setForm({...form, type: 'block'})} className={`flex-1 flex items-center justify-center gap-2 min-h-[44px] py-2.5 px-2 text-sm font-semibold rounded-lg transition-all ${form.type === 'block' ? 'bg-white text-rose-600 border border-rose-100' : 'text-ink-soft hover:text-ink hover:bg-sage/80'}`}>
                      <Ban size={16}/> Bloqueio de Sala/Horário
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  {/* Coluna 1: Dados Principais */}
                  <div className="space-y-4">
                    {form.type === 'paciente' && (
                      <div className="animate-in fade-in slide-in-from-top-2">
                        <Label className="text-xs font-semibold text-ink-soft mb-1 block">Paciente</Label>
                        <Select value={form.patient_id} onValueChange={(v) => setForm({ ...form, patient_id: v })}>
                          <SelectTrigger className="bg-white border-line h-11"><SelectValue placeholder="Selecione o paciente" /></SelectTrigger>
                          <SelectContent>
                            {patients.map((p) => (
                              <SelectItem key={p.patient_id} value={p.patient_id} className="font-medium">{p.name}</SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                    )}
                    
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <Label className="text-xs font-semibold text-ink-soft mb-1 block">Data</Label>
                        <input
                          aria-label="Data do agendamento"
                          type="date" 
                          value={form.date} 
                          onChange={(e) => setForm({...form, date: e.target.value})}
                          className="w-full h-11 px-3 rounded-md border border-line text-sm font-medium focus:outline-none focus:ring-2 focus:ring-pine/20 focus:border-pine"
                        />
                      </div>
                      <div>
                        <Label className="text-xs font-semibold text-ink-soft mb-1 block">Recorrência</Label>
                        <Select value={form.recurrence} onValueChange={(v) => setForm({ ...form, recurrence: v })}>
                          <SelectTrigger className="bg-white border-line h-11"><SelectValue /></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="none">Não repete</SelectItem>
                            <SelectItem value="weekly">Toda Semana</SelectItem>
                            <SelectItem value="biweekly">Quinzenal</SelectItem>
                            <SelectItem value="monthly">Mensal</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <Label className="text-xs font-semibold text-ink-soft mb-1 block">Formato</Label>
                        <Select value={form.mode} onValueChange={(v) => setForm({ ...form, mode: v })}>
                          <SelectTrigger className="bg-white border-line h-11"><SelectValue /></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="clinic"><span className="flex items-center gap-2"><User size={14}/> Presencial</span></SelectItem>
                            <SelectItem value="telehealth"><span className="flex items-center gap-2 text-pine"><Video size={14}/> Online</span></SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div>
                        <Label className="text-xs font-semibold text-ink-soft mb-1 block">Sala / Local</Label>
                        <Select value={form.room} onValueChange={(v) => setForm({ ...form, room: v })}>
                          <SelectTrigger className="bg-white border-line h-11"><SelectValue /></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="sala_1">Sala 1 (Voz)</SelectItem>
                            <SelectItem value="sala_2">Sala 2 (Infantil)</SelectItem>
                            <SelectItem value="online">Link Online</SelectItem>
                            <SelectItem value="externo">Externo</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </div>

                    <div>
                      <Label className="text-xs font-semibold text-ink-soft mb-1 block flex items-center gap-2"><AlignLeft size={14}/> {form.type === 'block' ? 'Motivo do Bloqueio' : 'Observações'}</Label>
                      <Textarea 
                        rows={2} 
                        placeholder={form.type === 'block' ? "Ex: Manutenção da sala, Feriado..." : "Ex: Primeira avaliação..."}
                        value={form.notes} 
                        onChange={(e) => setForm({ ...form, notes: e.target.value })} 
                        className="bg-white border-line resize-none"
                      />
                    </div>
                  </div>

                  {/* Coluna 2: Horários (Quick Select) */}
                  <div className="bg-white p-4 rounded-xl border border-line h-fit">
                    <Label className="text-xs font-medium text-ink-soft mb-3 block flex items-center gap-2 uppercase tracking-wide"><Clock size={14}/> Horário de Início</Label>
                    <div className="grid grid-cols-3 gap-2">
                      {timeSlots.map(time => (
                        <button
                          key={time}
                          onClick={() => setForm({...form, time: time})}
                          className={`min-h-[44px] py-2 rounded-lg text-sm font-semibold transition-all border ${
                            form.time === time
                              ? 'border-pine bg-pine text-white'
                              : 'border-line bg-mist text-ink-soft hover:border-line'
                          }`}
                        >
                          {time}
                        </button>
                      ))}
                    </div>
                    
                    <div className="mt-4 pt-4 border-t border-line flex items-center justify-between">
                       <Label className="text-xs font-semibold text-ink-soft">Duração prevista:</Label>
                       <Select value={form.duration.toString()} onValueChange={(v) => setForm({ ...form, duration: parseInt(v) })}>
                          <SelectTrigger className="w-32 bg-mist border-line h-11 text-sm font-semibold"><SelectValue /></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="30">30 minutos</SelectItem>
                            <SelectItem value="45">45 minutos</SelectItem>
                            <SelectItem value="60">1 hora</SelectItem>
                            <SelectItem value="90">1h 30m</SelectItem>
                            <SelectItem value="120">2 horas (Bloqueio)</SelectItem>
                          </SelectContent>
                        </Select>
                    </div>
                  </div>
                </div>

                <div className="mt-8 flex justify-end gap-3 pt-4 border-t border-line">
                  <Button variant="outline" onClick={() => setOpen(false)} className="min-h-[44px] border-line text-ink-soft font-semibold hover:bg-mist">Cancelar</Button>
                  <Button
                    onClick={() => create.mutate()}
                    disabled={create.isPending || (form.type === 'paciente' && !form.patient_id)}
                    className="min-h-[44px] bg-pine hover:bg-pine-dark text-white font-semibold min-w-[140px]"
                  >
                    {create.isPending ? "Salvando..." : (form.type === 'block' ? "Bloquear Agenda" : "Confirmar Agendamento")}
                  </Button>
                </div>
              </div>
            </DialogContent>
          </Dialog>
        </div>
        )}
      />

      {/* GRID DA AGENDA */}
      <div className="grid grid-cols-1 md:grid-cols-7 gap-3 sm:gap-4">
        {week.map((d) => {
          const isToday = d.toDateString() === new Date().toDateString();
          const dayAppointments = dayApts(d);
          
          const maxVisible = 4;
          const visibleApts = dayAppointments.slice(0, maxVisible);
          const hiddenCount = dayAppointments.length - maxVisible;
          
          return (
            <div key={d.toISOString()} className={`bg-white rounded-2xl flex flex-col min-h-[180px] md:h-[380px] transition-all border overflow-hidden ${isToday ? "border-pine ring-1 ring-pine/20" : "border-line hover:border-line"}`}>
              
              <button
                type="button"
                onClick={() => setSelectedDayInfo(d)}
                aria-label={`Ver dia completo: ${d.toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" })}`}
                className={`min-h-[44px] w-full p-3 text-center border-b border-line cursor-pointer transition-colors ${isToday ? "bg-mist hover:bg-sage/50" : "bg-white hover:bg-mist"}`}
              >
                <div className={`text-xs font-medium uppercase tracking-wide mb-0.5 ${isToday ? "text-pine" : "text-ink-soft"}`}>
                  {d.toLocaleDateString("pt-BR", { weekday: "short" }).replace('.', '')}
                </div>
                <div className={`text-2xl font-heading font-semibold ${isToday ? "text-pine-dark" : "text-ink"}`}>
                  {d.getDate().toString().padStart(2, '0')}
                </div>
              </button>

              <div className="p-2 space-y-1.5 flex-1 overflow-hidden">
                {dayAppointments.length === 0 ? (
                  <div className="text-center mt-8">
                    <CalendarIcon className="mx-auto text-sage mb-2 opacity-30" size={20}/>
                    <p className="text-xs font-medium text-ink-soft uppercase tracking-wide">Sem agendamentos</p>
                  </div>
                ) : (
                  <>
                    {visibleApts.map((apt) => {
                      const isMeeting = apt.type === 'reuniao';
                      const isBlock = apt.type === 'block';
                      
                      let bgClass = 'bg-white border-line';
                      let barClass = 'bg-emerald-500';
                      let timeClass = 'bg-mist text-ink-soft';
                      
                      if (isMeeting) {
                        bgClass = 'bg-mist border-mist';
                        barClass = 'bg-pine';
                        timeClass = 'bg-mist text-pine-dark';
                      } else if (isBlock) {
                        bgClass = 'bg-rose-50 border-rose-100 opacity-80';
                        barClass = 'bg-rose-500';
                        timeClass = 'bg-rose-100 text-rose-700 line-through decoration-rose-300';
                      } else if (apt.status === 'confirmed') {
                        barClass = 'bg-emerald-400';
                        bgClass = 'bg-emerald-50/30 border-emerald-100';
                      }

                      return (
                        <button type="button" key={apt.appointment_id}
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedAppointment(apt);
                              }}
                              aria-label={`${new Date(apt.start).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })} — ${isMeeting || isBlock ? (apt.title || "Evento") : (apt.patient_name || "Sessão")}`}
                              className={`relative block w-full min-h-[44px] text-left rounded-lg p-1.5 border cursor-pointer transition-colors ${bgClass}`}
                          >
                        <div className={`absolute left-0 top-0 bottom-0 w-1 rounded-l-lg ${barClass}`}></div>
                          <div className="pl-2 flex items-center gap-1.5 overflow-hidden">
                            <span className={`font-mono text-xs font-semibold px-1 rounded flex items-center gap-1 ${timeClass}`}>
                              {apt.status === 'confirmed' && <CheckCircle2 size={8} className="text-emerald-500"/>}
                              {new Date(apt.start).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}
                            </span>
                            <span className={`font-semibold text-xs text-ink truncate ${isBlock && 'text-rose-700 italic'}`}>
                              {isMeeting || isBlock ? (apt.title) : (apt.patient_name || "Sessão")}
                            </span>
                          </div>
                        </button>
                      )
                    })}
                    
                    {hiddenCount > 0 && (
                      <button 
                        onClick={() => setSelectedDayInfo(d)}
                        className="w-full min-h-[44px] py-1 mt-1 text-xs font-semibold text-ink-soft hover:text-pine hover:bg-mist/50 rounded border border-transparent hover:border-pine/20 transition-all"
                      >
                        + {hiddenCount} itens
                      </button>
                    )}
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* MODAL DE VISÃO DETALHADA DO DIA (Mantido, com suporte a blocos) */}
      <Dialog open={!!selectedDayInfo} onOpenChange={(isOpen) => !isOpen && setSelectedDayInfo(null)}>
        <DialogContent className="max-w-md p-0 overflow-hidden bg-mist rounded-2xl">
          <DialogHeader className="bg-white p-5 border-b border-line">
            <DialogTitle className="font-heading text-xl text-ink flex items-center justify-between">
              <span className="flex items-center gap-2">
                <CalendarDays className="text-pine" /> Agenda do Dia
              </span>
              {selectedDayInfo && (
                <span className="text-sm font-semibold text-ink-soft bg-mist px-3 py-1 rounded-full">
                  {selectedDayInfo.toLocaleDateString('pt-BR', { weekday: 'long', day: '2-digit', month: 'long' })}
                </span>
              )}
            </DialogTitle>
          </DialogHeader>
          
          <div className="p-5 max-h-[60vh] overflow-y-auto space-y-3">
            {selectedDayInfo && dayApts(selectedDayInfo).length === 0 ? (
              <p className="text-center text-ink-soft font-medium text-sm py-10">Nenhum agendamento neste dia.</p>
            ) : (
              selectedDayInfo && dayApts(selectedDayInfo).map((apt) => {
                const isMeeting = apt.type === 'reuniao';
                const isBlock = apt.type === 'block';
                const isOnline = apt.mode === 'telehealth';
                
                return (
                  <div key={apt.appointment_id} className={`relative rounded-xl p-4 border ${isMeeting ? 'bg-mist border-mist' : isBlock ? 'bg-rose-50 border-rose-100' : 'bg-white border-line'}`}>
                    <div className={`absolute left-0 top-0 bottom-0 w-1.5 rounded-l-xl ${isMeeting ? 'bg-pine' : isBlock ? 'bg-rose-500' : 'bg-emerald-500'}`}></div>
                    
                    <div className="flex justify-between items-start pl-2">
                      <div>
                        <div className={`font-mono text-xs font-semibold px-2 py-1 rounded inline-flex items-center gap-1.5 mb-2 ${isMeeting ? 'bg-mist text-pine-dark' : isBlock ? 'bg-rose-100 text-rose-700' : 'bg-emerald-50 text-emerald-700'}`}>
                          <Clock size={12} /> {new Date(apt.start).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}
                        </div>
                        <h4 className="font-semibold text-base text-ink">
                          {isMeeting || isBlock ? (apt.title) : (apt.patient_name || "Sessão")}
                        </h4>
                        
                        <div className="flex items-center gap-2 mt-3">
                          {isOnline ? (
                             <span className="flex items-center gap-1 text-xs font-semibold text-pine bg-white border border-mist px-2 py-1 rounded-md">
                               <Video size={12}/> Online
                             </span>
                          ) : (
                             <span className="flex items-center gap-1 text-xs font-semibold text-ink-soft bg-mist px-2 py-1 rounded-md">
                               <MapPin size={12}/> {apt.room === 'sala_2' ? 'Sala 2' : 'Sala 1'}
                             </span>
                          )}
                        </div>
                      </div>
                      
                      <button type="button" aria-label={`Remover agendamento de ${apt.patient_name || apt.title || "evento"}`} onClick={() => remove.mutate(apt.appointment_id)} className="min-h-[44px] min-w-[44px] inline-flex items-center justify-center text-ink-soft hover:text-rose-600 transition-colors p-2 hover:bg-rose-50 rounded-lg">
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </DialogContent>
      </Dialog>

      {/* MODAL: MINI FICHA DO AGENDAMENTO (Com botões de presença) */}
      <Dialog open={!!selectedAppointment} onOpenChange={(isOpen) => !isOpen && setSelectedAppointment(null)}>
        <DialogContent className="max-w-sm p-0 overflow-hidden bg-white rounded-2xl border-line">
          {selectedAppointment && (
            <>
              {/* Cabeçalho dinâmico */}
              <div className={`p-6 text-white ${selectedAppointment.type === 'reuniao' ? 'bg-pine-dark' : selectedAppointment.type === 'block' ? 'bg-rose-700' : 'bg-pine'}`}>
                <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide mb-2 opacity-90">
                  {selectedAppointment.type === 'reuniao' ? <Users size={14}/> : selectedAppointment.type === 'block' ? <Ban size={14}/> : <Stethoscope size={14}/>}
                  {selectedAppointment.type === 'reuniao' ? 'Reunião' : selectedAppointment.type === 'block' ? 'Bloqueio' : 'Sessão Clínica'}
                </div>
                <h3 className="font-heading text-2xl font-semibold leading-tight">
                  {selectedAppointment.type === 'reuniao' || selectedAppointment.type === 'block' ? (selectedAppointment.title) : (selectedAppointment.patient_name || "Paciente")}
                </h3>
              </div>

              <div className="p-6 space-y-5">
                <div className="flex items-center gap-4 bg-mist p-3 rounded-xl border border-line">
                  <div className={`p-3 rounded-lg ${selectedAppointment.type === 'reuniao' ? 'bg-mist text-pine' : selectedAppointment.type === 'block' ? 'bg-rose-100 text-rose-600' : 'bg-emerald-100 text-emerald-600'}`}>
                    <CalendarDays size={20} />
                  </div>
                  <div>
                    <p className="text-xs font-medium text-ink-soft uppercase tracking-wide">Data e Horário</p>
                    <p className="text-sm font-semibold text-ink">
                      {new Date(selectedAppointment.start).toLocaleDateString('pt-BR', { day: '2-digit', month: 'long' })} às {new Date(selectedAppointment.start).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4">
                   <div>
                     <p className="text-xs font-medium text-ink-soft uppercase tracking-wide mb-1">Local / Sala</p>
                     <div className="flex items-center gap-1.5 text-sm font-semibold text-ink">
                       {selectedAppointment.mode === 'telehealth' ? <><Video size={16} className="text-pine"/> Online</> : <><MapPin size={16} className="text-ink-soft"/> {selectedAppointment.room === 'sala_2' ? 'Sala 2' : 'Sala 1'}</>}
                     </div>
                   </div>
                   {selectedAppointment.recurrence && selectedAppointment.recurrence !== 'none' && (
                     <div>
                       <p className="text-xs font-medium text-ink-soft uppercase tracking-wide mb-1">Repetição</p>
                       <div className="flex items-center gap-1.5 text-sm font-semibold text-pine">
                         <Repeat size={14}/> {selectedAppointment.recurrence === 'weekly' ? 'Semanal' : selectedAppointment.recurrence === 'monthly' ? 'Mensal' : 'Quinzenal'}
                       </div>
                     </div>
                   )}
                </div>

                {selectedAppointment.notes && (
                  <div className="pt-4 border-t border-line">
                    <p className="text-xs font-medium text-ink-soft uppercase tracking-wide mb-2 flex items-center gap-1.5">
                      <AlignLeft size={14}/> Notas
                    </p>
                    <div className="bg-amber-50/50 border border-amber-100/50 rounded-xl p-3 text-sm text-ink italic">
                      "{selectedAppointment.notes}"
                    </div>
                  </div>
                )}

                {/* BOTÕES DE AÇÃO DO AGENDAMENTO */}
                <div className="pt-6 mt-4 border-t border-line space-y-2">
                  {selectedAppointment.type === 'paciente' && selectedAppointment.status !== 'confirmed' && (
                    <Button 
                      onClick={() => updateStatus.mutate({ id: selectedAppointment.appointment_id, status: 'confirmed' })}
                      disabled={updateStatus.isPending}
                      className="w-full h-11 bg-mist hover:bg-sage/60 text-pine-dark font-semibold rounded-xl flex items-center justify-center gap-2 shadow-none transition-all"
                    >
                      <CheckCircle2 size={18} /> Confirmar Presença
                    </Button>
                  )}
                  
                  {selectedAppointment.patient_id && (
                    <Button 
                      onClick={() => navigate(`/patients/${selectedAppointment.patient_id}`)}
                      className="w-full h-11 bg-ink hover:bg-pine-dark text-white font-semibold rounded-xl flex items-center justify-center gap-2 transition-all"
                    >
                      Acessar Prontuário <ExternalLink size={18} />
                    </Button>
                  )}
                  
                  <Button 
                    onClick={() => {
                      if(window.confirm("Tem certeza que deseja cancelar este evento?")) {
                        remove.mutate(selectedAppointment.appointment_id);
                      }
                    }}
                    variant="ghost"
                    className="w-full h-11 text-ink-soft hover:text-rose-600 hover:bg-rose-50 font-semibold rounded-xl flex items-center justify-center gap-2 transition-all"
                  >
                    <Trash2 size={16} /> Cancelar Evento
                  </Button>
                </div>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>

    </div>
  );
}