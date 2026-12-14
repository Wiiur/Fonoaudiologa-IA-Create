import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ShieldAlert, Search, Clock, Calendar, Eye,
  FileText, DollarSign, Settings, RefreshCw, LogIn
} from "lucide-react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import api from "@/lib/api";

const CATEGORIAS = ["Todos", "Prontuário", "Financeiro", "Configurações", "Documentos", "Acesso"];

export default function AuditLogsPanel() {
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("Todos");

  const { data: logs = [], isLoading, refetch, isFetching } = useQuery({
    queryKey: ["audit_logs", selectedCategory, search],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (selectedCategory !== "Todos") params.append("category", selectedCategory);
      if (search.trim()) params.append("search", search.trim());
      return (await api.get(`/audit-logs?${params.toString()}`)).data;
    },
    refetchInterval: 15000, // Atualiza sozinho a cada 15 segundos
  });

  const getCategoryBadge = (category) => {
    switch (category) {
      case "Prontuário":
        return {
          icon: <Eye size={14} />,
          style: "bg-amber-50 text-amber-800 border-amber-200",
          label: "Ficha / Prontuário"
        };
      case "Financeiro":
        return {
          icon: <DollarSign size={14} />,
          style: "bg-mist text-pine-dark border-sage",
          label: "Financeiro"
        };
      case "Configurações":
        return {
          icon: <Settings size={14} />,
          style: "bg-mist text-ink border-sage",
          label: "Configurações"
        };
      case "Documentos":
        return {
          icon: <FileText size={14} />,
          style: "bg-mist text-pine-dark border-sage",
          label: "Documentos / PDF"
        };
      case "Acesso":
        return {
          icon: <LogIn size={14} />,
          style: "bg-mist text-ink border-line",
          label: "Login / Acesso"
        };
      default:
        return {
          icon: <ShieldAlert size={14} />,
          style: "bg-mist text-ink border-line",
          label: category || "Sistema"
        };
    }
  };

  const todayStr = new Date().toLocaleDateString("pt-BR");
  const logsToday = logs.filter((l) => l.date_br === todayStr).length;
  const patientViews = logs.filter((l) => l.category === "Prontuário").length;

  return (
    <div className="max-w-5xl mx-auto space-y-6 animate-in fade-in">
      {/* CABEÇALHO EXPLICATIVO E RESUMO */}
      <div className="card-clinical p-4 sm:p-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-line">
          <div className="flex items-center gap-4">
            <div className="p-3 bg-mist text-pine-dark rounded-xl border border-sage">
              <ShieldAlert size={28} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-xl font-heading font-semibold text-ink">
                  Auditoria de atividades
                </h2>
              </div>
              <p className="text-sm text-ink-soft mt-0.5">
                Quem fez o quê, em que dia e horário. A lista atualiza a cada 15 segundos.
              </p>
            </div>
          </div>

          <Button
            variant="outline"
            onClick={() => refetch()}
            disabled={isFetching}
            className="min-h-[44px] rounded-xl font-semibold border-line text-ink shrink-0"
          >
            <RefreshCw size={15} className={`mr-2 ${isFetching ? "animate-spin" : ""}`} />
            Atualizar agora
          </Button>
        </div>

        {/* INDICADORES RÁPIDOS */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-6">
          <div className="bg-mist border border-line/80 rounded-2xl p-4">
            <span className="text-xs font-medium uppercase tracking-wide text-ink-soft block">
              Eventos nesta lista
            </span>
            <span className="text-2xl font-heading font-semibold text-ink mt-1 block">
              {logs.length}
            </span>
            <span className="text-xs text-ink-soft">Conforme busca e filtro atuais</span>
          </div>

          <div className="bg-white border border-line rounded-2xl p-4">
            <span className="text-xs font-medium uppercase tracking-wide text-ink-soft block">
              Acessos a prontuários (na lista)
            </span>
            <span className="text-2xl font-heading font-semibold text-ink mt-1 block">
              {patientViews}
            </span>
            <span className="text-xs text-ink-soft">Visualizações e edições</span>
          </div>

          <div className="bg-white border border-line rounded-2xl p-4">
            <span className="text-xs font-medium uppercase tracking-wide text-ink-soft block">
              Eventos de hoje na lista ({todayStr})
            </span>
            <span className="text-2xl font-heading font-semibold text-ink mt-1 block">
              {logsToday}
            </span>
            <span className="text-xs text-ink-soft">Data e hora de cada evento ao lado</span>
          </div>
        </div>
      </div>

      {/* BARRA DE BUSCA E FILTROS */}
      <div className="card-clinical p-4 sm:p-5 space-y-4">
        <div className="flex flex-col md:flex-row gap-3 items-center justify-between">
          <div className="relative w-full md:w-96">
            <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-soft" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              aria-label="Buscar na auditoria por paciente, equipe ou data"
              placeholder="Buscar por paciente, equipe ou data..."
              className="pl-10 min-h-[44px] bg-white text-ink rounded-xl border-line"
            />
          </div>

          <div className="flex flex-wrap gap-1.5 w-full md:w-auto">
            {CATEGORIAS.map((cat) => (
              <button
                type="button"
                key={cat}
                aria-pressed={selectedCategory === cat}
                onClick={() => setSelectedCategory(cat)}
                className={`min-h-[44px] px-3.5 py-2 rounded-xl text-sm font-semibold transition-colors ${
                  selectedCategory === cat
                    ? "bg-pine text-white"
                    : "bg-mist text-ink-soft hover:bg-sage/60 hover:text-ink"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        {/* LISTA DE EVENTOS DE FÁCIL LEITURA */}
        {isLoading ? (
          <div className="py-12 text-center text-ink-soft font-semibold text-sm animate-pulse">
            Carregando auditoria…
          </div>
        ) : logs.length === 0 ? (
          <div className="py-12 px-4 text-center rounded-2xl border border-dashed border-line text-sm">
            <p className="font-semibold text-ink">Nenhum evento com essa busca e filtro</p>
            <p className="text-ink-soft mt-1">Limpe a busca ou escolha outra categoria para ver o histórico.</p>
          </div>
        ) : (
          <div className="divide-y divide-line">
            {logs.map((log) => {
              const badge = getCategoryBadge(log.category);
              const isDoctor = log.actor_role?.includes("Doutor");

              return (
                <div
                  key={log.id}
                  className="py-4 px-3 hover:bg-mist/80 rounded-2xl transition-colors flex flex-col md:flex-row md:items-center justify-between gap-4"
                >
                  {/* O QUE FOI FEITO E POR QUEM */}
                  <div className="flex items-start gap-3.5">
                    <div className={`p-2.5 rounded-xl border shrink-0 mt-0.5 ${badge.style}`}>
                      {badge.icon}
                    </div>

                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-sm text-ink">
                          {log.actor_name}
                        </span>
                        <span
                          className={`text-xs font-medium px-2 py-0.5 rounded-md uppercase tracking-wide ${
                            isDoctor
                              ? "bg-mist text-pine-dark border border-sage"
                              : "bg-amber-50 text-amber-800 border border-amber-200"
                          }`}
                        >
                          {log.actor_role}
                        </span>
                        <span className="text-xs text-ink-soft">({log.actor_email})</span>
                      </div>

                      {/* Frase clara e entendível do que aconteceu */}
                      <p className="text-sm text-ink font-medium leading-relaxed">
                        {log.description}
                      </p>
                    </div>
                  </div>

                  {/* QUE DIA FEZ E QUE HORAS FEZ */}
                  <div className="flex md:flex-col items-center md:items-end justify-between md:justify-center gap-2 shrink-0 bg-mist/70 md:bg-transparent px-3 py-2 md:p-0 rounded-xl">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-ink">
                      <Calendar size={13} className="text-pine" />
                      <span>Dia {log.date_br}</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-xs font-mono font-semibold text-ink-soft">
                      <Clock size={13} className="text-ink-soft" />
                      <span>às {log.time_br}</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}