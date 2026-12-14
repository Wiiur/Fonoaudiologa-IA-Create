import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { PageHeader } from "@/components/PageHeader";
import { StatCard } from "@/components/StatCard";
import { EmptyState } from "@/components/EmptyState";

import { TrendingUp, Clock, Wallet, Plus, CheckCircle2, ArrowUpRight, FileDigit, HeartPulse, ShieldCheck, AlertCircle, Receipt, ClipboardList, Send, User, RefreshCw } from "lucide-react";

export default function FinancialCenter() {
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState("dashboard");
  const [openExpense, setOpenExpense] = useState(false);
  const [openTiss, setOpenTiss] = useState(false);
  const [openNfse, setOpenNfse] = useState(false); 
  
  const [saqueAmount, setSaqueAmount] = useState("");
  const [saqueDestination, setSaqueDestination] = useState("");
  
  const [expenseForm, setExpenseForm] = useState({ description: "", amount: "", due_date: new Date().toISOString().split('T')[0] });
  const [tissForm, setTissForm] = useState({ convenio: "Unimed", amount: "", mes_referencia: "" });
  const [nfseForm, setNfseForm] = useState({ patient_id: "none", cpf: "", service: "Sessão de Fonoaudiologia", amount: "" });

  const { data: patients = [] } = useQuery({ queryKey: ["patients"], queryFn: async () => (await api.get("/patients")).data });
  const { data: dashboardData } = useQuery({ queryKey: ["finance_dashboard"], queryFn: async () => (await api.get("/finance/dashboard")).data });
  const { data: covenants = [] } = useQuery({ queryKey: ["covenants"], queryFn: async () => (await api.get("/finance/covenants")).data });
  const { data: nfseList = [] } = useQuery({ queryKey: ["nfse"], queryFn: async () => (await api.get("/finance/nfse")).data });
  
  const { data: balanceData } = useQuery({ queryKey: ['finance_balance'], queryFn: async () => (await api.get('/finance/balance')).data });
  const { data: withdrawalsHistory = [] } = useQuery({ queryKey: ['withdrawals_history'], queryFn: async () => (await api.get('/finance/bank/statement')).data.historico || [] });
  const { data: vaultConfig } = useQuery({ queryKey: ['vault_config'], queryFn: async () => (await api.get('/finance/vault')).data });
  const { data: packages = [] } = useQuery({ queryKey: ["packages"], queryFn: async () => (await api.get("/packages")).data });

  // Helper para atualizar todas as queries financeiras simultaneamente
  const refreshAllFinance = () => {
    qc.invalidateQueries({ queryKey: ["packages"] });
    qc.invalidateQueries({ queryKey: ["finance_dashboard"] });
    qc.invalidateQueries({ queryKey: ["finance_balance"] });
    qc.invalidateQueries({ queryKey: ["withdrawals_history"] });
  };

  const markAsPaidManual = useMutation({
    mutationFn: async (pkgId) => (await api.put(`/packages/${pkgId}/pay`)).data,
    onSuccess: () => {
      toast.success("Baixa manual realizada! O sistema já contabilizou este valor como Receita.");
      refreshAllFinance();
    }
  });

  const syncPixPayments = useMutation({
    mutationFn: async () => (await api.post("/finance/pix/sync")).data,
    onSuccess: (data) => {
      if (data.updated > 0) {
        toast.success(data.msg);
      } else {
        toast.info("Nenhuma nova confirmação de Pix encontrada no banco ainda.");
      }
      refreshAllFinance();
    },
    onError: (err) => {
      toast.error(err.response?.data?.detail || "Erro ao sincronizar com o banco Asaas.");
    }
  });

  const createExpense = useMutation({
    mutationFn: async () => (await api.post("/finance/expenses", { ...expenseForm, amount: Number(expenseForm.amount) })).data,
    onSuccess: () => {
      toast.success("Despesa registrada no painel!");
      setExpenseForm({ description: "", amount: "", due_date: new Date().toISOString().split('T')[0] });
      refreshAllFinance();
      setOpenExpense(false);
    },
  });

  const generateTiss = useMutation({
    mutationFn: async () => (await api.post("/finance/covenants/tiss", { ...tissForm, amount: Number(tissForm.amount) })).data,
    onSuccess: () => { 
      toast.success("Lote TISS registrado com sucesso!"); 
      qc.invalidateQueries({ queryKey: ["covenants"] }); 
      setOpenTiss(false);
      setTissForm({ convenio: "Unimed", amount: "", mes_referencia: "" });
    }
  });

  const emitNFSe = useMutation({
    mutationFn: async () => {
      const patientName = nfseForm.patient_id !== "none" 
        ? patients.find(p => p.patient_id === nfseForm.patient_id)?.name || "Paciente Avulso" 
        : "Paciente Avulso";
      
      const payload = {
        patient_name: patientName,
        cpf: nfseForm.cpf,
        service: nfseForm.service,
        amount: Number(nfseForm.amount)
      };
      return (await api.post("/finance/nfse/emit", payload)).data;
    },
    onSuccess: () => { 
      toast.success("Nota Fiscal emitida e enviada para a prefeitura com sucesso!"); 
      qc.invalidateQueries({ queryKey: ["nfse"] }); 
      setOpenNfse(false);
      setNfseForm({ patient_id: "none", cpf: "", service: "Sessão de Fonoaudiologia", amount: "" });
    }
  });

  const requestWithdrawal = useMutation({
    mutationFn: async () => (await api.post("/finance/bank/withdraw", { amount: Number(saqueAmount.toString().replace(',', '.')), destination: saqueDestination })).data,
    onSuccess: () => { 
      toast.success("Saque realizado! O valor foi transferido para sua chave PIX."); 
      refreshAllFinance();
      setSaqueAmount(""); 
      setSaqueDestination(""); 
    },
    onError: (error) => {
      toast.error(error.response?.data?.detail || 'Erro ao solicitar saque.');
    }
  });

  const handleWithdraw = (e) => {
    e.preventDefault();
    const amount = parseFloat(saqueAmount.toString().replace(',', '.'));
    
    if (isNaN(amount) || amount <= 0) return toast.error('Insira um valor válido.');
    if (amount > (balanceData?.available_balance || 0)) return toast.error('Saldo insuficiente para este saque.');
    if (vaultConfig?.status !== 'configured') return toast.error('Configure o seu Cofre (em Configurações) primeiro.');

    requestWithdrawal.mutate();
  };

  const handleDownloadXML = (c) => {
    const xmlContent = `<?xml version="1.0" encoding="UTF-8"?>
<mensagemTISS xmlns="http://www.ans.gov.br/padroes/tiss/schemas">
  <cabecalho>
    <identificacaoTransacao>
      <tipoTransacao>ENVIO_LOTE_GUIAS</tipoTransacao>
      <dataRegistroTransacao>${new Date().toISOString().split('T')[0]}</dataRegistroTransacao>
    </identificacaoTransacao>
    <origem><registroANS>123456</registroANS></origem>
    <destino><cnpjOperadora>12345678000190</cnpjOperadora></destino>
  </cabecalho>
  <prestadorParaOperadora>
    <loteGuias>
      <numeroLote>${c.lote_id}</numeroLote>
      <valorTotal>${c.amount}</valorTotal>
    </loteGuias>
  </prestadorParaOperadora>
</mensagemTISS>`;

    const blob = new Blob([xmlContent], { type: "application/xml" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `LOTE_TISS_${c.convenio}_${c.mes_referencia.replace('/', '-')}.xml`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    toast.success("Arquivo XML (TISS) baixado com sucesso!");
  };

  const handleDownloadRepasse = async () => {
    toast.info("Gerando PDF com o padrão visual da clínica...");
    try {
      const response = await api.get('/finance/covenants/repasse/pdf', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `Folha_Repasse_${new Date().toISOString().split('T')[0]}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast.success("PDF de Fechamento baixado com sucesso!");
    } catch {
      toast.error("Erro ao gerar o PDF de Repasse. Verifique a conexão com o servidor.");
    }
  };

  const handleDownloadDMED = async () => {
    toast.info("Varrendo pagamentos e montando arquivo DMED...");
    try {
      const response = await api.get('/finance/dmed/export', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `DMED_Receita_Federal_${new Date().getFullYear()}.csv`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast.success("Lote fiscal exportado com sucesso! Envie o arquivo gerado para o seu contador.");
    } catch {
      toast.error("Erro ao processar dados da Receita.");
    }
  };

  const formatCurrency = (val) => (val || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
  const monthlyData = dashboardData?.monthly_data || [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  const maxRevenue = Math.max(...monthlyData, 1); 
  const monthLabels = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];

  return (
    <div className="p-4 md:p-8 lg:p-10 max-w-[1600px] mx-auto">
      
      <PageHeader title="Faturamento" description="Receitas, despesas, mensalidades, convênios, fiscal e conta de recebimentos." />

      <div role="tablist" aria-label="Seções do faturamento" className="flex overflow-x-auto border-b border-line mb-8">
        {[
          { id: "dashboard", label: "Visão geral", icon: TrendingUp },
          { id: "control", label: "Mensalidades", icon: ClipboardList },
          { id: "covenants", label: "Convênios e repasses", icon: HeartPulse },
          { id: "fiscal", label: "Fiscal e NFS-e", icon: FileDigit },
          { id: "bank", label: "Conta", icon: Wallet },
        ].map((tab) => (
          <button
            key={tab.id} role="tab" aria-selected={activeTab === tab.id} onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-2 px-4 sm:px-5 py-3 font-bold text-sm transition-colors border-b-2 whitespace-nowrap ${activeTab === tab.id ? "border-pine text-pine" : "border-transparent text-ink-soft hover:text-ink hover:bg-mist"}`}
          >
            <tab.icon size={16} aria-hidden="true" /> {tab.label}
          </button>
        ))}
      </div>

      {/* ABA 1: DASHBOARD */}
      {activeTab === "dashboard" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            
            <StatCard label="Receitas recebidas" value={formatCurrency(balanceData?.total_earned)} icon={ArrowUpRight} />

            <StatCard label="Despesas a pagar" value={formatCurrency(balanceData?.total_expenses)} tone="neutral">
              <div className="mt-3">
                <Dialog open={openExpense} onOpenChange={setOpenExpense}>
                  <DialogTrigger asChild>
                    <button aria-label="Registrar nova despesa" className="text-pine bg-mist hover:bg-sage px-2 py-1 rounded text-sm font-bold flex items-center gap-1 transition-colors"><Plus size={14} aria-hidden="true"/> Nova</button>
                  </DialogTrigger>
                  <DialogContent className="max-w-sm bg-white rounded-2xl p-6 border-line">
                    <DialogHeader><DialogTitle className="font-heading text-ink">Registrar despesa</DialogTitle></DialogHeader>
                    <div className="space-y-4 mt-2">
                      <div><Label className="text-sm font-bold text-ink mb-1 block">Descrição (Ex: Aluguel)</Label><Input value={expenseForm.description} onChange={(e) => setExpenseForm({...expenseForm, description: e.target.value})} className="bg-white"/></div>
                      <div><Label className="text-sm font-bold text-ink mb-1 block">Valor a pagar (R$)</Label><Input type="number" step="0.01" value={expenseForm.amount} onChange={(e) => setExpenseForm({...expenseForm, amount: e.target.value})} className="bg-white"/></div>
                      <div><Label className="text-sm font-bold text-ink mb-1 block">Vencimento</Label><Input type="date" value={expenseForm.due_date} onChange={(e) => setExpenseForm({...expenseForm, due_date: e.target.value})} className="bg-white"/></div>
                      <Button onClick={() => createExpense.mutate()} disabled={createExpense.isPending || !expenseForm.description} className="w-full bg-pine hover:bg-pine-dark text-white font-bold h-11 rounded-xl">Salvar despesa</Button>
                    </div>
                  </DialogContent>
                </Dialog>
              </div>
            </StatCard>

            <StatCard label="A receber (pendente)" value={formatCurrency(balanceData?.total_pending)} icon={Clock} tone="neutral" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-xl p-6 border border-line h-72 flex flex-col overflow-hidden">
              <h3 className="font-bold text-ink mb-4">Receitas dos últimos 12 meses</h3>
              <div className="flex-1 flex items-end gap-1.5 sm:gap-2.5 justify-between pt-4 border-b border-line pb-2">
                {monthlyData.map((val, i) => {
                  const heightPct = (val / maxRevenue) * 100;
                  return (
                    <div key={i} className="w-full bg-sage rounded-t-md relative group hover:bg-pine transition-colors" style={{ height: `${heightPct}%`, minHeight: '6px' }}>
                      <div className="absolute -top-7 left-1/2 -translate-x-1/2 text-xs font-bold text-ink bg-white border border-line px-1.5 py-0.5 rounded opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap z-10 shadow-sm">
                        R$ {Number(val).toFixed(0)}
                      </div>
                    </div>
                  )
                })}
              </div>
              <div className="flex justify-between mt-2 text-xs text-ink-soft">
                {monthLabels.map(m => <span key={m}>{m}</span>)}
              </div>
            </div>
            
            <div className="bg-white rounded-xl p-6 border border-line flex flex-col h-72">
              <h3 className="font-bold text-ink mb-4 shrink-0">A receber e a pagar</h3>
              <div className="space-y-3 flex-1 overflow-y-auto pr-2">
                {!dashboardData?.transactions || dashboardData.transactions.length === 0 ? (
                  <div className="text-center text-sm text-ink-soft py-8">Nenhuma movimentação pendente.</div>
                ) : (
                  dashboardData.transactions.map((t, idx) => (
                    <div key={idx} className="flex justify-between items-center p-3 border border-line rounded-xl bg-mist hover:bg-mist transition-colors">
                      <div className="overflow-hidden pr-3">
                        <p className="font-bold text-sm text-ink truncate">{t.title}</p>
                        <p className={`text-xs mt-0.5 ${t.type === 'expense' ? 'text-coral' : 'text-ink-soft'}`}>
                          {t.type === 'expense' ? `Vence: ${t.date.split('-').reverse().join('/')}` : `Gerado: ${t.date.split('-').reverse().join('/')}`}
                        </p>
                      </div>
                      <span className={`font-bold shrink-0 tabular-nums ${t.type === 'expense' ? 'text-coral' : 'text-pine'}`}>
                        {t.type === 'expense' ? '- ' : '+ '}{formatCurrency(t.amount)}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ABA: CONTROLE DE MENSALIDADES E INADIMPLÊNCIA */}
      {activeTab === "control" && (
        <div className="space-y-6">
          <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
            <div>
              <h2 className="font-heading font-bold text-xl text-ink">Mensalidades e pagamentos</h2>
              <p className="text-sm text-ink-soft mt-1">Quem pagou, quem está pendente e sincronização de Pix.</p>
            </div>
            
            <div className="flex flex-wrap items-center gap-4 w-full md:w-auto justify-between md:justify-end">
              <div className="flex items-center gap-4 text-sm font-bold">
                <div className="flex items-center gap-1.5"><span aria-hidden="true" className="w-3 h-3 rounded-full bg-pine"></span> Pagos</div>
                <div className="flex items-center gap-1.5"><span aria-hidden="true" className="w-3 h-3 rounded-full bg-ochre"></span> Pendentes</div>
              </div>

              <Button 
                onClick={() => syncPixPayments.mutate()} 
                disabled={syncPixPayments.isPending}
                variant="outline"
                className="border-line bg-white text-pine hover:bg-mist font-bold rounded-xl h-10 px-4"
              >
                <RefreshCw size={15} className={`mr-2 ${syncPixPayments.isPending ? "animate-spin" : ""}`} />
                {syncPixPayments.isPending ? "Consultando…" : "Sincronizar Pix"}
              </Button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
            {packages.length === 0 && <EmptyState className="col-span-full" title="Nenhuma cobrança ainda" description="Gere uma cobrança Pix na ficha do paciente para ela aparecer aqui." />}
            
            {packages.map((p) => {
              const isPaid = p.status === "paid";
              const patientName = patients.find(pat => pat.patient_id === p.patient_id)?.name || p.patient_name || "Paciente Avulso";
              const patientPhone = patients.find(pat => pat.patient_id === p.patient_id)?.phone?.replace(/\D/g, '') || "";

              const handleSendReminder = () => {
                const msg = `Olá, ${patientName.split(" ")[0]}! Passando para lembrar sobre o pagamento do plano: *${p.name}* (R$ ${Number(p.amount).toFixed(2)}).\n\nQualquer dúvida, estamos à disposição!`;
                if (patientPhone) window.open(`https://wa.me/55${patientPhone}?text=${encodeURIComponent(msg)}`, '_blank');
                else { navigator.clipboard.writeText(msg); toast.warning("Sem telefone. Mensagem copiada!"); }
              };

              return (
                <div key={p.package_id} className={`bg-white border rounded-xl p-6 flex flex-col h-full ${isPaid ? 'border-line' : 'border-ochre'}`}>
                  <div className="flex items-start justify-between mb-4 border-b border-line pb-4">
                    <div>
                      <div className="flex items-center gap-2 mb-2">
                        <span className="bg-mist text-ink-soft text-xs font-bold px-2 py-0.5 rounded">{p.payment_type || 'Plano'}</span>
                      </div>
                      <h3 className="font-bold text-ink text-base leading-tight truncate">{p.name}</h3>
                      <div className="mt-2 flex items-center gap-2 text-sm text-ink-soft">
                        <User size={14} aria-hidden="true" className="text-pine" /> {patientName}
                      </div>
                    </div>
                    <div className={`shrink-0 px-3 py-1 rounded-full text-xs font-bold flex items-center gap-1.5 border ${isPaid ? "bg-mist text-pine border-line" : "bg-mist text-ink border-ochre"}`}>
                      {isPaid ? <><CheckCircle2 size={12}/> Quitado</> : <><Clock size={12}/> Pendente</>}
                    </div>
                  </div>
                  
                  <div className="flex-1">
                    <div className="font-heading text-3xl font-bold text-ink tabular-nums">{formatCurrency(Number(p.amount))}</div>
                    {isPaid && p.payment_method === 'manual' && (
                      <p className="text-xs text-ink-soft mt-2 border border-line bg-mist px-2 py-1 rounded w-fit">Baixa manual</p>
                    )}
                  </div>
                  
                  <div className="mt-6 pt-4 border-t border-line space-y-2">
                    {!isPaid ? (
                      <div className="flex flex-col gap-2">
                        <Button 
                          onClick={() => {
                            if(window.confirm("Tem certeza que o paciente já pagou este valor (ex: em dinheiro/maquininha na clínica)?")) {
                              markAsPaidManual.mutate(p.package_id);
                            }
                          }}
                          disabled={markAsPaidManual.isPending}
                          className="w-full h-10 text-sm font-bold rounded-xl bg-pine hover:bg-pine-dark text-white"
                        >
                          <CheckCircle2 className="mr-2" size={14} /> Dar Baixa Manual (Marcar Pago)
                        </Button>
                        <Button variant="outline" onClick={handleSendReminder} className="w-full h-9 text-sm font-bold border-line text-ink hover:bg-mist rounded-xl">
                          <Send size={14} aria-hidden="true" className="mr-1.5"/> Enviar lembrete no WhatsApp
                        </Button>
                      </div>
                    ) : (
                      <Button variant="outline" className="w-full h-10 text-sm font-bold rounded-xl border-line text-ink-soft cursor-not-allowed">
                        <Receipt className="mr-2" size={14} /> Pagamento já finalizado
                      </Button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* ABA 2: CONVÊNIOS E REPASSES */}
      {activeTab === "covenants" && (
        <div className="space-y-6">
          <div>
            <h2 className="font-heading font-bold text-xl text-ink">Convênios e repasses</h2>
            <p className="text-sm text-ink-soft mt-1">Lotes TISS em XML para a operadora e fechamento de repasses.</p>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="bg-white border border-line rounded-xl p-6 flex flex-col h-full">
              <div className="flex justify-between items-center mb-4 border-b border-line pb-3">
                <h3 className="font-bold text-ink">Lotes de Convênio (A Receber)</h3>
                <Dialog open={openTiss} onOpenChange={setOpenTiss}>
                  <DialogTrigger asChild>
                    <Button variant="outline" className="h-8 text-sm font-bold border-line text-pine hover:bg-mist"><Plus size={14} aria-hidden="true" className="mr-1"/> Novo lote</Button>
                  </DialogTrigger>
                  <DialogContent className="max-w-sm bg-white rounded-2xl p-6 border-line">
                    <DialogHeader><DialogTitle className="font-heading text-ink">Gerar lote TISS</DialogTitle></DialogHeader>
                    <div className="space-y-4 mt-2">
                      <div>
                        <Label className="text-sm font-bold text-ink mb-1 block">Operadora de Saúde</Label>
                        <Select value={tissForm.convenio} onValueChange={(v) => setTissForm({...tissForm, convenio: v})}>
                          <SelectTrigger className="bg-white"><SelectValue/></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="Unimed">Unimed</SelectItem>
                            <SelectItem value="Bradesco Saúde">Bradesco Saúde</SelectItem>
                            <SelectItem value="SulAmérica">SulAmérica</SelectItem>
                            <SelectItem value="Amil">Amil</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div>
                        <Label className="text-sm font-bold text-ink mb-1 block">Mês de Referência (MM/YYYY)</Label>
                        <Input value={tissForm.mes_referencia} onChange={(e) => setTissForm({...tissForm, mes_referencia: e.target.value})} placeholder="Ex: 10/2026" className="bg-white"/>
                      </div>
                      <div>
                        <Label className="text-sm font-bold text-ink mb-1 block">Valor Total das Guias (R$)</Label>
                        <Input type="number" step="0.01" value={tissForm.amount} onChange={(e) => setTissForm({...tissForm, amount: e.target.value})} placeholder="Ex: 2450.00" className="bg-white"/>
                      </div>
                      <Button onClick={() => generateTiss.mutate()} disabled={generateTiss.isPending || !tissForm.amount || !tissForm.mes_referencia} className="w-full bg-pine hover:bg-pine-dark text-white font-bold h-11 rounded-xl mt-2">
                        Salvar lote
                      </Button>
                    </div>
                  </DialogContent>
                </Dialog>
              </div>
              
              <div className="space-y-3 flex-1 overflow-y-auto">
                {covenants.length === 0 ? <p className="text-sm text-ink-soft italic text-center py-8">Nenhum lote TISS gerado.</p> : covenants.map(c => (
                  <div key={c.lote_id} className="p-3 border border-line rounded-xl bg-mist flex justify-between items-center hover:border-line transition-colors">
                    <div>
                      <p className="font-bold text-sm text-ink">Lote {c.convenio}</p>
                      <p className="text-xs text-ink-soft mt-0.5">Ref.: {c.mes_referencia}</p>
                      <p className="text-xs font-bold text-ink mt-1 bg-mist w-fit px-1.5 rounded">{c.status}</p>
                    </div>
                    <div className="text-right">
                      <span className="font-bold text-ink block">{formatCurrency(c.amount)}</span>
                      <button onClick={() => handleDownloadXML(c)} aria-label={`Baixar XML do lote ${c.convenio}`} className="text-sm text-pine font-bold mt-1 hover:underline">Baixar XML</button>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-white border border-line rounded-xl p-6">
              <h3 className="font-bold text-ink mb-4 border-b border-line pb-3">Repasses e comissões</h3>
              <div className="p-4 border border-line bg-mist rounded-xl mb-4">
                <div className="text-sm text-ink-soft mb-1">Regra padrão da clínica</div>
                <div className="font-bold text-ink">Clínica: 30% · Profissional: 70%</div>
              </div>
              <Button onClick={handleDownloadRepasse} className="w-full bg-pine hover:bg-pine-dark text-white h-10 rounded-xl font-bold">Fechar folha de repasse (PDF)</Button>
            </div>
          </div>
        </div>
      )}

      {/* ABA 3: FISCAL E NFSE */}
      {activeTab === "fiscal" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            
            <div className="bg-white border border-line rounded-xl p-6 flex flex-col justify-between">
              <div>
                <div className="flex justify-between items-start mb-2">
                  <h3 className="font-bold text-ink text-lg">Notas fiscais (NFS-e)</h3>
                  
                  <Dialog open={openNfse} onOpenChange={setOpenNfse}>
                    <DialogTrigger asChild>
                      <Button className="bg-pine hover:bg-pine-dark text-white h-9 font-bold rounded-xl text-sm"><Plus size={14} aria-hidden="true" className="mr-1"/> Nova NFS-e</Button>
                    </DialogTrigger>
                    <DialogContent className="max-w-sm bg-white rounded-2xl p-6 border-line">
                      <DialogHeader><DialogTitle className="font-heading text-ink">NFS-e avulsa</DialogTitle></DialogHeader>
                      <div className="space-y-4 mt-2">
                        <div>
                          <Label className="text-sm font-bold text-ink mb-1 block">Vincular Paciente</Label>
                          <Select value={nfseForm.patient_id} onValueChange={(v) => setNfseForm({...nfseForm, patient_id: v})}>
                            <SelectTrigger className="bg-white h-11"><SelectValue placeholder="Cliente Avulso" /></SelectTrigger>
                            <SelectContent>
                              <SelectItem value="none">Cliente Avulso (Sem cadastro)</SelectItem>
                              {patients.map((p) => <SelectItem key={p.patient_id} value={p.patient_id}>{p.name}</SelectItem>)}
                            </SelectContent>
                          </Select>
                        </div>
                        <div><Label className="text-sm font-bold text-ink mb-1 block">CPF do Tomador</Label><Input value={nfseForm.cpf} onChange={(e) => setNfseForm({...nfseForm, cpf: e.target.value})} placeholder="000.000.000-00" className="bg-white h-11 font-mono"/></div>
                        <div><Label className="text-sm font-bold text-ink mb-1 block">Descrição do Serviço</Label><Input value={nfseForm.service} onChange={(e) => setNfseForm({...nfseForm, service: e.target.value})} className="bg-white h-11"/></div>
                        <div><Label className="text-sm font-bold text-ink mb-1 block">Valor da Nota (R$)</Label><Input type="number" step="0.01" value={nfseForm.amount} onChange={(e) => setNfseForm({...nfseForm, amount: e.target.value})} className="bg-white h-11"/></div>
                        <Button onClick={() => emitNFSe.mutate()} disabled={emitNFSe.isPending || !nfseForm.amount || !nfseForm.cpf} className="w-full bg-pine hover:bg-pine-dark text-white font-bold h-11 rounded-xl mt-2">
                          Salvar rascunho NFS-e (emissão em breve)
                        </Button>
                      </div>
                    </DialogContent>
                  </Dialog>
                </div>
                
                <div className="space-y-3 mb-6 mt-4">
                  {nfseList.length === 0 ? <p className="text-sm text-ink-soft italic">Nenhuma NFSe emitida no sistema.</p> : nfseList.map(n => (
                    <div key={n.nfse_id} className="p-3 border border-line bg-mist rounded-xl flex justify-between items-center">
                      <div>
                        <p className="font-bold text-sm text-ink">Nota 00{n.numero_nota}</p>
                        <p className="text-xs text-ink-soft">{n.prefeitura}</p>
                      </div>
                      <div className="text-right">
                        <span className="font-bold text-ink text-sm block">{formatCurrency(n.amount)}</span>
                        <span className="text-xs text-pine mt-1 flex items-center justify-end gap-1"><CheckCircle2 size={12} aria-hidden="true"/> Registrada</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
            
            <div className="bg-white border border-line rounded-xl p-6 flex flex-col">
              <div>
                <h3 className="font-bold text-ink text-lg mb-2">Carnê-leão e DMED</h3>
                <p className="text-sm text-ink-soft mb-6">Sincronize os dados (CPF e Valores) gerando a planilha de exportação para a Receita Federal.</p>
              </div>
              <Button onClick={handleDownloadDMED} variant="outline" className="w-full border-line text-pine hover:bg-mist h-11 font-bold rounded-xl mt-auto">
                Baixar lote anual (exportação DMED)
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* ABA 4: PSICOBANK / CONTA DIGITAL */}
      {activeTab === "bank" && (
        <div className="max-w-3xl mx-auto space-y-6 mt-4">
          
          {vaultConfig?.status !== 'configured' && (
            <div className="bg-mist border border-ochre p-4 rounded-xl flex items-start gap-3">
              <AlertCircle size={20} className="text-ink shrink-0 mt-0.5" />
              <div>
                <h4 className="font-bold text-ink">Conta de recebimentos não configurada</h4>
                <p className="text-sm text-ink mt-1">Para realizar saques, cadastre seu banco ou chave Pix em <strong>Configurações {">"} Cofre</strong>.</p>
              </div>
            </div>
          )}

          <div className="bg-ink rounded-2xl p-6 sm:p-8 text-white">
            <div className="text-sm font-bold text-sage flex items-center gap-2">
              <Wallet size={16} aria-hidden="true"/> Conta de recebimentos
            </div>
            <p className="text-sm text-sage mt-8 mb-1">Saldo disponível para saque</p>
            <h2 className="text-4xl sm:text-5xl font-heading font-bold tabular-nums">{formatCurrency(balanceData?.available_balance || 0)}</h2>
          </div>

          <div className="bg-white border border-line rounded-xl p-6 mb-6">
            <h3 className="font-bold text-ink mb-4 border-b border-line pb-3">Transferir via Pix</h3>
            
            <form onSubmit={handleWithdraw}>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                <div>
                  <Label className="text-sm font-bold text-ink mb-1.5 block">Valor do Saque (R$)</Label>
                  <Input type="number" step="0.01" placeholder="Ex: 150.00" value={saqueAmount} onChange={e => setSaqueAmount(e.target.value)} className="h-12 bg-mist border-line text-lg" />
                </div>
                <div>
                  <Label className="text-sm font-bold text-ink mb-1.5 block">Chave Pix de Destino</Label>
                  <Input type="text" placeholder="CPF, E-mail, Celular ou Aleatória" value={saqueDestination} onChange={e => setSaqueDestination(e.target.value)} className="h-12 bg-mist border-line" />
                </div>
              </div>
              
              <Button 
                type="submit"
                disabled={!saqueAmount || !saqueDestination || requestWithdrawal.isPending || Number(saqueAmount) > (balanceData?.available_balance || 0) || vaultConfig?.status !== 'configured'} 
                className="w-full h-12 rounded-xl bg-pine hover:bg-pine-dark text-white font-bold text-base"
              >
                {requestWithdrawal.isPending ? "Processando..." : "Confirmar Transferência"}
              </Button>
              
              {Number(saqueAmount) > (balanceData?.available_balance || 0) && (
                 <p role="alert" className="text-sm text-coral font-bold mt-2 text-center">Saldo insuficiente para este saque.</p>
              )}
            </form>
          </div>

          <div className="bg-white border border-line rounded-xl p-6">
            <h3 className="font-bold text-ink mb-4 border-b border-line pb-3">Histórico de saques</h3>
            <div className="space-y-4">
              {withdrawalsHistory.length === 0 ? <p className="text-sm text-ink-soft italic">Nenhum saque solicitado.</p> : withdrawalsHistory.map((s, index) => (
                <div key={index} className="flex justify-between items-center bg-mist p-4 rounded-2xl border border-line hover:border-line transition-colors">
                  <div className="flex items-center gap-4">
                    <div aria-hidden="true" className="w-10 h-10 rounded-full bg-mist text-coral flex items-center justify-center shrink-0">
                      <ArrowUpRight size={20}/>
                    </div>
                    <div>
                      <p className="font-bold text-sm text-ink">Transferência Pix</p>
                      <div className="flex items-center gap-2 mt-0.5">
                        <p className="text-xs text-ink-soft">{new Date(s.requested_at || s.created_at).toLocaleDateString('pt-BR')}</p>
                        {s.status === 'PROCESSING' && <span className="bg-mist text-ink text-xs px-2 py-0.5 rounded font-bold border border-ochre">Em processamento</span>}
                        {(s.status === 'PAID' || s.status === 'COMPLETED') && <span className="bg-mist text-pine text-xs px-2 py-0.5 rounded font-bold">Concluído</span>}
                      </div>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="font-bold text-coral text-lg tabular-nums">- {formatCurrency(s.amount)}</p>
                    <p className="text-xs text-ink-soft mt-1">Chave: {s.destination || "***"}</p>
                  </div>
                </div>
              ))}
            </div>
            
            <div className="mt-6 flex items-center gap-2 text-sm text-ink-soft bg-mist p-3 rounded-lg border border-line">
              <ShieldCheck size={16} aria-hidden="true" className="text-pine shrink-0" />
              As transações são protegidas e auditadas pelo sistema bancário. Saques via PIX geralmente compensam em segundos.
            </div>
          </div>
        </div>
      )}

    </div>
  );
}