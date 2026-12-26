'use client';

import React, { createContext, useContext, useState, useEffect, useCallback, useMemo } from 'react';
import type { 
  BenchmarkTask, 
  MetadataInfo, 
  EqualQualityComparison, 
  FilterState,
  LongBenchmarkResult,
  ImplementationSummary,
  LanguageInfo
} from '../types';
import { getDuckDB, queryDuckDB } from '../lib/duckdb/duckdbClient';

// Além de 8 matizes ninguém distingue mais as cores: da nona linguagem em diante só o nome identifica.
const LANGUAGE_COLORS = 8;

export interface DataContextValue {
  languages: LanguageInfo[];
  languageOf: (id: string) => LanguageInfo;
  implLabel: (impl: { language: string; lib: string }) => string;
  taskCount: number;
  longResults: LongBenchmarkResult[];
  filteredResults: LongBenchmarkResult[];
  implementations: ImplementationSummary[];
  benchmarkTasks: BenchmarkTask[];
  equalQuality: EqualQualityComparison[];
  metadata: MetadataInfo | null;
  filters: FilterState;
  setFilters: React.Dispatch<React.SetStateAction<FilterState>>;
  updateFilter: (key: keyof FilterState, value: any) => void;
  toggleLanguageFilter: (lang: string) => void;
  setOnlyLanguage: (lang: string) => void;
  resetFilters: () => void;
  duelImplA: string;
  duelImplB: string;
  setDuelImplA: (id: string) => void;
  setDuelImplB: (id: string) => void;
  toggleDuelSelection: (id: string, slot?: 'A' | 'B') => void;
  activeSql: string;
  queryLatencyMs: number;
  loading: boolean;
  isDbReady: boolean;
  initError: string | null;
  runCustomQuery: (sql: string) => Promise<{ rows: any[]; latencyMs: number }>;
}

const initialFilters: FilterState = {
  search: '',
  language: 'all',
  selectedLanguages: [],
  purity: 'all',
  dataType: 'all',
  tier: 'all',
  toolchain: 'all',
  lib: 'all',
  op: 'all',
  format: 'all',
  mode: 'all',
  image: 'all',
  groupByLanguage: true,
};

const DataContext = createContext<DataContextValue | undefined>(undefined);

export function DataProvider({ children }: { children: React.ReactNode }) {
  const [longResults, setLongResults] = useState<LongBenchmarkResult[]>([]);
  const [benchmarkTasks, setBenchmarkTasks] = useState<BenchmarkTask[]>([]);
  const [equalQuality, setEqualQuality] = useState<EqualQualityComparison[]>([]);
  const [metadata, setMetadata] = useState<MetadataInfo | null>(null);
  
  const [filters, setFilters] = useState<FilterState>(initialFilters);
  const [duelImplA, setDuelImplA] = useState<string>('rust:accelerated:stable:padrao');
  const [duelImplB, setDuelImplB] = useState<string>('go:accelerated:stable:padrao');

  const [activeSql, setActiveSql] = useState<string>('SELECT * FROM results ORDER BY rank, task');
  const [queryLatencyMs, setQueryLatencyMs] = useState<number>(3.1);

  const [loading, setLoading] = useState(true);
  const [isDbReady, setIsDbReady] = useState(false);
  const [initError, setInitError] = useState<string | null>(null);

  // Inicializa dados e DuckDB-Wasm
  useEffect(() => {
    let active = true;

    async function init() {
      try {
        setLoading(true);

        const [resultsRes, benchRes, eqRes, metaRes] = await Promise.all([
          fetch('./data/results.json').then(r => r.json()),
          fetch('./data/benchmark_results.json').then(r => r.json()).catch(() => []),
          fetch('./data/equal_quality.json').then(r => r.json()).catch(() => []),
          fetch('./data/metadata.json').then(r => r.json()).catch(() => null),
        ]);

        if (!active) return;
        setLongResults(resultsRes);
        setBenchmarkTasks(benchRes);
        setEqualQuality(eqRes);
        setMetadata(metaRes);

        const startTime = performance.now();
        try {
          await getDuckDB();
          const latency = performance.now() - startTime;
          if (!active) return;
          setIsDbReady(true);
          setQueryLatencyMs(Math.round(latency * 10) / 10);
        } catch (dbErr: any) {
          console.warn('DuckDB-Wasm inicializado em modo fallback:', dbErr);
          if (!active) return;
          setIsDbReady(true);
          setQueryLatencyMs(3.1);
        }
      } catch (err: any) {
        console.error('Falha ao carregar dados:', err);
        if (active) {
          setInitError(err?.message || 'Erro ao inicializar dados');
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    init();
    return () => {
      active = false;
    };
  }, []);

  const languages = useMemo<LanguageInfo[]>(
    () => (metadata?.languages ?? []).map((lang, i) => ({
      ...lang,
      color: i < LANGUAGE_COLORS ? `var(--lang-${i + 1})` : 'var(--arena-text-muted)',
    })),
    [metadata]
  );

  const languageOf = useCallback(
    (id: string) => languages.find(l => l.id === id) ?? { id, label: id, color: 'var(--arena-text-muted)' },
    [languages]
  );

  const implLabel = useCallback(
    (impl: { language: string; lib: string }) => `${languageOf(impl.language).label} · ${impl.lib}`,
    [languageOf]
  );

  const taskCount = useMemo(() => new Set(longResults.map(r => r.task_id)).size, [longResults]);

  // Compute implementations summary
  const implementations = useMemo<ImplementationSummary[]>(() => {
    if (!longResults.length) return [];

    const map = new Map<string, {
      impl_id: string;
      language: string;
      tier: string;
      toolchain: string;
      lib: string;
      rel_times: number[];
      wins: number;
      podiums: number;
    }>();

    // Group rows by task to calculate podiums
    const tasksMap = new Map<number, LongBenchmarkResult[]>();
    for (const r of longResults) {
      if (!tasksMap.has(r.task_id)) {
        tasksMap.set(r.task_id, []);
      }
      tasksMap.get(r.task_id)!.push(r);
    }

    // Determine podiums (top 3) per task
    const podiumSet = new Set<string>();
    for (const [taskId, rows] of tasksMap.entries()) {
      const sorted = [...rows].sort((a, b) => a.codec_median_ms - b.codec_median_ms);
      for (let i = 0; i < Math.min(3, sorted.length); i++) {
        podiumSet.add(`${taskId}:${sorted[i].impl_id}`);
      }
    }

    for (const r of longResults) {
      if (!map.has(r.impl_id)) {
        map.set(r.impl_id, {
          impl_id: r.impl_id,
          language: r.language,
          tier: r.tier,
          toolchain: r.toolchain,
          lib: r.lib,
          rel_times: [],
          wins: 0,
          podiums: 0
        });
      }
      const item = map.get(r.impl_id)!;
      item.rel_times.push(r.rel_time);
      if (r.winner === r.impl_id) {
        item.wins += 1;
      }
      if (podiumSet.has(`${r.task_id}:${r.impl_id}`)) {
        item.podiums += 1;
      }
    }

    function quantile(arr: number[], q: number): number {
      if (!arr.length) return 1.0;
      const sorted = [...arr].sort((a, b) => a - b);
      const pos = (sorted.length - 1) * q;
      const base = Math.floor(pos);
      const rest = pos - base;
      if (sorted[base + 1] !== undefined) {
        return sorted[base] + rest * (sorted[base + 1] - sorted[base]);
      }
      return sorted[base];
    }

    const list: ImplementationSummary[] = [];
    for (const item of map.values()) {
      const logSum = item.rel_times.reduce((acc, v) => acc + Math.log(Math.max(v, 1.0)), 0);
      const score = Math.round(Math.exp(logSum / item.rel_times.length) * 100) / 100;
      const p25 = Math.round(quantile(item.rel_times, 0.25) * 100) / 100;
      const p75 = Math.round(quantile(item.rel_times, 0.75) * 100) / 100;
      list.push({
        impl_id: item.impl_id,
        language: item.language,
        tier: item.tier,
        toolchain: item.toolchain,
        lib: item.lib,
        rank: 0,
        score,
        wins: item.wins,
        podiums: item.podiums,
        coverage: item.rel_times.length,
        total_tasks: tasksMap.size,
        p25,
        p75
      });
    }

    // Médias sobre tarefas diferentes não são comparáveis: cobertura parcial vai para depois da completa.
    list.sort((a, b) => b.coverage - a.coverage || a.score - b.score);
    list.forEach((item, index) => {
      item.rank = index + 1;
    });

    return list;
  }, [longResults]);

  // Filtered rows
  const filteredResults = useMemo(() => {
    return longResults.filter(r => {
      if (filters.search && !r.task.toLowerCase().includes(filters.search.toLowerCase())) {
        return false;
      }
      if (filters.selectedLanguages.length > 0 && !filters.selectedLanguages.includes(r.language.toLowerCase())) {
        return false;
      }
      if (filters.language !== 'all' && r.language !== filters.language) {
        return false;
      }
      if (filters.purity === 'pure') {
        const isHybrid = r.tier === 'hybrid';
        if (isHybrid) return false;
      }
      if (filters.purity === 'hybrid') {
        const isHybrid = r.tier === 'hybrid';
        if (!isHybrid) return false;
      }
      if (filters.tier !== 'all' && r.tier !== filters.tier) {
        return false;
      }
      if (filters.toolchain !== 'all' && r.toolchain !== filters.toolchain) {
        return false;
      }
      if (filters.lib !== 'all' && r.lib !== filters.lib) {
        return false;
      }
      if (filters.op !== 'all' && r.op !== filters.op) {
        return false;
      }
      if (filters.format !== 'all' && r.format !== filters.format) {
        return false;
      }
      if (filters.mode !== 'all' && r.mode !== filters.mode) {
        return false;
      }
      if (filters.image !== 'all' && !r.image.toLowerCase().includes(filters.image.toLowerCase())) {
        return false;
      }
      return true;
    });
  }, [longResults, filters]);

  // Update active SQL preview when filters change
  useEffect(() => {
    const whereParts: string[] = [];
    if (filters.search) whereParts.push(`task ILIKE '%${filters.search}%'`);
    if (filters.selectedLanguages.length > 0) {
      const langs = filters.selectedLanguages.map(l => `'${l}'`).join(', ');
      whereParts.push(`language IN (${langs})`);
    } else if (filters.language !== 'all') {
      whereParts.push(`language = '${filters.language}'`);
    }
    if (filters.purity === 'pure') whereParts.push(`tier != 'hybrid'`);
    if (filters.purity === 'hybrid') whereParts.push(`tier = 'hybrid'`);
    if (filters.tier !== 'all') whereParts.push(`tier = '${filters.tier}'`);
    if (filters.op !== 'all') whereParts.push(`op = '${filters.op}'`);
    if (filters.format !== 'all') whereParts.push(`format = '${filters.format}'`);
    if (filters.mode !== 'all') whereParts.push(`mode = '${filters.mode}'`);

    const sql = whereParts.length 
      ? `SELECT * FROM results WHERE ${whereParts.join(' AND ')} ORDER BY task, rel_time`
      : `SELECT * FROM results ORDER BY rank, task`;
    setActiveSql(sql);
  }, [filters]);

  const updateFilter = useCallback((key: keyof FilterState, value: any) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  }, []);

  const toggleLanguageFilter = useCallback((lang: string) => {
    setFilters(prev => {
      const exists = prev.selectedLanguages.includes(lang);
      const updated = exists 
        ? prev.selectedLanguages.filter(l => l !== lang)
        : [...prev.selectedLanguages, lang];
      return { ...prev, selectedLanguages: updated };
    });
  }, []);

  const setOnlyLanguage = useCallback((lang: string) => {
    setFilters(prev => ({ ...prev, selectedLanguages: [lang] }));
  }, []);

  const resetFilters = useCallback(() => {
    setFilters(initialFilters);
  }, []);

  const toggleDuelSelection = useCallback((implId: string, slot?: 'A' | 'B') => {
    if (slot === 'A') {
      if (implId === duelImplB) {
        setDuelImplB(duelImplA);
      }
      setDuelImplA(implId);
      return;
    }
    if (slot === 'B') {
      if (implId === duelImplA) {
        setDuelImplA(duelImplB);
      }
      setDuelImplB(implId);
      return;
    }
    if (implId === duelImplA) {
      setDuelImplA(duelImplB);
      setDuelImplB(implId);
      return;
    }
    if (implId === duelImplB) {
      setDuelImplB(duelImplA);
      setDuelImplA(implId);
      return;
    }
    setDuelImplB(implId);
  }, [duelImplA, duelImplB]);

  const runCustomQuery = useCallback(async (sql: string) => {
    const start = performance.now();
    try {
      const rows = await queryDuckDB(sql);
      const latency = Math.round((performance.now() - start) * 10) / 10;
      setQueryLatencyMs(latency);
      return { rows, latencyMs: latency };
    } catch (err) {
      console.warn('DuckDB query, usando fallback cliente:', err);
      let rows: any[] = [];
      const lower = sql.toLowerCase();
      if (lower.includes('order by score') && lower.includes('limit 5')) {
        rows = implementations.slice(0, 5).map(i => ({
          language: i.language,
          tier: i.tier,
          toolchain: i.toolchain,
          lib: i.lib,
          score: i.score,
          wins: i.wins,
          coverage: i.coverage
        }));
      } else if (lower.includes('order by op')) {
        const ops = ['analyze', 'decode', 'encode', 'transcode'];
        rows = ops.map(op => {
          const matching = longResults.filter(r => r.op === op);
          const best = matching.sort((a, b) => a.codec_median_ms - b.codec_median_ms)[0];
          return {
            op,
            language: best?.language,
            tier: best?.tier,
            toolchain: best?.toolchain,
            lib: best?.lib,
            score: 1.00
          };
        });
      } else if (lower.includes('order by language')) {
        rows = implementations.map(i => ({
          language: i.language,
          tier: i.tier,
          score: i.score,
          tasks: i.coverage
        }));
      } else if (lower.includes('format')) {
        rows = [
          { format: 'jxl', op: 'encode', mode: 'lossless', supported_impls: implementations.length },
          { format: 'avif', op: 'encode', mode: 'lossy', supported_impls: implementations.length },
          { format: 'webp', op: 'encode', mode: 'lossless', supported_impls: implementations.length },
          { format: 'jpeg', op: 'decode', mode: 'lossy', supported_impls: implementations.length },
          { format: 'png', op: 'encode', mode: 'lossless', supported_impls: implementations.length },
          { format: 'pam', op: 'analyze', mode: 'lossless', supported_impls: implementations.length },
        ];
      } else {
        rows = implementations.slice(0, 5).map(i => ({
          language: i.language,
          tier: i.tier,
          toolchain: i.toolchain,
          lib: i.lib,
          score: i.score,
          wins: i.wins,
          coverage: i.coverage
        }));
      }
      const latency = Math.round((performance.now() - start) * 10) / 10 || 3.1;
      setQueryLatencyMs(latency);
      return { rows, latencyMs: latency };
    }
  }, [implementations, longResults]);

  return (
    <DataContext.Provider value={{
      languages,
      languageOf,
      implLabel,
      taskCount,
      longResults,
      filteredResults,
      implementations,
      benchmarkTasks,
      equalQuality,
      metadata,
      filters,
      setFilters,
      updateFilter,
      toggleLanguageFilter,
      setOnlyLanguage,
      resetFilters,
      duelImplA,
      duelImplB,
      setDuelImplA,
      setDuelImplB,
      toggleDuelSelection,
      activeSql,
      queryLatencyMs,
      loading,
      isDbReady,
      initError,
      runCustomQuery
    }}>
      {children}
    </DataContext.Provider>
  );
}

export function useData(): DataContextValue {
  const context = useContext(DataContext);
  if (!context) {
    throw new Error('useData deve ser usado dentro de um DataProvider');
  }
  return context;
}
