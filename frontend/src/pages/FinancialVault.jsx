import React, { useState, useEffect } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Lock, ShieldCheck, CheckCircle2, Building2, CreditCard, Calculator, Trash2, Plus, BadgePercent } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import api from "@/lib/api";

// Taxa padrão por Pix pago (você pode ajustar conforme sua margem sobre o Asaas)
const PIX_FEE_FIXED = 1.99;

const BANCOS_POPULARES = [
  { code: "341", name: "Itaú Unibanco" },
  { code: "033", name: "Santander" },
  { code: "237", name: "Bradesco" },
  { code: "001", name: "Banco do Brasil" },
  { code: "104", name: "Caixa Econômica" },
  { code: "260", name: "Nubank" },
  { code: "077", name: "Banco Inter" },
  { code: "336", name: "C6 Bank" },
  { code: "290", name: "PagBank" },
];

export default function FinancialVault() {
  const qc = useQueryClient();
  const [editMode, setEditMode] = useState(false);
  const [simValue, setSimValue] = useState("150");
  const [showCardForm, setShowCardForm] = useState(false);

  // Formulário White-Label de Abertura/Configuração de Recebimentos
  const [formData, setFormData] = useState({
    holder_name: "",
    cpf_cnpj: "",
    birth_date: "",
    phone: "",
    postal_code: "",
    address: "",
    monthly_income: "5000",
    pix_key: "",
    bank_code: "341",
    agency: "",
    account: "",
    account_type: "corrente",
    accepted_fee_terms: true,
  });

  // Formulário de Cartão de Crédito do Doutor (Settings)
  const [cardForm, setCardForm] = useState({
    holder_name: "",
    number: "",
    expiry: "",
    cvv: "",
    cpf_holder: "",
  });

  const { data: savedData, isLoading } = useQuery({
    queryKey: ["vault_config"],
    queryFn: async () => (await api.get("/finance/vault")).data,
  });

  useEffect(() => {
    if (savedData) {
      if (savedData.status === "configured") {
        setEditMode(false);
        setFormData((prev) => ({
          ...prev,
          holder_name: savedData.holder_name || "",
          cpf_cnpj: savedData.cpf_cnpj || "",
          phone: savedData.phone || "",
          postal_code: savedData.postal_code || "",
          address: savedData.address || "",
          bank_code: savedData.bank_code || "341",
          agency: savedData.agency || "",
          accepted_fee_terms: true,
        }));
      } else {
        setEditMode(true);
      }
    }
  }, [savedData]);

  const saveVaultMutation = useMutation({
    mutationFn: async (payload) => (await api.post("/finance/vault", payload)).data,
    onSuccess: (res) => {
      toast.success(res.msg || "Conta de recebimentos ativada com sucesso!");
      setEditMode(false);
      qc.invalidateQueries({ queryKey: ["vault_config"] });
      qc.invalidateQueries({ queryKey: ["finance_balance"] });
    },
    onError: (err) => {
      toast.error(err.response?.data?.detail || "Erro ao ativar conta de recebimentos.");
    },
  });

  const saveCardMutation = useMutation({
    mutationFn: async (payload) => (await api.post("/finance/card", payload)).data,
    onSuccess: () => {
      toast.success("Cartão de crédito validado e vinculado à sua conta!");
      setShowCardForm(false);
      setCardForm({ holder_name: "", number: "", expiry: "", cvv: "", cpf_holder: "" });
      qc.invalidateQueries({ queryKey: ["vault_config"] });
    },
    onError: (err) => {
      toast.error(err.response?.data?.detail || "Não foi possível salvar o cartão.");
    },
  });

  const removeCardMutation = useMutation({
    mutationFn: async () => (await api.delete("/finance/card")).data,
    onSuccess: () => {
      toast.success("Cartão removido com sucesso.");
      qc.invalidateQueries({ queryKey: ["vault_config"] });
    },
  });

  const handleSubmitVault = (e) => {
    e.preventDefault();
    if (!formData.cpf_cnpj.trim() || !formData.pix_key.trim()) {
      return toast.error("Informe pelo menos o CPF/CNPJ e sua Chave PIX principal.");
    }
    if (!formData.accepted_fee_terms) {
      return toast.error("Você precisa concordar com a política de taxas operacionais do Pix.");
    }
    saveVaultMutation.mutate(formData);
  };

  const handleSubmitCard = (e) => {
    e.preventDefault();
    const cleanNum = cardForm.number.replace(/\D/g, "");
    if (cleanNum.length < 13) {
      return toast.error("Número de cartão inválido.");
    }
    saveCardMutation.mutate(cardForm);
  };

  if (isLoading) {
    return (
      <div role="status" className="max-w-5xl mx-auto p-8 bg-white rounded-xl border border-line text-center text-ink-soft animate-pulse text-sm">
        Carregando o cofre…
      </div>
    );
  }

  const isConfigured = savedData?.status === "configured";
  const feePerPix = savedData?.pix_fee ?? PIX_FEE_FIXED;
  const numericSim = Math.max(0, parseFloat(simValue.toString().replace(",", ".")) || 0);
  const netSim = Math.max(0, numericSim - (numericSim > 0 ? feePerPix : 0));

  return (
    <div className="max-w-5xl mx-auto space-y-8">
      
      {/* ================================================================= */}
      {/* BLOCO 1: TRANSPARÊNCIA DE TAXAS PIX & SIMULADOR DE LÍQUIDO        */}
      {/* ================================================================= */}
      <div className="bg-ink rounded-2xl p-6 md:p-8 text-white">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 space-y-4">
            <div className="inline-flex items-center gap-2 border border-white/20 px-3 py-1 rounded-full text-xs font-bold text-ochre">
              <BadgePercent size={14} aria-hidden="true" /> Taxas do Pix
            </div>
            <h2 className="font-heading text-2xl md:text-3xl font-bold leading-tight">
              Receba dos seus pacientes via Pix sem criar conta em bancos externos.
            </h2>
            <p className="text-sm text-sage leading-relaxed">
              Cadastre sua chave de repasse aqui e emita QR Codes Pix com baixa automática. Emitir é gratuito; a taxa de liquidação só é cobrada quando o paciente paga — veja no simulador.
            </p>
          </div>

          {/* Simulador de recebimento líquido */}
          <div className="lg:col-span-5 bg-white text-ink rounded-xl p-5">
            <div className="flex items-center gap-2 text-sm font-bold text-ink mb-3">
              <Calculator size={16} aria-hidden="true" className="text-pine" /> Simulador de recebimento líquido
            </div>
            <label htmlFor="vault-sim-value" className="text-sm font-bold text-ink block mb-1">
              Se você cobrar do paciente (R$):
            </label>
            <Input
              id="vault-sim-value"
              type="number"
              inputMode="decimal"
              value={simValue}
              onChange={(e) => setSimValue(e.target.value)}
              className="h-11 bg-mist font-heading text-lg font-bold border-line mb-4"
            />
            <div className="space-y-2 text-sm border-t border-line pt-3">
              <div className="flex justify-between text-ink-soft">
                <span>Valor pago pelo paciente:</span>
                <span className="font-bold text-ink">R$ {numericSim.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-coral">
                <span>Taxa de liquidação Pix:</span>
                <span className="font-bold">- R$ {(numericSim > 0 ? feePerPix : 0).toFixed(2)}</span>
              </div>
              <div className="flex justify-between items-center bg-mist border border-line p-3 rounded-xl mt-2">
                <span className="font-bold text-ink">Você recebe líquido:</span>
                <span className="font-heading text-xl font-bold text-pine">
                  R$ {netSim.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ================================================================= */}
      {/* BLOCO 2: CADASTRO WHITE-LABEL DO COFRE (SEM SAIR DO SISTEMA)      */}
      {/* ================================================================= */}
      <div className="p-6 md:p-8 bg-white rounded-xl border border-line">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-line pb-5 mb-6">
          <div className="flex items-center gap-4">
            <div aria-hidden="true" className="p-3 bg-mist text-pine rounded-xl">
              <ShieldCheck size={24} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-xl font-heading font-bold text-ink">Conta de recebimentos</h2>
                {isConfigured && (
                  <span className="bg-mist text-pine text-xs font-bold px-2.5 py-0.5 rounded-full">Ativa</span>
                )}
              </div>
              <p className="text-sm text-ink-soft">Dados do titular e chave Pix para onde os saques são enviados.</p>
            </div>
          </div>
        </div>

        {/* VISÃO CONFIGURADA */}
        {!editMode && isConfigured && (
          <div className="bg-mist border border-line rounded-xl p-6">
            <div className="flex flex-col sm:flex-row justify-between items-start gap-4">
              <div className="space-y-4">
                <div className="inline-flex items-center gap-2 bg-white text-pine px-3 py-1 rounded-full text-xs font-bold border border-line">
                  <Lock size={13} aria-hidden="true" /> Conta ativa
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 pt-1">
                  <div>
                    <span className="block text-xs font-bold text-ink-soft">Titular</span>
                    <span className="text-sm font-bold text-ink">{savedData.holder_name || "Profissional Titular"}</span>
                    <span className="block text-xs font-mono text-ink-soft mt-0.5">{savedData.cpf_cnpj}</span>
                  </div>

                  <div>
                    <span className="block text-xs font-bold text-ink-soft">Chave Pix de repasse</span>
                    <span className="text-base font-mono font-bold text-pine break-all">{savedData.pix_masked || "Não cadastrada"}</span>
                  </div>
                </div>

                <div className="pt-3 border-t border-line/80 flex flex-wrap gap-6 text-xs text-ink">
                  <span className="flex items-center gap-1.5 font-bold">
                    <Building2 size={15} aria-hidden="true" className="text-ink-soft" />
                    Banco: {BANCOS_POPULARES.find((b) => b.code === savedData.bank_code)?.name || savedData.bank_code}
                  </span>
                  <span className="font-mono font-bold">Ag: {savedData.agency || "****"}</span>
                  <span className="font-mono font-bold">Conta: {savedData.account_masked || "****"}</span>
                </div>
              </div>

              <Button
                variant="outline"
                onClick={() => setEditMode(true)}
                className="border-line text-ink hover:bg-white font-bold rounded-xl shrink-0"
              >
                Atualizar dados
              </Button>
            </div>
          </div>
        )}

        {/* FORMULÁRIO WHITE-LABEL DE CREDENCIAMENTO DIRETO */}
        {editMode && (
          <form onSubmit={handleSubmitVault} className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-2">
                <Label className="text-sm font-bold text-ink mb-1.5 block">Nome Completo ou Razão Social *</Label>
                <Input
                  required
                  value={formData.holder_name}
                  onChange={(e) => setFormData({ ...formData, holder_name: e.target.value })}
                  placeholder="Ex: Dra. Carla Souza Fonoaudiologia"
                  className="h-11 bg-mist"
                />
              </div>

              <div>
                <Label className="text-sm font-bold text-ink mb-1.5 block">CPF ou CNPJ do Titular *</Label>
                <Input
                  required
                  value={formData.cpf_cnpj}
                  onChange={(e) => setFormData({ ...formData, cpf_cnpj: e.target.value })}
                  placeholder="000.000.000-00"
                  className="h-11 bg-mist"
                />
              </div>

              <div>
                <Label className="text-sm font-bold text-ink mb-1.5 block">Data de Nascimento (Obrigatório p/ CPF) *</Label>
                <Input
                  type="date"
                  required
                  value={formData.birth_date}
                  onChange={(e) => setFormData({ ...formData, birth_date: e.target.value })}
                  className="h-11 bg-mist"
                />
              </div>

              <div>
                <Label className="text-sm font-bold text-ink mb-1.5 block">Telefone / WhatsApp Comercial</Label>
                <Input
                  value={formData.phone}
                  onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                  placeholder="(19) 99999-9999"
                  className="h-11 bg-mist"
                />
              </div>

              <div>
                <Label className="text-sm font-bold text-ink mb-1.5 block">CEP da Clínica</Label>
                <Input
                  value={formData.postal_code}
                  onChange={(e) => setFormData({ ...formData, postal_code: e.target.value })}
                  placeholder="00000-000"
                  className="h-11 bg-mist"
                />
              </div>

              <div>
                <Label className="text-sm font-bold text-ink mb-1.5 block">Chave PIX Principal (Para Saques) *</Label>
                <Input
                  required
                  value={formData.pix_key}
                  onChange={(e) => setFormData({ ...formData, pix_key: e.target.value })}
                  placeholder="CPF, E-mail, Celular ou Aleatória"
                  className="h-11 bg-mist border-pine"
                />
              </div>

              <div className="md:col-span-3 pt-2 border-t border-line">
                <span className="text-sm font-bold text-ink">Conta bancária do titular (opcional, para TED)</span>
              </div>

              <div>
                <Label className="text-sm font-bold text-ink mb-1.5 block">Banco</Label>
                <select
                  aria-label="Banco"
                  className="w-full h-11 px-3 bg-mist border border-line rounded-xl text-sm outline-none"
                  value={formData.bank_code}
                  onChange={(e) => setFormData({ ...formData, bank_code: e.target.value })}
                >
                  {BANCOS_POPULARES.map((b) => (
                    <option key={b.code} value={b.code}>{`${b.code} - ${b.name}`}</option>
                  ))}
                </select>
              </div>

              <div>
                <Label className="text-sm font-bold text-ink mb-1.5 block">Agência</Label>
                <Input
                  value={formData.agency}
                  onChange={(e) => setFormData({ ...formData, agency: e.target.value })}
                  placeholder="Ex: 0001"
                  className="h-11 bg-mist"
                />
              </div>

              <div>
                <Label className="text-sm font-bold text-ink mb-1.5 block">Conta com dígito</Label>
                <Input
                  value={formData.account}
                  onChange={(e) => setFormData({ ...formData, account: e.target.value })}
                  placeholder="Ex: 12345-6"
                  className="h-11 bg-mist"
                />
              </div>
            </div>

            {/* Termo de Ciência das Taxas Pix */}
            <div className="bg-mist border border-ochre rounded-xl p-4 flex items-start gap-3">
              <input
                type="checkbox"
                id="fee_terms"
                checked={formData.accepted_fee_terms}
                onChange={(e) => setFormData({ ...formData, accepted_fee_terms: e.target.checked })}
                className="w-5 h-5 accent-pine mt-0.5 cursor-pointer shrink-0"
              />
              <label htmlFor="fee_terms" className="text-sm text-ink leading-relaxed cursor-pointer">
                <strong>Ciência das taxas:</strong> estou ciente de que a ativação da conta de recebimentos é gratuita e que cada cobrança Pix paga pelos meus pacientes possui uma taxa de liquidação operacional de{" "}
                <strong>R$ {feePerPix.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</strong>, descontada automaticamente do saldo líquido creditado na conta de recebimentos.
              </label>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              {isConfigured && (
                <Button type="button" variant="outline" onClick={() => setEditMode(false)} className="rounded-xl h-11">
                  Cancelar
                </Button>
              )}
              <Button
                type="submit"
                disabled={saveVaultMutation.isPending}
                className="bg-pine hover:bg-pine-dark text-white font-bold rounded-xl h-11 px-6"
              >
                <Lock size={16} aria-hidden="true" className="mr-2" />
                {saveVaultMutation.isPending ? "Ativando…" : "Ativar conta de recebimentos"}
              </Button>
            </div>
          </form>
        )}
      </div>

      {/* ================================================================= */}
      {/* BLOCO 3: CARTÃO DE CRÉDITO DO DOUTOR (ASSINATURA & FATURAMENTO)   */}
      {/* ================================================================= */}
      <div className="p-6 md:p-8 bg-white rounded-xl border border-line">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-line pb-5 mb-6">
          <div className="flex items-center gap-4">
            <div aria-hidden="true" className="p-3 bg-mist text-pine rounded-xl">
              <CreditCard size={24} />
            </div>
            <div>
              <h2 className="text-xl font-heading font-bold text-ink">Cartão da assinatura</h2>
              <p className="text-sm text-ink-soft">
                Mantenha um cartão cadastrado para renovação automática da sua licença VoxIntelligence sem interrupções.
              </p>
            </div>
          </div>

          {!showCardForm && !savedData?.card && (
            <Button
              onClick={() => setShowCardForm(true)}
              className="bg-pine hover:bg-pine-dark text-white font-bold rounded-xl h-11"
            >
              <Plus size={16} aria-hidden="true" className="mr-2" /> Cadastrar cartão
            </Button>
          )}
        </div>

        {/* CARTÃO JÁ SALVO */}
        {savedData?.card && !showCardForm ? (
          <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
            <div className="md:col-span-6 bg-ink text-white rounded-xl p-6">
              <div className="flex justify-between items-center mb-8">
                <span className="text-sm font-bold text-sage">VoxIntelligence</span>
                <span className="text-sm font-bold bg-white/10 px-2.5 py-1 rounded">{savedData.card.brand || "Cartão"}</span>
              </div>
              <div className="font-mono text-lg sm:text-xl tracking-[0.15em] mb-6">
                •••• •••• •••• {savedData.card.last4}
              </div>
              <div className="flex justify-between items-end text-xs">
                <div>
                  <span className="text-xs text-sage block">Titular</span>
                  <span className="font-bold uppercase">{savedData.card.holder_name}</span>
                </div>
                <div>
                  <span className="text-xs text-sage block">Validade</span>
                  <span className="font-mono font-bold">{savedData.card.expiry}</span>
                </div>
              </div>
            </div>

            <div className="md:col-span-6 space-y-4">
              <div className="bg-mist border border-line rounded-xl p-4 flex items-center gap-3 text-sm text-ink">
                <CheckCircle2 size={20} aria-hidden="true" className="text-pine shrink-0" />
                Cartão tokenizado com segurança (PCI-DSS). Nenhuma informação sensível de CVV fica exposta.
              </div>
              <div className="flex gap-3">
                <Button variant="outline" onClick={() => setShowCardForm(true)} className="rounded-xl font-bold">
                  Trocar Cartão
                </Button>
                <Button
                  variant="ghost"
                  onClick={() => removeCardMutation.mutate()}
                  disabled={removeCardMutation.isPending}
                  className="text-coral hover:bg-mist rounded-xl font-bold"
                >
                  <Trash2 size={16} aria-hidden="true" className="mr-1.5" /> Remover
                </Button>
              </div>
            </div>
          </div>
        ) : showCardForm ? (
          <form onSubmit={handleSubmitCard} className="space-y-4 bg-mist p-6 rounded-xl border border-line">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <Label className="text-sm font-bold text-ink mb-1 block">Nome impresso no cartão *</Label>
                <Input
                  required
                  placeholder="Ex: CARLA H SOUZA"
                  value={cardForm.holder_name}
                  onChange={(e) => setCardForm({ ...cardForm, holder_name: e.target.value.toUpperCase() })}
                  className="bg-white h-11"
                />
              </div>
              <div>
                <Label className="text-sm font-bold text-ink mb-1 block">CPF do Titular do Cartão *</Label>
                <Input
                  required
                  placeholder="000.000.000-00"
                  value={cardForm.cpf_holder}
                  onChange={(e) => setCardForm({ ...cardForm, cpf_holder: e.target.value })}
                  className="bg-white h-11"
                />
              </div>
              <div>
                <Label className="text-sm font-bold text-ink mb-1 block">Número do Cartão *</Label>
                <Input
                  required
                  placeholder="0000 0000 0000 0000"
                  maxLength={19}
                  value={cardForm.number}
                  onChange={(e) => setCardForm({ ...cardForm, number: e.target.value })}
                  className="bg-white h-11 font-mono"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <Label className="text-sm font-bold text-ink mb-1 block">Validade (MM/AA) *</Label>
                  <Input
                    required
                    placeholder="08/29"
                    maxLength={5}
                    value={cardForm.expiry}
                    onChange={(e) => setCardForm({ ...cardForm, expiry: e.target.value })}
                    className="bg-white h-11 font-mono"
                  />
                </div>
                <div>
                  <Label className="text-sm font-bold text-ink mb-1 block">CVV *</Label>
                  <Input
                    required
                    type="password"
                    placeholder="***"
                    maxLength={4}
                    value={cardForm.cvv}
                    onChange={(e) => setCardForm({ ...cardForm, cvv: e.target.value })}
                    className="bg-white h-11 font-mono"
                  />
                </div>
              </div>
            </div>

            <div className="flex justify-end gap-3 pt-3">
              <Button type="button" variant="outline" onClick={() => setShowCardForm(false)} className="rounded-xl">
                Cancelar
              </Button>
              <Button type="submit" disabled={saveCardMutation.isPending} className="bg-pine hover:bg-pine-dark text-white font-bold rounded-xl px-6">
                {saveCardMutation.isPending ? "Validando…" : "Salvar cartão"}
              </Button>
            </div>
          </form>
        ) : (
          <div className="text-center py-8 bg-mist rounded-xl border border-dashed border-line text-ink-soft text-sm">
            Nenhum cartão cadastrado no momento.
          </div>
        )}
      </div>

    </div>
  );
}