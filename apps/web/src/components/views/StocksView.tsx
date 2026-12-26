"use client";

import React, { useEffect, useMemo, useState } from "react";
import { get, post } from "../../lib/api";
import TimeMachineModal from "../overview/TimeMachineModal";

interface StockQuote {
  symbol: string;
  name: string;
  market: "US" | "NGX";
  currency: "USD" | "NGN";
  sector: string;
  price: number;
  change: number;
  change_pct: number;
  open: number;
  high: number;
  low: number;
  volume: number;
  pe_ratio: number;
  dividend_yield: number;
  market_cap: string;
  high_52w: number;
  low_52w: number;
  is_market_open: boolean;
  updated_at: string;
}

interface PortfolioPosition {
  id: string;
  symbol: string;
  name: string;
  sector: string;
  shares: number;
  avg_buy_price: number;
  current_price: number;
  cost_basis: number;
  current_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  weight_pct: number;
  target_weight_pct: number;
  dividend_yield: number;
  action_recommendation: string;
  currency: string;
}

interface PortfolioSummary {
  total_value: number;
  total_cost: number;
  total_unrealized_pnl: number;
  total_unrealized_pnl_pct: number;
  cash_balance: number;
  total_equity: number;
  currency: string;
  positions_count: number;
  top_gainer?: string;
  top_loser?: string;
  last_updated: string;
  positions: PortfolioPosition[];
}

interface MarketStatuses {
  timestamp: string;
  ngx: {
    name: string;
    is_open: boolean;
    status_text: string;
    currency: string;
    timezone: string;
    hours: string;
  };
  us: {
    name: string;
    is_open: boolean;
    status_text: string;
    currency: string;
    timezone: string;
    hours: string;
  };
  macro_fx: {
    usd_ngn_rate: number;
    ngx_asi_index: number;
    ngx_asi_change_pct: number;
    sp500_index: number;
    sp500_change_pct: number;
  };
}

interface NewsItem {
  id: string;
  symbol: string;
  market: string;
  title: string;
  summary: string;
  source: string;
  time_ago: string;
  published_at: string;
  sentiment_score: number;
  sentiment_label: string;
  impact: string;
}

interface InsiderTransaction {
  id: string;
  symbol: string;
  market: string;
  currency: string;
  insider_name: string;
  role: string;
  transaction_type: string;
  filing_date: string;
  trade_date: string;
  shares: number;
  price: number;
  total_value: number;
  shares_owned_after: number;
  impact: string;
}

interface StockSearchResult {
  symbol: string;
  name: string;
  market: "US" | "NGX";
  currency: "USD" | "NGN";
  sector: string;
  price: number;
  change: number;
  change_pct: number;
  pe_ratio: number;
  dividend_yield: number;
  market_cap: string;
}

interface QuarterlyReport {
  period: string;
  fiscal_year: number;
  quarter: number;
  filing_date: string;
  revenue: number;
  cost_of_sales: number;
  gross_profit: number;
  operating_expenses: number;
  operating_income: number;
  net_income: number;
  eps: number;
  gross_margin_pct: number;
  operating_margin_pct: number;
  net_margin_pct: number;
  revenue_yoy_growth_pct: number;
  net_income_yoy_growth_pct: number;
  total_assets: number;
  total_liabilities: number;
  total_equity: number;
  cash_and_equivalents: number;
  total_debt: number;
  debt_to_equity: number;
}

interface SnowflakeData {
  valuation: number;
  future_growth: number;
  past_performance: number;
  financial_health: number;
  dividend: number;
  total_score: number;
  overall_rating: string;
  dcf_fair_value: number;
  current_price: number;
  undervalued_pct: number;
}

interface FinancialsResponse {
  symbol: string;
  name: string;
  currency: string;
  sector: string;
  market: string;
  current_price: number;
  pe_ratio: number;
  dividend_yield: number;
  market_cap: string;
  latest_quarter: string;
  quarterly_reports: QuarterlyReport[];
  snowflake: SnowflakeData;
  ai_financial_audit: string;
}

interface StockAnalysis {
  symbol: string;
  name: string;
  market: string;
  currency: string;
  current_price: number;
  trend: string;
  rsi: number;
  adx: number;
  ema20: number;
  ema50: number;
  support_level: number;
  resistance_level: number;
  valuation_status: string;
  signal: string;
  confidence_score: number;
  entry_zone: string;
  stop_loss: number;
  take_profit: number;
  expected_rr: number;
  catalysts: string[];
  timing_narrative: string;
  news_sentiment_score?: number;
  news_sentiment_label?: string;
  news_catalyst?: string;
  insider_sentiment?: string;
  prediction_explanation?: string;
  insider_details?: {
    transactions_count: number;
    total_buy_value: number;
    total_sell_value: number;
    net_flow: number;
    insider_sentiment: string;
    sentiment_tag: string;
    transactions: InsiderTransaction[];
  };
  recent_news?: NewsItem[];
}

export default function StocksView() {
  const [activeSubTab, setActiveSubTab] = useState<
    "portfolio" | "scanner" | "news" | "insiders"
  >("portfolio");
  const [quotes, setQuotes] = useState<StockQuote[]>([]);
  const [portfolio, setPortfolio] = useState<PortfolioSummary | null>(null);
  const [marketStatuses, setMarketStatuses] = useState<MarketStatuses | null>(
    null,
  );
  const [newsFeed, setNewsFeed] = useState<NewsItem[]>([]);
  const [insidersFeed, setInsidersFeed] = useState<InsiderTransaction[]>([]);
  const [topMoversMarket, setTopMoversMarket] = useState<"all" | "ngx" | "us">(
    "all",
  );
  const [screenerViewMode, setScreenerViewMode] = useState<"table" | "bubbles">(
    "table",
  );
  const [loading, setLoading] = useState<boolean>(true);

  // Screener Filters
  const [screenerFilter, setScreenerFilter] = useState<
    "all" | "ngx" | "us" | "buy" | "div"
  >("all");
  const [searchQuery, setSearchQuery] = useState<string>("");

  // Modals & Deep Inspection
  const [selectedStockAnalysis, setSelectedStockAnalysis] =
    useState<StockAnalysis | null>(null);
  const [selectedStockFinancials, setSelectedStockFinancials] =
    useState<FinancialsResponse | null>(null);
  const [analysisModalTab, setAnalysisModalTab] = useState<
    "timing" | "financials" | "snowflake" | "news" | "insider"
  >("timing");
  const [analysisLoading, setAnalysisLoading] = useState<boolean>(false);
  const [showAddPositionModal, setShowAddPositionModal] =
    useState<boolean>(false);
  const [showTimeMachineForSymbol, setShowTimeMachineForSymbol] =
    useState<StockQuote | null>(null);

  // Autocomplete & Add Position Form State
  const [stockSearchInput, setStockSearchInput] = useState<string>("");
  const [autocompleteResults, setAutocompleteResults] = useState<
    StockSearchResult[]
  >([]);
  const [isSearchingStock, setIsSearchingStock] = useState<boolean>(false);
  const [formSymbol, setFormSymbol] = useState<string>("GTCO");
  const [formName, setFormName] = useState<string>(
    "Guaranty Trust Holding Co Plc",
  );
  const [formMarket, setFormMarket] = useState<"US" | "NGX">("NGX");
  const [formCurrency, setFormCurrency] = useState<"USD" | "NGN">("NGN");
  const [formLivePrice, setFormLivePrice] = useState<number>(54.8);
  const [formShares, setFormShares] = useState<string>("1000");
  const [formBuyPrice, setFormBuyPrice] = useState<string>("54.80");
  const [formTargetWeight, setFormTargetWeight] = useState<string>("15");

  // Cash update modal state
  const [showCashModal, setShowCashModal] = useState<boolean>(false);
  const [cashInput, setCashInput] = useState<string>("");

  const fetchData = async () => {
    try {
      setLoading(true);
      const [overviewRes, quotesRes, portfolioRes, newsRes, insidersRes] =
        await Promise.all([
          get<{ market_statuses: MarketStatuses }>("stocks/overview"),
          get<{ quotes: StockQuote[] }>("stocks/quotes"),
          get<PortfolioSummary>("stocks/portfolio"),
          get<{ news: NewsItem[] }>("stocks/news"),
          get<{ transactions: InsiderTransaction[] }>("stocks/insiders"),
        ]);

      if (overviewRes?.market_statuses)
        setMarketStatuses(overviewRes.market_statuses);
      if (quotesRes?.quotes) setQuotes(quotesRes.quotes);
      if (newsRes?.news) setNewsFeed(newsRes.news);
      if (insidersRes?.transactions) setInsidersFeed(insidersRes.transactions);
      if (portfolioRes) {
        setPortfolio(portfolioRes);
        setCashInput(String(portfolioRes.cash_balance));
      }
    } catch (e) {
      console.error("Failed to load stocks data", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 15000);
    return () => clearInterval(interval);
  }, []);

  // Autocomplete debounced search for Add Position Modal
  useEffect(() => {
    if (!showAddPositionModal) return;
    const query = stockSearchInput.trim();
    if (query.length < 1) {
      const defaultList: StockSearchResult[] = quotes.slice(0, 8).map((q) => ({
        symbol: q.symbol,
        name: q.name,
        market: q.market,
        currency: q.currency,
        sector: q.sector,
        price: q.price,
        change: q.change,
        change_pct: q.change_pct,
        pe_ratio: q.pe_ratio,
        dividend_yield: q.dividend_yield,
        market_cap: q.market_cap,
      }));
      setAutocompleteResults(defaultList);
      return;
    }

    const timer = setTimeout(async () => {
      setIsSearchingStock(true);
      try {
        const res = await get<{ results: StockSearchResult[] }>(
          `stocks/search?q=${encodeURIComponent(query)}&limit=10`,
        );
        if (res?.results) {
          setAutocompleteResults(res.results);
        } else {
          const local = quotes
            .filter(
              (q) =>
                q.symbol.toLowerCase().includes(query.toLowerCase()) ||
                q.name.toLowerCase().includes(query.toLowerCase()),
            )
            .map((q) => ({
              symbol: q.symbol,
              name: q.name,
              market: q.market,
              currency: q.currency,
              sector: q.sector,
              price: q.price,
              change: q.change,
              change_pct: q.change_pct,
              pe_ratio: q.pe_ratio,
              dividend_yield: q.dividend_yield,
              market_cap: q.market_cap,
            }));
          setAutocompleteResults(local);
        }
      } catch (err) {
        console.error("Search failed", err);
      } finally {
        setIsSearchingStock(false);
      }
    }, 200);

    return () => clearTimeout(timer);
  }, [stockSearchInput, showAddPositionModal, quotes]);

  const handleSelectAutocompleteStock = (stock: StockSearchResult) => {
    setFormSymbol(stock.symbol);
    setFormName(stock.name);
    setFormMarket(stock.market);
    setFormCurrency(stock.currency);
    setFormLivePrice(stock.price);
    setFormBuyPrice(String(stock.price));
    setStockSearchInput("");
  };

  const handleInspectStock = async (
    symbol: string,
    initialTab:
      "timing" | "financials" | "snowflake" | "news" | "insider" = "timing",
  ) => {
    setAnalysisLoading(true);
    setAnalysisModalTab(initialTab);
    try {
      const [analysisRes, financialsRes] = await Promise.all([
        get<StockAnalysis>(`stocks/analysis/${symbol}`),
        get<FinancialsResponse>(`stocks/financials/${symbol}`),
      ]);
      if (analysisRes) setSelectedStockAnalysis(analysisRes);
      if (financialsRes) setSelectedStockFinancials(financialsRes);
    } catch (e) {
      console.error("Failed to fetch stock analysis or financials", e);
    } finally {
      setAnalysisLoading(false);
    }
  };

  const handleSavePosition = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formSymbol || !formShares || !formBuyPrice) return;
    try {
      await post("stocks/portfolio/add", {
        symbol: formSymbol.trim().toUpperCase(),
        shares: parseInt(formShares, 10),
        avg_buy_price: parseFloat(formBuyPrice),
        target_weight_pct: parseFloat(formTargetWeight) || 10.0,
        name: formName,
      });
      setShowAddPositionModal(false);
      fetchData();
    } catch (err) {
      console.error("Failed to add position", err);
    }
  };

  const handleDeletePosition = async (symbol: string) => {
    if (!confirm(`Remove ${symbol} from your portfolio?`)) return;
    try {
      await post("stocks/portfolio/delete", { symbol });
      fetchData();
    } catch (err) {
      console.error("Failed to delete position", err);
    }
  };

  const handleUpdateCash = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await post("stocks/portfolio/cash", {
        cash_balance: parseFloat(cashInput) || 0.0,
      });
      setShowCashModal(false);
      fetchData();
    } catch (err) {
      console.error("Failed to update cash balance", err);
    }
  };

  // Top Gainers & Top Losers (Real-Time Dynamic Split)
  const topMovers = useMemo(() => {
    let pool = quotes;
    if (topMoversMarket === "ngx")
      pool = quotes.filter((q) => q.market === "NGX");
    if (topMoversMarket === "us")
      pool = quotes.filter((q) => q.market === "US");

    const gainers = [...pool]
      .filter((q) => q.change_pct > 0)
      .sort((a, b) => b.change_pct - a.change_pct)
      .slice(0, 5);
    const losers = [...pool]
      .filter((q) => q.change_pct < 0)
      .sort((a, b) => a.change_pct - b.change_pct)
      .slice(0, 5);

    return { gainers, losers };
  }, [quotes, topMoversMarket]);

  // Filtered screener quotes
  const filteredQuotes = useMemo(() => {
    return quotes.filter((q) => {
      const matchesSearch =
        q.symbol.toLowerCase().includes(searchQuery.toLowerCase()) ||
        q.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        q.sector.toLowerCase().includes(searchQuery.toLowerCase());

      if (!matchesSearch) return false;

      if (screenerFilter === "ngx") return q.market === "NGX";
      if (screenerFilter === "us") return q.market === "US";
      if (screenerFilter === "div") return q.dividend_yield >= 5.0;
      if (screenerFilter === "buy") {
        return (
          q.change_pct >= 0 && (q.pe_ratio < 16 || q.dividend_yield >= 4.5)
        );
      }
      return true;
    });
  }, [quotes, screenerFilter, searchQuery]);

  // Dynamic calculations for Add Position Modal
  const modalCalculations = useMemo(() => {
    const units = parseInt(formShares, 10) || 0;
    const buyPrice = parseFloat(formBuyPrice) || 0;
    const currentPrice = formLivePrice || buyPrice;
    const costBasis = units * buyPrice;
    const currentValue = units * currentPrice;
    const pnl = currentValue - costBasis;
    const pnlPct = costBasis > 0 ? (pnl / costBasis) * 100 : 0;
    const currSym = formCurrency === "NGN" ? "₦" : "$";

    return {
      units,
      buyPrice,
      currentPrice,
      costBasis,
      currentValue,
      pnl,
      pnlPct,
      currSym,
    };
  }, [formShares, formBuyPrice, formLivePrice, formCurrency]);

  return (
    <div className="space-y-6 pb-12 text-slate-100 font-sans">
      {/* Exchange Banner & Macro Bar */}
      <div className="bg-[#0b0f19] border border-slate-800/80 rounded-xl p-4 sm:p-5 shadow-2xl backdrop-blur-md">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400">
              <svg
                className="w-6 h-6"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6"
                />
              </svg>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-white">
                  Equities & Portfolio Terminal
                </h1>
                <span className="text-xs px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/30 font-medium">
                  NGX & Wall St Unified v3.0
                </span>
              </div>
              <p className="text-xs sm:text-sm text-slate-400">
                Integrated insights from NGX Group, StockBubbles, InfoWARE IMDT,
                KoboTerminal, StockAnalysis & Simply Wall St.
              </p>
            </div>
          </div>

          {/* Session Cards & FX */}
          {marketStatuses && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 sm:gap-3 text-xs">
              <div
                className={`p-2.5 rounded-lg border ${marketStatuses.ngx.is_open ? "bg-emerald-950/20 border-emerald-600/40" : "bg-slate-900/60 border-slate-800"}`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-300 flex items-center gap-1">
                    <span>🇳🇬</span> NGX Lagos
                  </span>
                  <span
                    className={`w-2 h-2 rounded-full ${marketStatuses.ngx.is_open ? "bg-emerald-400 animate-pulse" : "bg-slate-500"}`}
                  />
                </div>
                <div className="mt-1 font-mono text-[11px] text-slate-400">
                  {marketStatuses.ngx.status_text}
                </div>
                <div className="text-[10px] text-slate-500">
                  ASI: ₦{marketStatuses.macro_fx.ngx_asi_index.toLocaleString()}{" "}
                  ({marketStatuses.macro_fx.ngx_asi_change_pct >= 0 ? "+" : ""}
                  {marketStatuses.macro_fx.ngx_asi_change_pct}%)
                </div>
              </div>

              <div
                className={`p-2.5 rounded-lg border ${marketStatuses.us.is_open ? "bg-emerald-950/20 border-emerald-600/40" : "bg-slate-900/60 border-slate-800"}`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-300 flex items-center gap-1">
                    <span>🇺🇸</span> Wall Street
                  </span>
                  <span
                    className={`w-2 h-2 rounded-full ${marketStatuses.us.is_open ? "bg-emerald-400 animate-pulse" : "bg-slate-500"}`}
                  />
                </div>
                <div className="mt-1 font-mono text-[11px] text-slate-400">
                  {marketStatuses.us.status_text}
                </div>
                <div className="text-[10px] text-slate-500">
                  S&P: {marketStatuses.macro_fx.sp500_index.toLocaleString()} (
                  {marketStatuses.macro_fx.sp500_change_pct >= 0 ? "+" : ""}
                  {marketStatuses.macro_fx.sp500_change_pct}%)
                </div>
              </div>

              <div className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800">
                <span className="text-slate-400 block font-medium">
                  USD / NGN FX
                </span>
                <span className="font-mono text-amber-400 text-sm font-semibold">
                  ₦{marketStatuses.macro_fx.usd_ngn_rate.toFixed(2)}
                </span>
                <div className="text-[10px] text-slate-500">
                  Official CBN / NAFEM
                </div>
              </div>

              <div className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800">
                <span className="text-slate-400 block font-medium">
                  Covered Universe
                </span>
                <span className="font-mono text-cyan-400 text-sm font-semibold">
                  {quotes.length || 60} Equities
                </span>
                <div className="text-[10px] text-slate-500">
                  NGX + US S&P/Nasdaq
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Sub-Tabs Navigation */}
        <div className="flex flex-wrap items-center gap-2 mt-5 pt-4 border-t border-slate-800/80">
          <button
            onClick={() => setActiveSubTab("portfolio")}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${
              activeSubTab === "portfolio"
                ? "bg-emerald-600 text-white shadow-lg shadow-emerald-900/30"
                : "bg-slate-800/60 hover:bg-slate-800 text-slate-300"
            }`}
          >
            <svg
              className="w-4 h-4"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z"
              />
            </svg>
            Portfolio Manager & Holdings
            {portfolio && portfolio.positions.length > 0 && (
              <span className="ml-1.5 px-2 py-0.2 bg-emerald-800/80 text-emerald-200 text-xs rounded-full">
                {portfolio.positions.length}
              </span>
            )}
          </button>

          <button
            onClick={() => setActiveSubTab("scanner")}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${
              activeSubTab === "scanner"
                ? "bg-blue-600 text-white shadow-lg shadow-blue-900/30"
                : "bg-slate-800/60 hover:bg-slate-800 text-slate-300"
            }`}
          >
            <svg
              className="w-4 h-4"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
              />
            </svg>
            Market Screener & StockBubbles Heatmap
          </button>

          <button
            onClick={() => setActiveSubTab("news")}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${
              activeSubTab === "news"
                ? "bg-amber-600 text-white shadow-lg shadow-amber-900/30"
                : "bg-slate-800/60 hover:bg-slate-800 text-slate-300"
            }`}
          >
            <svg
              className="w-4 h-4"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M19 20H5a2 2 0 01-2-2V6a2 2 0 012-2h10a2 2 0 012 2v1m2 13a2 2 0 01-2-2V7m2 13a2 2 0 002-2V9a2 2 0 00-2-2h-2m-4-3H9M7 16h6M7 8h6v4H7V8z"
              />
            </svg>
            Financial News & Sentiment
            <span className="w-2 h-2 rounded-full bg-amber-400 animate-ping" />
          </button>

          <button
            onClick={() => setActiveSubTab("insiders")}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all flex items-center gap-2 ${
              activeSubTab === "insiders"
                ? "bg-purple-600 text-white shadow-lg shadow-purple-900/30"
                : "bg-slate-800/60 hover:bg-slate-800 text-slate-300"
            }`}
          >
            <svg
              className="w-4 h-4"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z"
              />
            </svg>
            Insider Trading (Form 4 & Directors)
          </button>
        </div>
      </div>

      {/* ========================================================= */}
      {/* TAB 1: PORTFOLIO MANAGER */}
      {/* ========================================================= */}
      {activeSubTab === "portfolio" && (
        <div className="space-y-6">
          {/* Portfolio Metric KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="p-4 rounded-xl bg-[#0b0f19] border border-slate-800/90 shadow-xl">
              <div className="text-xs text-slate-400 uppercase tracking-wider font-semibold">
                Total Portfolio Value
              </div>
              <div className="mt-1 text-2xl font-bold font-mono text-white">
                ₦
                {portfolio
                  ? portfolio.total_equity.toLocaleString(undefined, {
                      minimumFractionDigits: 2,
                    })
                  : "0.00"}
              </div>
              <div className="mt-1 text-xs text-slate-400">
                Holdings: ₦
                {portfolio
                  ? portfolio.total_value.toLocaleString(undefined, {
                      minimumFractionDigits: 2,
                    })
                  : "0.00"}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[#0b0f19] border border-slate-800/90 shadow-xl">
              <div className="text-xs text-slate-400 uppercase tracking-wider font-semibold">
                Total Unrealized P&L
              </div>
              <div
                className={`mt-1 text-2xl font-bold font-mono ${
                  portfolio && portfolio.total_unrealized_pnl >= 0
                    ? "text-emerald-400"
                    : "text-rose-400"
                }`}
              >
                {portfolio && portfolio.total_unrealized_pnl >= 0 ? "+" : ""}₦
                {portfolio
                  ? portfolio.total_unrealized_pnl.toLocaleString(undefined, {
                      minimumFractionDigits: 2,
                    })
                  : "0.00"}
              </div>
              <div
                className={`mt-1 text-xs font-semibold ${
                  portfolio && portfolio.total_unrealized_pnl_pct >= 0
                    ? "text-emerald-400"
                    : "text-rose-400"
                }`}
              >
                {portfolio && portfolio.total_unrealized_pnl_pct >= 0
                  ? "▲"
                  : "▼"}{" "}
                {portfolio
                  ? portfolio.total_unrealized_pnl_pct.toFixed(2)
                  : "0.00"}
                % Overall Return
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[#0b0f19] border border-slate-800/90 shadow-xl">
              <div className="text-xs text-slate-400 uppercase tracking-wider font-semibold">
                Total Cost Basis
              </div>
              <div className="mt-1 text-2xl font-bold font-mono text-slate-300">
                ₦
                {portfolio
                  ? portfolio.total_cost.toLocaleString(undefined, {
                      minimumFractionDigits: 2,
                    })
                  : "0.00"}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Cumulative invested capital
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[#0b0f19] border border-slate-800/90 shadow-xl">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400 uppercase tracking-wider font-semibold">
                  Liquid Cash Reserve
                </span>
                <button
                  onClick={() => setShowCashModal(true)}
                  className="text-[11px] px-2 py-0.5 rounded bg-blue-500/20 text-blue-400 hover:bg-blue-500/30 transition-colors"
                >
                  Adjust
                </button>
              </div>
              <div className="mt-1 text-2xl font-bold font-mono text-cyan-400">
                ₦
                {portfolio
                  ? portfolio.cash_balance.toLocaleString(undefined, {
                      minimumFractionDigits: 2,
                    })
                  : "0.00"}
              </div>
              <div className="mt-1 text-xs text-slate-400">
                Available dry powder for dips
              </div>
            </div>

            <div className="p-4 rounded-xl bg-[#0b0f19] border border-slate-800/90 shadow-xl flex flex-col justify-between">
              <div>
                <div className="text-xs text-slate-400 uppercase tracking-wider font-semibold">
                  Active Holdings
                </div>
                <div className="mt-1 text-2xl font-bold font-mono text-purple-400">
                  {portfolio?.positions_count || 0} Assets
                </div>
              </div>
              <button
                onClick={() => {
                  setStockSearchInput("");
                  setShowAddPositionModal(true);
                }}
                className="w-full mt-2 py-2 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs transition-colors flex items-center justify-center gap-1.5 shadow-lg shadow-emerald-900/30"
              >
                <svg
                  className="w-4 h-4"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M12 4v16m8-8H4"
                  />
                </svg>
                + Add / Update Stock
              </button>
            </div>
          </div>

          {/* Holdings Table */}
          <div className="bg-[#0b0f19] border border-slate-800/90 rounded-xl overflow-hidden shadow-2xl">
            <div className="p-4 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-900/40">
              <div>
                <h2 className="text-base font-bold text-white flex items-center gap-2">
                  <span>💼</span> Current Portfolio Positions & Rebalancing
                  Advice
                </h2>
                <p className="text-xs text-slate-400">
                  Real-time market values, gain/loss calculations, target weight
                  allocations, and automated AI trade timing signals.
                </p>
              </div>
              <button
                onClick={() => {
                  setStockSearchInput("");
                  setShowAddPositionModal(true);
                }}
                className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1 transition-all"
              >
                + Add Stock (with Autocomplete)
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-900/70 text-slate-400 uppercase font-semibold text-[11px] tracking-wider">
                    <th className="py-3 px-4">Asset / Company</th>
                    <th className="py-3 px-4">Sector</th>
                    <th className="py-3 px-4 text-right">Units (Shares)</th>
                    <th className="py-3 px-4 text-right">Avg Buy Price</th>
                    <th className="py-3 px-4 text-right">Current Price</th>
                    <th className="py-3 px-4 text-right">Cost Basis</th>
                    <th className="py-3 px-4 text-right">Current Valuation</th>
                    <th className="py-3 px-4 text-right">Gain / Loss</th>
                    <th className="py-3 px-4 text-center">Portfolio Weight</th>
                    <th className="py-3 px-4">AI Rebalance Action</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono">
                  {portfolio && portfolio.positions.length > 0 ? (
                    portfolio.positions.map((pos) => {
                      const isProfit = pos.unrealized_pnl >= 0;
                      const currSym = pos.currency === "USD" ? "$" : "₦";
                      return (
                        <tr
                          key={pos.id}
                          className="hover:bg-slate-800/30 transition-colors"
                        >
                          <td className="py-3.5 px-4 font-sans font-medium text-white">
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-sm text-cyan-400">
                                {pos.symbol}
                              </span>
                              <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-800 text-slate-400">
                                {pos.currency === "USD" ? "🇺🇸 US" : "🇳🇬 NGX"}
                              </span>
                            </div>
                            <div className="text-[11px] text-slate-400 truncate max-w-[200px]">
                              {pos.name}
                            </div>
                          </td>
                          <td className="py-3 px-4 font-sans text-slate-400 text-xs">
                            {pos.sector}
                          </td>
                          <td className="py-3 px-4 text-right text-slate-200 font-semibold">
                            {pos.shares.toLocaleString()}
                          </td>
                          <td className="py-3 px-4 text-right text-slate-300">
                            {currSym}
                            {pos.avg_buy_price.toFixed(2)}
                          </td>
                          <td className="py-3 px-4 text-right text-white font-bold">
                            {currSym}
                            {pos.current_price.toFixed(2)}
                          </td>
                          <td className="py-3 px-4 text-right text-slate-400">
                            {currSym}
                            {pos.cost_basis.toLocaleString(undefined, {
                              minimumFractionDigits: 2,
                            })}
                          </td>
                          <td className="py-3 px-4 text-right text-white font-bold">
                            {currSym}
                            {pos.current_value.toLocaleString(undefined, {
                              minimumFractionDigits: 2,
                            })}
                          </td>
                          <td className="py-3 px-4 text-right">
                            <div
                              className={`font-bold ${isProfit ? "text-emerald-400" : "text-rose-400"}`}
                            >
                              {isProfit ? "+" : ""}
                              {currSym}
                              {pos.unrealized_pnl.toLocaleString(undefined, {
                                minimumFractionDigits: 2,
                              })}
                            </div>
                            <div
                              className={`text-[10px] ${isProfit ? "text-emerald-400/80" : "text-rose-400/80"}`}
                            >
                              ({isProfit ? "+" : ""}
                              {pos.unrealized_pnl_pct.toFixed(2)}%)
                            </div>
                          </td>
                          <td className="py-3 px-4 text-center">
                            <div className="text-slate-200 font-bold">
                              {pos.weight_pct}%
                            </div>
                            <div className="text-[10px] text-slate-400">
                              Target: {pos.target_weight_pct}%
                            </div>
                          </td>
                          <td className="py-3 px-4 font-sans">
                            <span
                              className={`px-2 py-1 rounded text-[11px] font-semibold border ${
                                pos.action_recommendation.includes("TRIM")
                                  ? "bg-amber-950/40 text-amber-300 border-amber-600/50"
                                  : pos.action_recommendation.includes(
                                        "ACCUMULATE",
                                      )
                                    ? "bg-emerald-950/40 text-emerald-300 border-emerald-600/50"
                                    : "bg-blue-950/40 text-blue-300 border-blue-600/50"
                              }`}
                            >
                              {pos.action_recommendation}
                            </span>
                          </td>
                          <td className="py-3 px-4 text-right">
                            <div className="flex items-center justify-end gap-1.5 font-sans">
                              <button
                                onClick={() =>
                                  handleInspectStock(pos.symbol, "timing")
                                }
                                className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-cyan-300 text-[11px] transition-colors"
                              >
                                Timing
                              </button>
                              <button
                                onClick={() =>
                                  handleInspectStock(pos.symbol, "financials")
                                }
                                className="px-2 py-1 rounded bg-blue-950/60 hover:bg-blue-900 border border-blue-700/50 text-blue-300 text-[11px] transition-colors"
                              >
                                Financials
                              </button>
                              <button
                                onClick={() => handleDeletePosition(pos.symbol)}
                                className="p-1 rounded hover:bg-rose-900/40 text-slate-500 hover:text-rose-400 transition-colors"
                                title="Remove position"
                              >
                                <svg
                                  className="w-4 h-4"
                                  fill="none"
                                  viewBox="0 0 24 24"
                                  stroke="currentColor"
                                >
                                  <path
                                    strokeLinecap="round"
                                    strokeLinejoin="round"
                                    strokeWidth={2}
                                    d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"
                                  />
                                </svg>
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr>
                      <td
                        colSpan={11}
                        className="py-8 text-center text-slate-500 font-sans"
                      >
                        No positions added yet. Click &quot;+ Add Stock (with
                        Autocomplete)&quot; to enter your first holding.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================= */}
      {/* TAB 2: MARKET SCREENER & STOCKBUBBLES HEATMAP */}
      {/* ========================================================= */}
      {activeSubTab === "scanner" && (
        <div className="space-y-6">
          {/* REAL-TIME TOP GAINERS & TOP LOSERS */}
          <div className="bg-[#0b0f19] border border-slate-800 rounded-xl p-4 sm:p-5 shadow-2xl">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-800">
              <div>
                <h2 className="text-lg font-bold text-white flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse" />
                  Real-Time Market Movers (Top Gainers & Losers)
                </h2>
                <p className="text-xs text-slate-400">
                  Continuous institutional volume and price momentum updates
                  across Nigerian and US stock markets.
                </p>
              </div>

              {/* Market Filter for Movers */}
              <div className="flex items-center gap-1.5 p-1 rounded-lg bg-slate-900 border border-slate-800 text-xs">
                <button
                  onClick={() => setTopMoversMarket("all")}
                  className={`px-3 py-1 rounded-md transition-all font-medium ${
                    topMoversMarket === "all"
                      ? "bg-slate-800 text-white shadow"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  Global Universe
                </button>
                <button
                  onClick={() => setTopMoversMarket("ngx")}
                  className={`px-3 py-1 rounded-md transition-all font-medium ${
                    topMoversMarket === "ngx"
                      ? "bg-slate-800 text-white shadow"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  🇳🇬 NGX Only
                </button>
                <button
                  onClick={() => setTopMoversMarket("us")}
                  className={`px-3 py-1 rounded-md transition-all font-medium ${
                    topMoversMarket === "us"
                      ? "bg-slate-800 text-white shadow"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  🇺🇸 US Only
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mt-4">
              {/* TOP GAINERS */}
              <div className="bg-slate-900/40 border border-emerald-900/30 rounded-xl p-3.5">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2 text-emerald-400 font-bold text-sm">
                    <svg
                      className="w-4 h-4"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6"
                      />
                    </svg>
                    TOP 5 GAINERS
                  </div>
                  <span className="text-[10px] text-emerald-400/80 bg-emerald-950/40 px-2 py-0.5 rounded font-mono">
                    Bullish Momentum
                  </span>
                </div>
                <div className="space-y-2">
                  {topMovers.gainers.map((g, idx) => (
                    <div
                      key={g.symbol}
                      className="flex items-center justify-between p-2.5 rounded-lg bg-slate-950/50 hover:bg-slate-800/40 border border-slate-800/60 transition-colors"
                    >
                      <div className="flex items-center gap-2.5">
                        <span className="w-5 h-5 rounded-full bg-emerald-500/20 text-emerald-300 font-bold text-xs flex items-center justify-center font-mono">
                          {idx + 1}
                        </span>
                        <div>
                          <div className="font-bold text-sm text-white flex items-center gap-1.5">
                            {g.symbol}
                            <span className="text-[10px] text-slate-400 font-normal">
                              {g.market === "US" ? "🇺🇸" : "🇳🇬"} {g.sector}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-400 truncate max-w-[170px]">
                            {g.name}
                          </div>
                        </div>
                      </div>

                      <div className="text-right">
                        <div className="font-mono text-sm font-bold text-white">
                          {g.currency === "USD" ? "$" : "₦"}
                          {g.price.toFixed(2)}
                        </div>
                        <div className="text-xs font-semibold text-emerald-400 font-mono">
                          +{g.change_pct.toFixed(2)}%
                        </div>
                      </div>

                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => handleInspectStock(g.symbol, "timing")}
                          className="px-2.5 py-1 rounded bg-emerald-950/50 border border-emerald-600/40 hover:bg-emerald-900/60 text-emerald-300 text-xs font-medium transition-colors"
                        >
                          Timing
                        </button>
                        <button
                          onClick={() =>
                            handleInspectStock(g.symbol, "financials")
                          }
                          className="px-2 py-1 rounded bg-blue-950/50 border border-blue-600/40 hover:bg-blue-900/60 text-blue-300 text-xs font-medium transition-colors"
                        >
                          Reports
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* TOP LOSERS */}
              <div className="bg-slate-900/40 border border-rose-900/30 rounded-xl p-3.5">
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2 text-rose-400 font-bold text-sm">
                    <svg
                      className="w-4 h-4"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M13 17h8m0 0V9m0 8l-8-8-4 4-6-6"
                      />
                    </svg>
                    TOP 5 LOSERS / PULLBACKS
                  </div>
                  <span className="text-[10px] text-rose-400/80 bg-rose-950/40 px-2 py-0.5 rounded font-mono">
                    Dip Buying / Value Retest
                  </span>
                </div>
                <div className="space-y-2">
                  {topMovers.losers.map((l, idx) => (
                    <div
                      key={l.symbol}
                      className="flex items-center justify-between p-2.5 rounded-lg bg-slate-950/50 hover:bg-slate-800/40 border border-slate-800/60 transition-colors"
                    >
                      <div className="flex items-center gap-2.5">
                        <span className="w-5 h-5 rounded-full bg-rose-500/20 text-rose-300 font-bold text-xs flex items-center justify-center font-mono">
                          {idx + 1}
                        </span>
                        <div>
                          <div className="font-bold text-sm text-white flex items-center gap-1.5">
                            {l.symbol}
                            <span className="text-[10px] text-slate-400 font-normal">
                              {l.market === "US" ? "🇺🇸" : "🇳🇬"} {l.sector}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-400 truncate max-w-[170px]">
                            {l.name}
                          </div>
                        </div>
                      </div>

                      <div className="text-right">
                        <div className="font-mono text-sm font-bold text-white">
                          {l.currency === "USD" ? "$" : "₦"}
                          {l.price.toFixed(2)}
                        </div>
                        <div className="text-xs font-semibold text-rose-400 font-mono">
                          {l.change_pct.toFixed(2)}%
                        </div>
                      </div>

                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => handleInspectStock(l.symbol, "timing")}
                          className="px-2.5 py-1 rounded bg-rose-950/50 border border-rose-600/40 hover:bg-rose-900/60 text-rose-300 text-xs font-medium transition-colors"
                        >
                          Timing
                        </button>
                        <button
                          onClick={() =>
                            handleInspectStock(l.symbol, "financials")
                          }
                          className="px-2 py-1 rounded bg-blue-950/50 border border-blue-600/40 hover:bg-blue-900/60 text-blue-300 text-xs font-medium transition-colors"
                        >
                          Reports
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* FILTER BAR, SEARCH & VIEW MODE SWITCHER */}
          <div className="bg-[#0b0f19] border border-slate-800/80 rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xl">
            <div className="flex flex-wrap items-center gap-1.5 text-xs font-medium">
              <button
                onClick={() => setScreenerFilter("all")}
                className={`px-3 py-1.5 rounded-lg transition-colors ${
                  screenerFilter === "all"
                    ? "bg-slate-700 text-white"
                    : "bg-slate-900 hover:bg-slate-800 text-slate-400"
                }`}
              >
                All Equities ({quotes.length})
              </button>
              <button
                onClick={() => setScreenerFilter("ngx")}
                className={`px-3 py-1.5 rounded-lg transition-colors ${
                  screenerFilter === "ngx"
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-900 hover:bg-slate-800 text-slate-400"
                }`}
              >
                🇳🇬 NGX Lagos ({quotes.filter((q) => q.market === "NGX").length})
              </button>
              <button
                onClick={() => setScreenerFilter("us")}
                className={`px-3 py-1.5 rounded-lg transition-colors ${
                  screenerFilter === "us"
                    ? "bg-blue-600 text-white"
                    : "bg-slate-900 hover:bg-slate-800 text-slate-400"
                }`}
              >
                🇺🇸 US Wall St ({quotes.filter((q) => q.market === "US").length})
              </button>
              <button
                onClick={() => setScreenerFilter("buy")}
                className={`px-3 py-1.5 rounded-lg transition-colors ${
                  screenerFilter === "buy"
                    ? "bg-cyan-600 text-white"
                    : "bg-slate-900 hover:bg-slate-800 text-slate-400"
                }`}
              >
                ⚡ Value / Momentum Picks
              </button>
              <button
                onClick={() => setScreenerFilter("div")}
                className={`px-3 py-1.5 rounded-lg transition-colors ${
                  screenerFilter === "div"
                    ? "bg-purple-600 text-white"
                    : "bg-slate-900 hover:bg-slate-800 text-slate-400"
                }`}
              >
                💰 High Dividend (≥5%)
              </button>
            </div>

            <div className="flex items-center gap-2">
              {/* View Switcher: Table vs StockBubbles */}
              <div className="flex items-center p-0.5 rounded-lg bg-slate-900 border border-slate-800 text-xs font-semibold">
                <button
                  onClick={() => setScreenerViewMode("table")}
                  className={`px-2.5 py-1 rounded transition-colors flex items-center gap-1 ${
                    screenerViewMode === "table"
                      ? "bg-slate-800 text-white shadow"
                      : "text-slate-400 hover:text-white"
                  }`}
                  title="Table View"
                >
                  <span>📋</span> Table
                </button>
                <button
                  onClick={() => setScreenerViewMode("bubbles")}
                  className={`px-2.5 py-1 rounded transition-colors flex items-center gap-1 ${
                    screenerViewMode === "bubbles"
                      ? "bg-blue-600 text-white shadow"
                      : "text-slate-400 hover:text-white"
                  }`}
                  title="StockBubbles.com.ng Heatmap Matrix"
                >
                  <span>🫧</span> Bubbles
                </button>
              </div>

              <div className="relative w-full sm:w-56">
                <input
                  type="text"
                  placeholder="Search ticker, name, sector..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full px-3 py-1.5 pl-8 rounded-lg bg-slate-900 border border-slate-700 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-cyan-500 font-sans"
                />
                <svg
                  className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-slate-500"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth={2}
                    d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"
                  />
                </svg>
              </div>
            </div>
          </div>

          {/* VIEW MODE 1: STOCKBUBBLES HEATMAP MATRIX (StockBubbles.com.ng Style) */}
          {screenerViewMode === "bubbles" && (
            <div className="bg-[#0b0f19] border border-slate-800/90 rounded-xl p-5 shadow-2xl">
              <div className="flex items-center justify-between mb-4 pb-3 border-b border-slate-800">
                <div className="flex items-center gap-2">
                  <span className="text-xl">🫧</span>
                  <div>
                    <h3 className="font-bold text-white text-base">
                      StockBubbles Market Matrix
                    </h3>
                    <p className="text-xs text-slate-400">
                      Interactive visual map where size is proportional to
                      Market Capitalization and color indicates daily
                      performance.
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 text-xs font-mono">
                  <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                    ▲ Gainers
                  </span>
                  <span className="px-2 py-0.5 rounded bg-rose-500/20 text-rose-400 border border-rose-500/30">
                    ▼ Losers
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3">
                {filteredQuotes.map((q) => {
                  const isUp = q.change_pct >= 0;
                  const isLargeGain = q.change_pct >= 2.0;
                  const isLargeDrop = q.change_pct <= -2.0;
                  const currSym = q.currency === "USD" ? "$" : "₦";

                  return (
                    <div
                      key={q.symbol}
                      onClick={() => handleInspectStock(q.symbol, "financials")}
                      className={`p-3.5 rounded-xl border cursor-pointer transition-all transform hover:-translate-y-1 hover:shadow-xl flex flex-col justify-between ${
                        isLargeGain
                          ? "bg-gradient-to-br from-emerald-950/70 via-slate-900 to-emerald-900/30 border-emerald-500/60 shadow-emerald-950/30"
                          : isUp
                            ? "bg-gradient-to-br from-emerald-950/40 via-slate-900 to-slate-950 border-emerald-700/40"
                            : isLargeDrop
                              ? "bg-gradient-to-br from-rose-950/70 via-slate-900 to-rose-900/30 border-rose-500/60 shadow-rose-950/30"
                              : "bg-gradient-to-br from-rose-950/40 via-slate-900 to-slate-950 border-rose-700/40"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-base text-white font-mono">
                          {q.symbol}
                        </span>
                        <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-800/80 text-slate-300">
                          {q.market === "US" ? "🇺🇸" : "🇳🇬"}
                        </span>
                      </div>

                      <div className="text-[11px] text-slate-400 truncate mt-1">
                        {q.name}
                      </div>

                      <div className="mt-3 pt-2 border-t border-slate-800/60 flex items-center justify-between font-mono">
                        <div className="text-sm font-bold text-white">
                          {currSym}
                          {q.price.toFixed(2)}
                        </div>
                        <div
                          className={`text-xs font-bold ${isUp ? "text-emerald-400" : "text-rose-400"}`}
                        >
                          {isUp ? "+" : ""}
                          {q.change_pct.toFixed(2)}%
                        </div>
                      </div>

                      <div className="mt-1 flex items-center justify-between text-[10px] text-slate-500">
                        <span>Cap: {q.market_cap}</span>
                        <span className="text-cyan-400 font-semibold hover:underline">
                          Audit →
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* VIEW MODE 2: INSTITUTIONAL TABLE VIEW */}
          {screenerViewMode === "table" && (
            <div className="bg-[#0b0f19] border border-slate-800/90 rounded-xl overflow-hidden shadow-2xl">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 bg-slate-900/80 text-slate-400 uppercase font-semibold text-[11px] tracking-wider">
                      <th className="py-3 px-4">Symbol / Name</th>
                      <th className="py-3 px-4">Market</th>
                      <th className="py-3 px-4">Sector</th>
                      <th className="py-3 px-4 text-right">Price</th>
                      <th className="py-3 px-4 text-right">24h Change</th>
                      <th className="py-3 px-4 text-right">P/E Ratio</th>
                      <th className="py-3 px-4 text-right">Div Yield</th>
                      <th className="py-3 px-4 text-right">Market Cap</th>
                      <th className="py-3 px-4 text-right">Volume</th>
                      <th className="py-3 px-4 text-right">
                        Analytics & Reports
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 font-mono">
                    {filteredQuotes.map((q) => {
                      const isUp = q.change_pct >= 0;
                      const currSym = q.currency === "USD" ? "$" : "₦";
                      return (
                        <tr
                          key={q.symbol}
                          className="hover:bg-slate-800/30 transition-colors"
                        >
                          <td className="py-3 px-4 font-sans">
                            <div className="font-bold text-white text-sm">
                              {q.symbol}
                            </div>
                            <div className="text-[11px] text-slate-400 truncate max-w-[180px]">
                              {q.name}
                            </div>
                          </td>
                          <td className="py-3 px-4 font-sans">
                            <span
                              className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                                q.market === "US"
                                  ? "bg-blue-900/40 text-blue-300 border border-blue-700/40"
                                  : "bg-emerald-900/40 text-emerald-300 border border-emerald-700/40"
                              }`}
                            >
                              {q.market === "US" ? "🇺🇸 US" : "🇳🇬 NGX"}
                            </span>
                          </td>
                          <td className="py-3 px-4 font-sans text-slate-400 text-xs">
                            {q.sector}
                          </td>
                          <td className="py-3 px-4 text-right font-bold text-white text-sm">
                            {currSym}
                            {q.price.toFixed(2)}
                          </td>
                          <td
                            className={`py-3 px-4 text-right font-bold ${isUp ? "text-emerald-400" : "text-rose-400"}`}
                          >
                            {isUp ? "+" : ""}
                            {q.change_pct.toFixed(2)}%
                          </td>
                          <td className="py-3 px-4 text-right text-slate-300">
                            {q.pe_ratio > 0 ? q.pe_ratio.toFixed(1) : "—"}
                          </td>
                          <td className="py-3 px-4 text-right text-purple-300 font-semibold">
                            {q.dividend_yield > 0
                              ? `${q.dividend_yield.toFixed(1)}%`
                              : "0.0%"}
                          </td>
                          <td className="py-3 px-4 text-right text-slate-400 font-sans">
                            {q.market_cap}
                          </td>
                          <td className="py-3 px-4 text-right text-slate-400">
                            {q.volume.toLocaleString()}
                          </td>
                          <td className="py-3 px-4 text-right font-sans">
                            <div className="flex items-center justify-end gap-1.5">
                              <button
                                onClick={() =>
                                  handleInspectStock(q.symbol, "timing")
                                }
                                className="px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-xs transition-colors"
                              >
                                Timing
                              </button>
                              <button
                                onClick={() =>
                                  handleInspectStock(q.symbol, "financials")
                                }
                                className="px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-500 text-white font-medium text-xs transition-colors"
                              >
                                Financials
                              </button>
                              <button
                                onClick={() => setShowTimeMachineForSymbol(q)}
                                className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs transition-colors"
                                title="Time Machine Replay"
                              >
                                Replay
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========================================================= */}
      {/* TAB 3: FINANCIAL NEWS & SENTIMENT */}
      {/* ========================================================= */}
      {activeSubTab === "news" && (
        <div className="space-y-4">
          <div className="bg-[#0b0f19] border border-slate-800 rounded-xl p-4 sm:p-5 shadow-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-white flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-amber-400 animate-pulse" />
                Live Stock News Sentinel & AI Sentiment
              </h2>
              <p className="text-xs text-slate-400">
                Breaking corporate earnings, regulatory filings, CBN/SEC
                updates, and macroeconomic catalysts integrated with trade
                predictions.
              </p>
            </div>
            <div className="text-xs px-3 py-1 rounded-lg bg-amber-950/40 border border-amber-600/40 text-amber-300 font-mono">
              Real-Time Feed: {newsFeed.length} Stories Indexed
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {newsFeed.map((news) => {
              const isBullish = news.sentiment_label === "BULLISH";
              return (
                <div
                  key={news.id}
                  className="bg-[#0b0f19] border border-slate-800/90 rounded-xl p-4 hover:border-slate-700 transition-all shadow-xl flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-sm text-cyan-400 font-mono">
                          {news.symbol}
                        </span>
                        <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-800 text-slate-400">
                          {news.market === "US" ? "🇺🇸 US" : "🇳🇬 NGX"}
                        </span>
                        <span className="text-xs text-slate-500">
                          • {news.source}
                        </span>
                      </div>
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded font-semibold border ${
                          isBullish
                            ? "bg-emerald-950/40 text-emerald-300 border-emerald-600/40"
                            : "bg-slate-800 text-slate-400 border-slate-700"
                        }`}
                      >
                        {news.sentiment_label} (
                        {Math.round(news.sentiment_score * 100)}%)
                      </span>
                    </div>

                    <h3 className="font-bold text-white text-sm leading-snug hover:text-cyan-300 transition-colors">
                      {news.title}
                    </h3>
                    <p className="text-xs text-slate-400 mt-2 line-clamp-2">
                      {news.summary}
                    </p>
                  </div>

                  <div className="flex items-center justify-between mt-4 pt-3 border-t border-slate-800/60 text-xs">
                    <span className="text-slate-500 font-mono">
                      {news.time_ago}
                    </span>
                    <button
                      onClick={() => handleInspectStock(news.symbol, "news")}
                      className="text-cyan-400 hover:text-cyan-300 font-medium flex items-center gap-1"
                    >
                      View AI Prediction Impact →
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* ========================================================= */}
      {/* TAB 4: INSIDER TRADING & FORM 4 */}
      {/* ========================================================= */}
      {activeSubTab === "insiders" && (
        <div className="space-y-4">
          <div className="bg-[#0b0f19] border border-slate-800 rounded-xl p-4 sm:p-5 shadow-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-white flex items-center gap-2">
                <span>🕵️‍♂️</span> Executive Insider Trading & Director Dealings
              </h2>
              <p className="text-xs text-slate-400">
                Track real-time CEO, Chairman, and Board Member open-market
                share purchases and sales (SEC Form 4 & NGX Insider
                Disclosures).
              </p>
            </div>
            <div className="text-xs px-3 py-1 rounded-lg bg-purple-950/40 border border-purple-600/40 text-purple-300 font-mono">
              Executive Conviction Tracker
            </div>
          </div>

          <div className="bg-[#0b0f19] border border-slate-800/90 rounded-xl overflow-hidden shadow-2xl">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-900/80 text-slate-400 uppercase font-semibold text-[11px] tracking-wider">
                    <th className="py-3 px-4">Filing Date</th>
                    <th className="py-3 px-4">Asset</th>
                    <th className="py-3 px-4">Executive / Insider</th>
                    <th className="py-3 px-4">Role / Title</th>
                    <th className="py-3 px-4">Type</th>
                    <th className="py-3 px-4 text-right">Shares</th>
                    <th className="py-3 px-4 text-right">Price</th>
                    <th className="py-3 px-4 text-right">Total Value</th>
                    <th className="py-3 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono">
                  {insidersFeed.map((tx) => {
                    const isBuy =
                      tx.transaction_type.toLowerCase().includes("buy") ||
                      tx.transaction_type.toLowerCase().includes("hold");
                    const currSym = tx.currency === "USD" ? "$" : "₦";
                    return (
                      <tr
                        key={tx.id}
                        className="hover:bg-slate-800/30 transition-colors"
                      >
                        <td className="py-3 px-4 text-slate-400">
                          {tx.filing_date}
                        </td>
                        <td className="py-3 px-4 font-sans font-bold text-white">
                          <span className="text-cyan-400">{tx.symbol}</span>
                          <span className="text-[10px] ml-1.5 px-1 py-0.2 rounded bg-slate-800 text-slate-400">
                            {tx.market === "US" ? "🇺🇸" : "🇳🇬"}
                          </span>
                        </td>
                        <td className="py-3 px-4 font-sans text-slate-200 font-medium">
                          {tx.insider_name}
                        </td>
                        <td className="py-3 px-4 font-sans text-slate-400 text-[11px]">
                          {tx.role}
                        </td>
                        <td className="py-3 px-4 font-sans">
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${
                              isBuy
                                ? "bg-emerald-950/40 text-emerald-300 border-emerald-600/40"
                                : "bg-amber-950/40 text-amber-300 border-amber-600/40"
                            }`}
                          >
                            {tx.transaction_type}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-right text-slate-300">
                          {tx.shares.toLocaleString()}
                        </td>
                        <td className="py-3 px-4 text-right text-slate-300">
                          {currSym}
                          {tx.price.toFixed(2)}
                        </td>
                        <td className="py-3 px-4 text-right font-bold text-white">
                          {currSym}
                          {tx.total_value.toLocaleString(undefined, {
                            minimumFractionDigits: 0,
                          })}
                        </td>
                        <td className="py-3 px-4 text-right font-sans">
                          <button
                            onClick={() =>
                              handleInspectStock(tx.symbol, "insider")
                            }
                            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-cyan-300 text-xs transition-colors"
                          >
                            Inspect
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ========================================================= */}
      {/* MODAL: ADD / UPDATE POSITION WITH LIVE AUTOCOMPLETE & DYNAMIC MATH */}
      {/* ========================================================= */}
      {showAddPositionModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fadeIn">
          <div className="bg-[#0f172a] border border-slate-700 rounded-2xl w-full max-w-xl p-6 shadow-2xl relative text-white">
            <button
              onClick={() => setShowAddPositionModal(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-white transition-colors"
            >
              <svg
                className="w-5 h-5"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            </button>

            <h3 className="text-xl font-bold mb-1 flex items-center gap-2 text-white">
              <span>💼</span> Add or Average Position
            </h3>
            <p className="text-xs text-slate-400 mb-5">
              Search any NGX or US stock with instant autocomplete. Live price,
              total valuation, and gain/loss calculate automatically.
            </p>

            <form onSubmit={handleSavePosition} className="space-y-4">
              <div className="relative">
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Search & Autocomplete Stock (NGX & US Universe)
                </label>
                <div className="relative">
                  <input
                    type="text"
                    value={stockSearchInput}
                    onChange={(e) => setStockSearchInput(e.target.value)}
                    placeholder="Type symbol or company name (e.g., GTCO, DANGCEM, NVDA, AAPL)..."
                    className="w-full px-3.5 py-2.5 rounded-lg bg-slate-900 border border-cyan-500/50 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-cyan-400 shadow-inner"
                  />
                  {isSearchingStock && (
                    <span className="absolute right-3 top-3 text-xs text-cyan-400 animate-spin">
                      ⟳
                    </span>
                  )}
                </div>

                {autocompleteResults.length > 0 && (
                  <div className="mt-1.5 max-h-48 overflow-y-auto rounded-lg bg-slate-900/95 border border-slate-700 divide-y divide-slate-800 text-xs shadow-2xl">
                    {autocompleteResults.map((item) => (
                      <div
                        key={item.symbol}
                        onClick={() => handleSelectAutocompleteStock(item)}
                        className="p-2.5 hover:bg-cyan-950/40 hover:border-l-4 hover:border-cyan-400 cursor-pointer flex items-center justify-between transition-colors"
                      >
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-cyan-300 text-sm font-mono">
                            {item.symbol}
                          </span>
                          <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-800 text-slate-400">
                            {item.market === "US" ? "🇺🇸 US" : "🇳🇬 NGX"}
                          </span>
                          <span className="text-slate-300 truncate max-w-[200px]">
                            {item.name}
                          </span>
                        </div>
                        <div className="text-right font-mono font-semibold text-white">
                          {item.currency === "USD" ? "$" : "₦"}
                          {item.price.toFixed(2)}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="p-3 rounded-lg bg-slate-900/70 border border-slate-800 flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-slate-400 uppercase font-semibold">
                      Active Selection:
                    </span>
                    <span className="font-bold text-base text-cyan-400 font-mono">
                      {formSymbol}
                    </span>
                    <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-800 text-slate-400">
                      {formMarket === "US"
                        ? "🇺🇸 US Equities"
                        : "🇳🇬 NGX Equities"}
                    </span>
                  </div>
                  <div className="text-xs text-slate-300 mt-0.5">
                    {formName}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-[10px] text-slate-400">
                    Live Market Price
                  </div>
                  <div className="text-base font-bold text-emerald-400 font-mono">
                    {formCurrency === "USD" ? "$" : "₦"}
                    {formLivePrice.toFixed(2)}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Number of Units (Shares)
                  </label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    required
                    value={formShares}
                    onChange={(e) => setFormShares(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-sm text-white focus:outline-none focus:border-cyan-500 font-mono"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="block text-xs font-semibold text-slate-300">
                      Avg Buy Price ({formCurrency === "USD" ? "$" : "₦"})
                    </label>
                    <button
                      type="button"
                      onClick={() => setFormBuyPrice(String(formLivePrice))}
                      className="text-[10px] text-cyan-400 hover:underline"
                    >
                      Use Live Price
                    </button>
                  </div>
                  <input
                    type="number"
                    min="0.01"
                    step="any"
                    required
                    value={formBuyPrice}
                    onChange={(e) => setFormBuyPrice(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-sm text-white focus:outline-none focus:border-cyan-500 font-mono"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Target Portfolio Weight (%)
                </label>
                <input
                  type="number"
                  min="1"
                  max="100"
                  step="1"
                  value={formTargetWeight}
                  onChange={(e) => setFormTargetWeight(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-sm text-white focus:outline-none focus:border-cyan-500 font-mono"
                />
              </div>

              {/* REAL-TIME DYNAMIC MATH SUMMARY BOX */}
              <div className="p-3.5 rounded-xl bg-slate-900/90 border border-slate-700 space-y-2 text-xs font-mono">
                <div className="text-[11px] text-slate-400 font-sans uppercase font-bold flex items-center justify-between">
                  <span>⚡ Instant Position Math</span>
                  <span
                    className={
                      modalCalculations.pnl >= 0
                        ? "text-emerald-400"
                        : "text-rose-400"
                    }
                  >
                    {modalCalculations.pnl >= 0 ? "▲ Profit" : "▼ Loss"}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-2 pt-1 border-t border-slate-800">
                  <div>
                    <span className="text-slate-400 block text-[10px]">
                      Total Cost Basis:
                    </span>
                    <span className="text-white font-semibold">
                      {modalCalculations.currSym}
                      {modalCalculations.costBasis.toLocaleString(undefined, {
                        minimumFractionDigits: 2,
                      })}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[10px]">
                      Current Market Value:
                    </span>
                    <span className="text-white font-semibold">
                      {modalCalculations.currSym}
                      {modalCalculations.currentValue.toLocaleString(
                        undefined,
                        { minimumFractionDigits: 2 },
                      )}
                    </span>
                  </div>
                </div>

                <div className="p-2 rounded bg-slate-950 flex items-center justify-between border border-slate-800">
                  <span className="text-slate-300 font-sans">
                    Net Gain / Loss:
                  </span>
                  <div className="text-right">
                    <span
                      className={`font-bold ${modalCalculations.pnl >= 0 ? "text-emerald-400" : "text-rose-400"}`}
                    >
                      {modalCalculations.pnl >= 0 ? "+" : ""}
                      {modalCalculations.currSym}
                      {modalCalculations.pnl.toLocaleString(undefined, {
                        minimumFractionDigits: 2,
                      })}
                    </span>
                    <span
                      className={`ml-2 text-[11px] ${modalCalculations.pnl >= 0 ? "text-emerald-400" : "text-rose-400"}`}
                    >
                      ({modalCalculations.pnl >= 0 ? "+" : ""}
                      {modalCalculations.pnlPct.toFixed(2)}%)
                    </span>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAddPositionModal(false)}
                  className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold shadow-lg shadow-emerald-900/30 transition-all"
                >
                  Save to Portfolio
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ========================================================= */}
      {/* MODAL: CASH BALANCE UPDATE */}
      {/* ========================================================= */}
      {showCashModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fadeIn">
          <div className="bg-[#0f172a] border border-slate-700 rounded-2xl w-full max-w-sm p-6 shadow-2xl relative text-white">
            <button
              onClick={() => setShowCashModal(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-white transition-colors"
            >
              ✕
            </button>
            <h3 className="text-lg font-bold mb-1">Adjust Cash Reserve</h3>
            <p className="text-xs text-slate-400 mb-4">
              Enter your liquid unallocated cash balance (in Naira ₦) available
              for stock purchases.
            </p>
            <form onSubmit={handleUpdateCash} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Cash Balance (₦)
                </label>
                <input
                  type="number"
                  step="any"
                  min="0"
                  value={cashInput}
                  onChange={(e) => setCashInput(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-sm text-white font-mono focus:outline-none focus:border-cyan-500"
                  required
                />
              </div>
              <div className="flex items-center justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCashModal(false)}
                  className="px-3 py-1.5 rounded-lg bg-slate-800 text-slate-300 text-xs"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
                >
                  Update Cash
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* UNIFIED MODAL: FINANCIAL REPORTS, SIMPLY WALL ST SNOWFLAKE & TRADE TIMING */}
      {/* ========================================================================= */}
      {(selectedStockAnalysis || selectedStockFinancials) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-md animate-fadeIn">
          <div className="bg-[#0b0f19] border border-slate-700 rounded-2xl w-full max-w-4xl max-h-[92vh] overflow-y-auto p-6 shadow-2xl relative text-white">
            <button
              onClick={() => {
                setSelectedStockAnalysis(null);
                setSelectedStockFinancials(null);
              }}
              className="absolute top-5 right-5 text-slate-400 hover:text-white transition-colors p-1"
            >
              <svg
                className="w-5 h-5"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M6 18L18 6M6 6l12 12"
                />
              </svg>
            </button>

            {/* Header */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-800">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-2xl font-bold font-mono text-cyan-400">
                    {selectedStockAnalysis?.symbol ||
                      selectedStockFinancials?.symbol}
                  </h2>
                  <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                    {(selectedStockAnalysis?.market ||
                      selectedStockFinancials?.market) === "US"
                      ? "🇺🇸 NYSE/NASDAQ"
                      : "🇳🇬 NGX Lagos"}
                  </span>
                  <span className="text-xs px-2 py-0.5 rounded bg-purple-900/40 text-purple-300 border border-purple-700/40">
                    {selectedStockAnalysis?.valuation_status ||
                      "Institutional Coverage"}
                  </span>
                </div>
                <div className="text-xs text-slate-400 mt-0.5">
                  {selectedStockAnalysis?.name || selectedStockFinancials?.name}{" "}
                  • {selectedStockFinancials?.sector || "Equities"}
                </div>
              </div>

              <div className="text-right">
                <div className="text-xs text-slate-400">
                  Current Market Price
                </div>
                <div className="text-2xl font-bold font-mono text-white">
                  {(selectedStockAnalysis?.currency ||
                    selectedStockFinancials?.currency) === "USD"
                    ? "$"
                    : "₦"}
                  {(
                    selectedStockAnalysis?.current_price ||
                    selectedStockFinancials?.current_price ||
                    0
                  ).toFixed(2)}
                </div>
              </div>
            </div>

            {/* Sub-Navigation */}
            <div className="flex flex-wrap items-center gap-2 my-4 border-b border-slate-800 pb-2 text-xs">
              <button
                onClick={() => setAnalysisModalTab("timing")}
                className={`px-3 py-1.5 rounded-lg transition-colors font-semibold ${
                  analysisModalTab === "timing"
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-white"
                }`}
              >
                ⚡ Trade Timing & Plan
              </button>
              <button
                onClick={() => setAnalysisModalTab("financials")}
                className={`px-3 py-1.5 rounded-lg transition-colors font-semibold flex items-center gap-1.5 ${
                  analysisModalTab === "financials"
                    ? "bg-blue-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-white"
                }`}
              >
                <span>📊</span> Financial Reports & AI Audit
              </button>
              <button
                onClick={() => setAnalysisModalTab("snowflake")}
                className={`px-3 py-1.5 rounded-lg transition-colors font-semibold flex items-center gap-1.5 ${
                  analysisModalTab === "snowflake"
                    ? "bg-indigo-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-white"
                }`}
              >
                <span>❄️</span> Simply Wall St 5-Pillars
              </button>
              <button
                onClick={() => setAnalysisModalTab("news")}
                className={`px-3 py-1.5 rounded-lg transition-colors font-semibold flex items-center gap-1 ${
                  analysisModalTab === "news"
                    ? "bg-amber-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-white"
                }`}
              >
                News Sentiment & Impact
              </button>
              <button
                onClick={() => setAnalysisModalTab("insider")}
                className={`px-3 py-1.5 rounded-lg transition-colors font-semibold flex items-center gap-1 ${
                  analysisModalTab === "insider"
                    ? "bg-purple-600 text-white"
                    : "bg-slate-900 text-slate-400 hover:text-white"
                }`}
              >
                Insider Flow
              </button>
            </div>

            {/* SUB-TAB 1: TIMING & EXECUTION PLAN */}
            {analysisModalTab === "timing" && selectedStockAnalysis && (
              <div className="space-y-4">
                <div className="p-4 rounded-xl bg-gradient-to-r from-emerald-950/40 to-cyan-950/40 border border-emerald-500/40 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <div className="text-[11px] text-emerald-400 uppercase tracking-wider font-semibold">
                      AI Execution Signal
                    </div>
                    <div className="text-xl font-bold text-white mt-0.5">
                      {selectedStockAnalysis.signal}
                    </div>
                    <div className="text-xs text-slate-300 mt-1">
                      {selectedStockAnalysis.prediction_explanation}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-[10px] text-slate-400 uppercase">
                      AI Conviction Score
                    </div>
                    <div className="text-2xl font-bold font-mono text-emerald-400">
                      {selectedStockAnalysis.confidence_score}%
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="p-3 rounded-lg bg-slate-900/70 border border-slate-800">
                    <span className="text-slate-400 block">RSI (14-Day)</span>
                    <span
                      className={`text-base font-bold font-mono ${selectedStockAnalysis.rsi < 35 ? "text-emerald-400" : selectedStockAnalysis.rsi > 70 ? "text-rose-400" : "text-white"}`}
                    >
                      {selectedStockAnalysis.rsi}
                    </span>
                    <span className="text-[10px] text-slate-500 block">
                      {selectedStockAnalysis.rsi < 35
                        ? "Oversold Value"
                        : selectedStockAnalysis.rsi > 70
                          ? "Overbought"
                          : "Neutral Bull"}
                    </span>
                  </div>

                  <div className="p-3 rounded-lg bg-slate-900/70 border border-slate-800">
                    <span className="text-slate-400 block">
                      Trend Classification
                    </span>
                    <span className="text-sm font-bold text-cyan-300 truncate block">
                      {selectedStockAnalysis.trend}
                    </span>
                    <span className="text-[10px] text-slate-500 block">
                      EMA 20 & 50 Aligned
                    </span>
                  </div>

                  <div className="p-3 rounded-lg bg-slate-900/70 border border-slate-800">
                    <span className="text-slate-400 block">Support Floor</span>
                    <span className="text-base font-bold font-mono text-white">
                      {selectedStockAnalysis.currency === "USD" ? "$" : "₦"}
                      {selectedStockAnalysis.support_level}
                    </span>
                    <span className="text-[10px] text-slate-500 block">
                      Value Accumulation
                    </span>
                  </div>

                  <div className="p-3 rounded-lg bg-slate-900/70 border border-slate-800">
                    <span className="text-slate-400 block">
                      Resistance Ceiling
                    </span>
                    <span className="text-base font-bold font-mono text-white">
                      {selectedStockAnalysis.currency === "USD" ? "$" : "₦"}
                      {selectedStockAnalysis.resistance_level}
                    </span>
                    <span className="text-[10px] text-slate-500 block">
                      Take Profit Area
                    </span>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-slate-900/70 border border-slate-800">
                  <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider mb-3">
                    Concrete Trade Blueprint
                  </h4>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 font-mono text-xs">
                    <div>
                      <span className="text-slate-400 text-[10px] block">
                        Entry Value Zone
                      </span>
                      <span className="font-bold text-cyan-400 text-sm">
                        {selectedStockAnalysis.entry_zone}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px] block">
                        Stop Loss Level
                      </span>
                      <span className="font-bold text-rose-400 text-sm">
                        {selectedStockAnalysis.currency === "USD" ? "$" : "₦"}
                        {selectedStockAnalysis.stop_loss}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px] block">
                        Take Profit Target
                      </span>
                      <span className="font-bold text-emerald-400 text-sm">
                        {selectedStockAnalysis.currency === "USD" ? "$" : "₦"}
                        {selectedStockAnalysis.take_profit}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px] block">
                        Risk : Reward
                      </span>
                      <span className="font-bold text-purple-400 text-sm">
                        {selectedStockAnalysis.expected_rr}:1 R:R
                      </span>
                    </div>
                  </div>
                  <div className="mt-3 pt-3 border-t border-slate-800 text-xs text-slate-300 leading-relaxed font-sans">
                    {selectedStockAnalysis.timing_narrative}
                  </div>
                </div>
              </div>
            )}

            {/* SUB-TAB 2: QUARTERLY FINANCIAL REPORTS & AI COMPARATIVE AUDIT */}
            {analysisModalTab === "financials" && selectedStockFinancials && (
              <div className="space-y-5">
                {/* Visual Bar Chart: 8-Quarter Revenue & Net Income (StockAnalysis style) */}
                <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
                  <div className="flex items-center justify-between mb-3">
                    <div>
                      <h4 className="text-xs font-bold text-white uppercase tracking-wider">
                        Quarterly Revenue & Net Income Trajectory (Last 8
                        Quarters)
                      </h4>
                      <p className="text-[11px] text-slate-400">
                        Top-line sales vs bottom-line profit after tax (PAT) in{" "}
                        {selectedStockFinancials.currency}.
                      </p>
                    </div>
                    <div className="flex items-center gap-3 text-[11px] font-mono">
                      <span className="flex items-center gap-1.5 text-blue-400">
                        <span className="w-3 h-3 rounded bg-blue-500" /> Revenue
                      </span>
                      <span className="flex items-center gap-1.5 text-emerald-400">
                        <span className="w-3 h-3 rounded bg-emerald-500" /> Net
                        Profit
                      </span>
                    </div>
                  </div>

                  {/* Responsive SVG Bar Chart */}
                  <div className="h-44 w-full flex items-end justify-between gap-2 pt-4 px-2 border-b border-slate-800">
                    {selectedStockFinancials.quarterly_reports
                      .slice(0, 8)
                      .reverse()
                      .map((q) => {
                        const maxRev =
                          Math.max(
                            ...selectedStockFinancials.quarterly_reports.map(
                              (r) => r.revenue,
                            ),
                          ) || 1;
                        const revHeightPct = Math.max(
                          12,
                          Math.round((q.revenue / maxRev) * 100),
                        );
                        const netHeightPct = Math.max(
                          6,
                          Math.round((q.net_income / maxRev) * 100),
                        );

                        return (
                          <div
                            key={q.period}
                            className="flex-1 flex flex-col items-center h-full justify-end group relative"
                          >
                            {/* Tooltip */}
                            <div className="absolute -top-12 bg-slate-950 border border-slate-700 p-1.5 rounded text-[10px] whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity z-10 shadow-lg pointer-events-none">
                              <div className="font-bold text-white">
                                {q.period}
                              </div>
                              <div className="text-blue-300">
                                Rev: {selectedStockFinancials.currency}{" "}
                                {q.revenue.toLocaleString()}
                              </div>
                              <div className="text-emerald-300">
                                PAT: {selectedStockFinancials.currency}{" "}
                                {q.net_income.toLocaleString()} (
                                {q.net_margin_pct}%)
                              </div>
                            </div>

                            <div className="w-full flex items-end justify-center gap-1 h-32">
                              {/* Revenue Bar */}
                              <div
                                style={{ height: `${revHeightPct}%` }}
                                className="w-1/2 rounded-t bg-gradient-to-t from-blue-700 to-cyan-400 transition-all hover:brightness-125"
                              />
                              {/* Net Income Bar */}
                              <div
                                style={{ height: `${netHeightPct}%` }}
                                className="w-1/2 rounded-t bg-gradient-to-t from-emerald-700 to-emerald-400 transition-all hover:brightness-125"
                              />
                            </div>
                            <span className="text-[10px] text-slate-400 font-mono mt-2 truncate w-full text-center">
                              {q.period.split(" ")[0]} &apos;
                              {q.period.split(" ")[1]?.slice(2)}
                            </span>
                          </div>
                        );
                      })}
                  </div>
                </div>

                {/* AI Financial Auditor Explainer */}
                <div className="p-4 rounded-xl bg-gradient-to-r from-blue-950/30 via-slate-900 to-indigo-950/30 border border-blue-500/40">
                  <div className="flex items-center gap-2 mb-2 text-cyan-400 font-bold text-xs uppercase tracking-wider">
                    <span>🤖</span> AI Financial Statement Auditor Report
                  </div>
                  <div className="text-xs text-slate-200 leading-relaxed whitespace-pre-line font-sans">
                    {selectedStockFinancials.ai_financial_audit}
                  </div>
                </div>

                {/* Multi-Year YoY Comparative Table */}
                <div className="rounded-xl border border-slate-800 overflow-hidden shadow-lg">
                  <div className="p-3 bg-slate-900/90 text-xs font-bold text-white flex items-center justify-between border-b border-slate-800">
                    <span>
                      Quarter-over-Quarter & Year-over-Year Comparative
                      Statement
                    </span>
                    <span className="text-[11px] text-slate-400 font-normal">
                      Currency: {selectedStockFinancials.currency}
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs font-mono">
                      <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                        <tr>
                          <th className="py-2.5 px-3">Quarter</th>
                          <th className="py-2.5 px-3 text-right">Revenue</th>
                          <th className="py-2.5 px-3 text-right">YoY Growth</th>
                          <th className="py-2.5 px-3 text-right">
                            Operating Inc
                          </th>
                          <th className="py-2.5 px-3 text-right">
                            Net Income (PAT)
                          </th>
                          <th className="py-2.5 px-3 text-right">Net Margin</th>
                          <th className="py-2.5 px-3 text-right">EPS</th>
                          <th className="py-2.5 px-3 text-right">D/E Ratio</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/80">
                        {selectedStockFinancials.quarterly_reports.map((r) => {
                          const isGrowth = r.revenue_yoy_growth_pct >= 0;
                          return (
                            <tr
                              key={r.period}
                              className="hover:bg-slate-800/40 transition-colors"
                            >
                              <td className="py-2.5 px-3 font-bold text-white">
                                {r.period}
                              </td>
                              <td className="py-2.5 px-3 text-right text-slate-300">
                                {r.revenue.toLocaleString(undefined, {
                                  minimumFractionDigits: 0,
                                })}
                              </td>
                              <td
                                className={`py-2.5 px-3 text-right font-bold ${isGrowth ? "text-emerald-400" : "text-rose-400"}`}
                              >
                                {isGrowth ? "+" : ""}
                                {r.revenue_yoy_growth_pct}%
                              </td>
                              <td className="py-2.5 px-3 text-right text-slate-300">
                                {r.operating_income.toLocaleString(undefined, {
                                  minimumFractionDigits: 0,
                                })}
                              </td>
                              <td className="py-2.5 px-3 text-right font-bold text-white">
                                {r.net_income.toLocaleString(undefined, {
                                  minimumFractionDigits: 0,
                                })}
                              </td>
                              <td className="py-2.5 px-3 text-right text-purple-300">
                                {r.net_margin_pct}%
                              </td>
                              <td className="py-2.5 px-3 text-right text-cyan-300">
                                {r.eps}
                              </td>
                              <td className="py-2.5 px-3 text-right text-slate-400">
                                {r.debt_to_equity}%
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* SUB-TAB 3: SIMPLY WALL ST 5-PILLAR SNOWFLAKE */}
            {analysisModalTab === "snowflake" && selectedStockFinancials && (
              <div className="space-y-4">
                <div className="p-4 rounded-xl bg-gradient-to-r from-indigo-950/40 via-slate-900 to-purple-950/40 border border-indigo-500/40 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <div className="text-[11px] text-indigo-400 uppercase tracking-wider font-semibold">
                      Simply Wall St 5-Pillar Snowflake Rating
                    </div>
                    <div className="text-xl font-bold text-white mt-0.5">
                      {selectedStockFinancials.snowflake.overall_rating}
                    </div>
                    <p className="text-xs text-slate-300 mt-1">
                      Comprehensive score evaluated across Valuation, Future
                      Growth, Past Performance, Financial Health & Dividends.
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="text-[10px] text-slate-400 uppercase">
                      Total Snowflake Score
                    </div>
                    <div className="text-2xl font-bold font-mono text-indigo-400">
                      {selectedStockFinancials.snowflake.total_score} / 30
                    </div>
                  </div>
                </div>

                {/* DCF Fair Value Discount Card (Simply Wall St Style) */}
                <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div>
                    <span className="text-xs text-slate-400 uppercase font-semibold">
                      DCF Intrinsic Fair Value vs Current Price
                    </span>
                    <div className="flex items-center gap-3 mt-1 font-mono">
                      <div>
                        <span className="text-[10px] text-slate-500 block">
                          Estimated Fair Value
                        </span>
                        <span className="text-lg font-bold text-emerald-400">
                          {selectedStockFinancials.currency}{" "}
                          {selectedStockFinancials.snowflake.dcf_fair_value.toFixed(
                            2,
                          )}
                        </span>
                      </div>
                      <span className="text-slate-600 font-bold">vs</span>
                      <div>
                        <span className="text-[10px] text-slate-500 block">
                          Current Trading Price
                        </span>
                        <span className="text-lg font-bold text-white">
                          {selectedStockFinancials.currency}{" "}
                          {selectedStockFinancials.snowflake.current_price.toFixed(
                            2,
                          )}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="text-right">
                    <span
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold border ${
                        selectedStockFinancials.snowflake.undervalued_pct >= 0
                          ? "bg-emerald-950/60 text-emerald-300 border-emerald-600/50"
                          : "bg-rose-950/60 text-rose-300 border-rose-600/50"
                      }`}
                    >
                      {selectedStockFinancials.snowflake.undervalued_pct >= 0
                        ? "▲ Undervalued by "
                        : "▼ Overvalued by "}
                      {Math.abs(
                        selectedStockFinancials.snowflake.undervalued_pct,
                      )}
                      %
                    </span>
                  </div>
                </div>

                {/* 5 Pillar Score Grid */}
                <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs font-mono">
                  <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800">
                    <span className="text-slate-400 font-sans block text-[11px]">
                      1. Valuation
                    </span>
                    <span className="text-xl font-bold text-cyan-400 mt-1 block">
                      {selectedStockFinancials.snowflake.valuation} / 6
                    </span>
                    <span className="text-[10px] text-slate-500 font-sans">
                      P/E {selectedStockFinancials.pe_ratio}x vs peers
                    </span>
                  </div>

                  <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800">
                    <span className="text-slate-400 font-sans block text-[11px]">
                      2. Future Growth
                    </span>
                    <span className="text-xl font-bold text-emerald-400 mt-1 block">
                      {selectedStockFinancials.snowflake.future_growth} / 6
                    </span>
                    <span className="text-[10px] text-slate-500 font-sans">
                      Forward Earnings Expansion
                    </span>
                  </div>

                  <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800">
                    <span className="text-slate-400 font-sans block text-[11px]">
                      3. Past Performance
                    </span>
                    <span className="text-xl font-bold text-blue-400 mt-1 block">
                      {selectedStockFinancials.snowflake.past_performance} / 6
                    </span>
                    <span className="text-[10px] text-slate-500 font-sans">
                      Multi-Year PAT Track Record
                    </span>
                  </div>

                  <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800">
                    <span className="text-slate-400 font-sans block text-[11px]">
                      4. Financial Health
                    </span>
                    <span className="text-xl font-bold text-purple-400 mt-1 block">
                      {selectedStockFinancials.snowflake.financial_health} / 6
                    </span>
                    <span className="text-[10px] text-slate-500 font-sans">
                      Debt-to-Equity & Cash
                    </span>
                  </div>

                  <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800">
                    <span className="text-slate-400 font-sans block text-[11px]">
                      5. Dividend Yield
                    </span>
                    <span className="text-xl font-bold text-amber-400 mt-1 block">
                      {selectedStockFinancials.snowflake.dividend} / 6
                    </span>
                    <span className="text-[10px] text-slate-500 font-sans">
                      {selectedStockFinancials.dividend_yield}% annual payout
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* SUB-TAB 4: NEWS SENTIMENT & CATALYSTS */}
            {analysisModalTab === "news" && selectedStockAnalysis && (
              <div className="space-y-4">
                <div className="p-4 rounded-xl bg-amber-950/20 border border-amber-600/40 flex items-center justify-between">
                  <div>
                    <span className="text-xs text-amber-400 uppercase font-semibold">
                      News Sentiment Rating
                    </span>
                    <div className="text-lg font-bold text-white mt-0.5">
                      {selectedStockAnalysis.news_sentiment_label || "BULLISH"}
                    </div>
                    <p className="text-xs text-slate-300 mt-1">
                      {selectedStockAnalysis.news_catalyst ||
                        "Positive macroeconomic and earnings catalysts."}
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="text-[10px] text-slate-400 uppercase">
                      Sentiment Score
                    </span>
                    <div className="text-2xl font-bold font-mono text-amber-400">
                      {Math.round(
                        (selectedStockAnalysis.news_sentiment_score || 0.75) *
                          100,
                      )}
                      %
                    </div>
                  </div>
                </div>

                <div className="space-y-2.5">
                  <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider">
                    Recent Press & Regulatory Disclosures
                  </h4>
                  {selectedStockAnalysis.recent_news &&
                  selectedStockAnalysis.recent_news.length > 0 ? (
                    selectedStockAnalysis.recent_news.map((item) => (
                      <div
                        key={item.id}
                        className="p-3 rounded-lg bg-slate-900 border border-slate-800 text-xs"
                      >
                        <div className="flex items-center justify-between mb-1">
                          <span className="font-semibold text-cyan-300">
                            {item.source}
                          </span>
                          <span className="text-slate-500 font-mono">
                            {item.time_ago}
                          </span>
                        </div>
                        <h5 className="font-bold text-white mb-1">
                          {item.title}
                        </h5>
                        <p className="text-slate-400">{item.summary}</p>
                      </div>
                    ))
                  ) : (
                    <div className="p-4 rounded-lg bg-slate-900 text-center text-slate-500 text-xs">
                      No negative news alerts recorded for{" "}
                      {selectedStockAnalysis.symbol}.
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* SUB-TAB 5: INSIDER TRADING ACTIVITY */}
            {analysisModalTab === "insider" && selectedStockAnalysis && (
              <div className="space-y-4">
                <div className="p-4 rounded-xl bg-purple-950/20 border border-purple-600/40 flex items-center justify-between">
                  <div>
                    <span className="text-xs text-purple-400 uppercase font-semibold">
                      Executive Flow Sentiment
                    </span>
                    <div className="text-lg font-bold text-white mt-0.5">
                      {selectedStockAnalysis.insider_details
                        ?.insider_sentiment ||
                        "NET ACCUMULATION (High Confidence)"}
                    </div>
                    <p className="text-xs text-slate-300 mt-1">
                      Tracking corporate officer Form 4 and director block
                      transactions.
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="text-[10px] text-slate-400 uppercase">
                      Total Buy Value
                    </span>
                    <div className="text-xl font-bold font-mono text-emerald-400">
                      {selectedStockAnalysis.currency === "USD" ? "$" : "₦"}
                      {(
                        selectedStockAnalysis.insider_details
                          ?.total_buy_value || 0
                      ).toLocaleString()}
                    </div>
                  </div>
                </div>

                <div className="overflow-x-auto rounded-lg border border-slate-800">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase font-semibold">
                      <tr>
                        <th className="py-2.5 px-3">Date</th>
                        <th className="py-2.5 px-3">Executive</th>
                        <th className="py-2.5 px-3">Type</th>
                        <th className="py-2.5 px-3 text-right">Shares</th>
                        <th className="py-2.5 px-3 text-right">Value</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800">
                      {selectedStockAnalysis.insider_details?.transactions?.map(
                        (t) => (
                          <tr key={t.id} className="hover:bg-slate-800/40">
                            <td className="py-2 px-3 text-slate-400">
                              {t.filing_date}
                            </td>
                            <td className="py-2 px-3 font-sans text-white">
                              {t.insider_name} ({t.role})
                            </td>
                            <td className="py-2 px-3 text-emerald-400 font-bold">
                              {t.transaction_type}
                            </td>
                            <td className="py-2 px-3 text-right text-slate-300">
                              {t.shares.toLocaleString()}
                            </td>
                            <td className="py-2 px-3 text-right text-white">
                              {selectedStockAnalysis.currency === "USD"
                                ? "$"
                                : "₦"}
                              {t.total_value.toLocaleString()}
                            </td>
                          </tr>
                        ),
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Time Machine Modal Replay Trigger */}
      {showTimeMachineForSymbol && (
        <TimeMachineModal
          symbol={showTimeMachineForSymbol.symbol}
          initialPrice={showTimeMachineForSymbol.price}
          onClose={() => setShowTimeMachineForSymbol(null)}
        />
      )}
    </div>
  );
}
