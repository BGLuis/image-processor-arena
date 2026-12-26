'use client';

import React, { useMemo } from 'react';
import { Trophy, ShieldCheck, Zap, Sparkles } from 'lucide-react';
import { useData } from '../context/DataContext';
import { buildLogScale } from '../lib/logScale';
import type { ImplementationSummary } from '../types';

const PLACES = [
  { title: 'Campeão Geral', color: '#F2C14E', ink: 'text-[#D9A326] dark:text-[#F2C14E]' },
  { title: '2º Lugar', color: '#C9D1DB', ink: 'text-[#5E584D] dark:text-[#C9D1DB]' },
  { title: '3º Lugar', color: '#D08B5B', ink: 'text-[#A65B2E] dark:text-[#D08B5B]' },
];

const isNative = (impl: ImplementationSummary) => impl.tier === 'hybrid';

const formatScore = (score: number) => `${score.toFixed(2).replace('.', ',')}×`;

export default function PodiumSection() {
  const { implementations, longResults, languageOf, taskCount } = useData();

  const bestByOp = useMemo(() => {
    const bestOf = (op: string) => {
      const rows = longResults.filter(r => r.op === op);
      const tasks = new Set(rows.map(r => r.task_id)).size;
      const relTimes = new Map<string, number[]>();
      for (const r of rows) relTimes.set(r.impl_id, [...(relTimes.get(r.impl_id) ?? []), r.rel_time]);
      const [best] = implementations
        .filter(impl => relTimes.get(impl.impl_id)?.length === tasks)
        .map(impl => {
          const values = relTimes.get(impl.impl_id)!;
          return { impl, score: Math.exp(values.reduce((sum, v) => sum + Math.log(Math.max(v, 1)), 0) / tasks) };
        })
        .sort((a, b) => a.score - b.score);
      return best && { ...best, note: `${tasks} tarefas` };
    };
    return { encode: bestOf('encode'), decode: bestOf('decode'), transcode: bestOf('transcode') };
  }, [implementations, longResults]);

  const variantsByLang = useMemo(() => {
    const groups = new Map<string, ImplementationSummary[]>();
    for (const impl of implementations) groups.set(impl.language, [...(groups.get(impl.language) ?? []), impl]);
    return [...groups.entries()];
  }, [implementations]);

  const scale = buildLogScale(implementations);
  const overall = (impl?: ImplementationSummary) => impl && { impl, score: impl.score, note: 'relativo' };

  const highlights = [
    { title: 'LÍDER GERAL', icon: <Trophy className="w-3.5 h-3.5 text-[#F2C14E]" />, best: overall(implementations[0]) },
    { title: 'SEM FFI (PURO)', icon: <ShieldCheck className="w-3.5 h-3.5 text-[#2E8B3E] dark:text-[#3DD68C]" />, best: overall(implementations.find(i => !isNative(i))) },
    { title: 'MELHOR ENCODE', icon: <Zap className="w-3.5 h-3.5 text-[#0086A3] dark:text-[#25A3B5]" />, best: bestByOp.encode },
    { title: 'MELHOR DECODE', icon: <Sparkles className="w-3.5 h-3.5 text-[#6A55D8] dark:text-[#8F7FF0]" />, best: bestByOp.decode },
    { title: 'TRANSCODE', icon: <Trophy className="w-3.5 h-3.5 text-[#9A7B00] dark:text-[#B38D1E]" />, best: bestByOp.transcode },
  ];

  const architectures = [
    {
      title: 'Zero FFI',
      text: 'Código puro na própria linguagem, sem bindings nem bibliotecas em C.',
      impls: implementations.filter(i => !isNative(i)),
    },
    {
      title: 'Bibliotecas nativas',
      text: 'Codecs prontos em C/C++ (libjpeg-turbo, libwebp, libavif, libjxl).',
      impls: implementations.filter(isNative),
    },
  ].filter(group => group.impls.length > 0);

  return (
    <section id="podium" className="mb-10 scroll-mt-28">
      
      {/* Section Header */}
      <div className="flex flex-col sm:flex-row sm:items-baseline justify-between gap-2 mb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono font-bold text-[#C9501C] dark:text-[#E0703A] uppercase tracking-wider">
              Seção 01
            </span>
            <h2 className="text-xl font-bold tracking-tight text-[var(--arena-text-primary)]">
              Pódio & Destaques de Execução
            </h2>
          </div>
          <p className="text-xs text-[var(--arena-text-secondary)] mt-1">
            Score = média geométrica do tempo relativo à melhor implementação por tarefa. 1,00× = venceu todas. O pódio usa a melhor variante de cada linguagem. Quem não cobre todas as tarefas fica depois dos demais.
          </p>
        </div>

        <span className="text-[11px] font-mono text-[var(--arena-text-muted)]">
          Ficha oficial · {taskCount} tarefas avaliadas
        </span>
      </div>

      {/* Executive Highlight Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 mb-6">
        {highlights.map(({ title, icon, best }) => best && (
          <div key={title} className="bg-[var(--arena-surface)] border border-[var(--arena-border)] rounded-xl p-3 flex flex-col justify-between shadow-xs last:col-span-2 sm:last:col-span-1">
            <div>
              <div className="flex items-center justify-between text-[11px] font-mono text-[var(--arena-text-muted)]">
                <span>{title}</span>
                {icon}
              </div>
              <div className="mt-2 flex items-baseline gap-1.5">
                <span className="text-2xl font-bold font-mono text-[var(--arena-text-primary)]">
                  {formatScore(best.score)}
                </span>
                <span className="text-[10px] text-[var(--arena-text-muted)] font-mono">{best.note}</span>
              </div>
            </div>
            <div className="mt-2.5 pt-2 border-t border-[var(--arena-border)]/60 text-xs">
              <div className="flex items-center gap-1.5 font-semibold text-[var(--arena-text-primary)]">
                <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: languageOf(best.impl.language).color }} />
                <span className="truncate">{languageOf(best.impl.language).label}</span>
              </div>
              <p className="text-[10px] text-[var(--arena-text-secondary)] truncate font-mono mt-0.5">
                {best.impl.toolchain} · {best.impl.lib}
              </p>
            </div>
          </div>
        ))}
      </div>

      {/* Main Podium Layout: Left = Top 3, Right = Logarithmic Ruler & Architecture */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        <div className="lg:col-span-5 grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-1 gap-3.5 content-start">
          {variantsByLang.slice(0, PLACES.length).map(([, [impl]], i) => {
            const place = PLACES[i];
            const { color, label } = languageOf(impl.language);
            return (
              <div
                key={impl.impl_id}
                className={`relative bg-[var(--arena-surface)] rounded-xl p-4 overflow-hidden flex flex-col justify-between ${i === 0 ? 'border-2 shadow-sm' : 'border shadow-xs'}`}
                style={{ borderColor: `${place.color}80` }}
              >
                <div className="absolute top-0 left-0 right-0 h-1" style={{ backgroundColor: place.color }} />
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <div
                        className={`w-6 h-6 rounded-full border flex items-center justify-center text-xs font-bold font-mono ${place.ink}`}
                        style={{ backgroundColor: `${place.color}33`, borderColor: `${place.color}66` }}
                      >
                        {i + 1}
                      </div>
                      <span className="text-xs font-semibold uppercase tracking-wider text-[var(--arena-text-primary)]">
                        {place.title}
                      </span>
                    </div>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-[var(--arena-canvas)] text-[var(--arena-text-secondary)] border border-[var(--arena-border)] font-semibold">
                      {isNative(impl) ? 'bibliotecas nativas' : 'zero FFI'}
                    </span>
                  </div>

                  <div className="mt-3 flex items-baseline justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: color }} />
                        <span className="text-base font-bold text-[var(--arena-text-primary)] truncate">
                          {label}
                        </span>
                      </div>
                      <p className="text-xs text-[var(--arena-text-secondary)] mt-0.5 truncate">
                        {impl.toolchain} · {impl.lib}
                      </p>
                    </div>
                    <span className={`font-mono text-[var(--arena-text-primary)] ${i === 0 ? 'text-3xl font-extrabold' : 'text-2xl font-bold'}`}>
                      {formatScore(impl.score)}
                    </span>
                  </div>
                </div>

                <div className="mt-3 pt-2.5 border-t border-[var(--arena-border)]/60 text-[11px] font-mono text-[var(--arena-text-secondary)] flex items-center justify-between">
                  <span>{impl.wins} vitórias</span>
                  <span className="text-[var(--arena-text-primary)] font-semibold">{impl.coverage}/{taskCount} tarefas</span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Right: Logarithmic Ruler & Architecture (7 columns) */}
        <div className="lg:col-span-7 flex flex-col justify-between bg-[var(--arena-surface)] border border-[var(--arena-border)] rounded-xl p-5 shadow-xs">
          
          <div>
            <div className="flex items-center justify-between gap-3 mb-4">
              <div>
                <h3 className="text-sm font-bold text-[var(--arena-text-primary)]">
                  Melhor por Linguagem na Régua Logarítmica
                </h3>
                <p className="text-xs text-[var(--arena-text-secondary)] mt-0.5">
                  Marcador principal = melhor variante · pontos menores = outras variantes da linguagem
                </p>
              </div>
              <span className="text-[10px] font-mono text-[var(--arena-text-muted)] shrink-0">
                1× a {scale.max}× (log)
              </span>
            </div>

            {/* Language strips: a lista rola para o cartão não crescer com o número de linguagens */}
            <div className="space-y-3.5 my-4 max-h-80 overflow-y-auto pr-2">
              {variantsByLang.map(([lang, variants]) => {
                const { color, label } = languageOf(lang);
                const best = variants[0];

                return (
                  <div key={lang} className="space-y-1">
                    <div className="flex items-center justify-between text-xs font-mono">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: color }} />
                        <span className="font-semibold text-[var(--arena-text-primary)] truncate">
                          {label}
                        </span>
                        <span className="text-[11px] text-[var(--arena-text-secondary)] shrink-0">
                          (melhor: #{best.rank} · {best.lib})
                        </span>
                      </div>
                      <span className="font-bold text-[var(--arena-text-primary)]">
                        {formatScore(best.score)}
                      </span>
                    </div>

                    <div className="w-full h-5 bg-[var(--arena-canvas)] rounded-md px-2 border border-[var(--arena-border)]/50">
                      <div className="relative w-full h-full flex items-center">
                        {scale.ticks.map(tick => (
                          <div key={tick} className="absolute top-0 bottom-0 w-px bg-[var(--arena-border)]" style={{ left: `${scale.position(tick)}%` }} />
                        ))}
                        {variants.map(v => (
                          <div
                            key={v.impl_id}
                            className={`absolute -translate-x-1/2 rounded-full transition-transform hover:scale-125 z-10 ${
                              v === best ? 'w-3 h-3 ring-2 ring-[var(--arena-canvas)]' : 'w-2 h-2 opacity-60'
                            }`}
                            style={{ left: `${scale.position(v.score)}%`, backgroundColor: color }}
                            title={`${label} ${v.toolchain} (${v.lib}): ${formatScore(v.score)}`}
                          />
                        ))}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Axis labels */}
            <div className="flex items-center justify-between text-[10px] font-mono text-[var(--arena-text-muted)] px-1 pr-3">
              {scale.ticks.map(tick => <span key={tick}>{tick}×</span>)}
            </div>
          </div>

          {/* Puro × nativo */}
          <div className="mt-4 bg-[var(--arena-canvas)] p-3.5 rounded-lg border border-[var(--arena-border)]">
            <h4 className="text-xs font-bold text-[var(--arena-text-primary)]">
              Arquitetura: código puro e bibliotecas nativas
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs mt-2.5">
              {architectures.map(({ title, text, impls }) => (
                <div key={title} className="p-2.5 rounded-md bg-[var(--arena-surface)] border border-[var(--arena-border)]">
                  <div className="flex items-center justify-between gap-2 text-[11px] font-mono">
                    <span className="font-semibold text-[var(--arena-text-primary)]">{title}</span>
                    <span className="text-[var(--arena-text-secondary)] truncate">
                      melhor: {languageOf(impls[0].language).label} · {formatScore(impls[0].score)}
                    </span>
                  </div>
                  <p className="mt-1.5 text-[11px] font-mono text-[var(--arena-text-secondary)] line-clamp-2">
                    {[...new Set(impls.map(i => languageOf(i.language).label))].join(', ')}
                  </p>
                  <p className="text-[10px] text-[var(--arena-text-muted)] mt-2 leading-relaxed">{text}</p>
                </div>
              ))}
            </div>
          </div>

        </div>

      </div>

    </section>
  );
}
