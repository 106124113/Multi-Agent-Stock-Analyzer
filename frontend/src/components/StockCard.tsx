import React from 'react';
import { ArrowUpRight, Building2, Star } from 'lucide-react';
import type { StockSummary } from '../types';

interface StockCardProps {
  stock: StockSummary;
  onSelect: (symbol: string, exchange: string) => void;
  isWatchlisted?: boolean;
  onToggleWatchlist?: (stock: StockSummary, e: React.MouseEvent) => void;
}

export const StockCard: React.FC<StockCardProps> = ({
  stock,
  onSelect,
  isWatchlisted = false,
  onToggleWatchlist
}) => {
  const monogram = stock.symbol.slice(0, 2).toUpperCase();

  return (
    <div
      onClick={() => onSelect(stock.symbol, stock.exchange)}
      className="cb-card cb-card-hover p-6 rounded-2xl cursor-pointer flex flex-col justify-between group transition-colors duration-150 select-none"
    >
      <div>
        {/* Top Header */}
        <div className="flex items-start justify-between gap-3 mb-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-full bg-[#f7f7f7] dark:bg-white/5 border border-[#dee1e6] dark:border-white/10 flex items-center justify-center font-mono font-medium text-xs text-[#0a0b0d] dark:text-white shrink-0">
              {monogram}
            </div>

            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-mono tabular-nums text-base font-semibold text-[#0a0b0d] dark:text-white group-hover:text-[#0052ff] transition-colors">
                  {stock.symbol}
                </span>
                <span className="text-[11px] font-mono font-medium px-2 py-0.5 rounded-full bg-[#eef0f3] dark:bg-white/10 text-[#5b616e] dark:text-[#a8acb3]">
                  {stock.exchange}
                </span>
                {stock.series && (
                  <span className="text-[11px] font-mono text-[#7c828a]">
                    {stock.series}
                  </span>
                )}
              </div>
              <h3 className="text-sm font-normal text-[#5b616e] dark:text-[#a8acb3] group-hover:text-[#0a0b0d] dark:group-hover:text-white truncate mt-0.5 transition-colors">
                {stock.company_name}
              </h3>
            </div>
          </div>

          <div className="flex items-center gap-1 shrink-0">
            {onToggleWatchlist && (
              <button
                type="button"
                onClick={(e) => onToggleWatchlist(stock, e)}
                title={isWatchlisted ? 'Remove from watchlist' : 'Add to watchlist'}
                className={`w-8 h-8 rounded-full flex items-center justify-center transition-colors cursor-pointer ${
                  isWatchlisted
                    ? 'text-[#f4b000] bg-[#f4b000]/10'
                    : 'text-[#7c828a] hover:text-[#f4b000] hover:bg-black/5 dark:hover:bg-white/10'
                }`}
              >
                <Star className={`w-4 h-4 stroke-[1.5] ${isWatchlisted ? 'fill-[#f4b000]' : ''}`} />
              </button>
            )}
            <div className="w-8 h-8 rounded-full flex items-center justify-center text-[#7c828a] group-hover:text-[#0052ff] transition-colors">
              <ArrowUpRight className="w-4 h-4 stroke-[1.5]" />
            </div>
          </div>
        </div>

        {/* Sector Tag */}
        <div className="mb-4 flex items-center gap-2 text-xs text-[#5b616e] dark:text-[#a8acb3]">
          <Building2 className="w-4 h-4 stroke-[1.5] text-[#7c828a] shrink-0" />
          <span className="truncate">{stock.sector || stock.industry || 'Listed Security'}</span>
        </div>
      </div>

      {/* Bottom Metadata */}
      <div className="pt-3 border-t border-[#dee1e6] dark:border-white/10 flex items-center justify-between text-xs text-[#7c828a]">
        <span className="font-mono tabular-nums text-[11px] text-[#7c828a]">
          {stock.isin || 'Equity Master'}
        </span>

        <span className="text-xs font-medium text-[#0052ff] opacity-0 group-hover:opacity-100 transition-opacity">
          Open Dossier
        </span>
      </div>
    </div>
  );
};
