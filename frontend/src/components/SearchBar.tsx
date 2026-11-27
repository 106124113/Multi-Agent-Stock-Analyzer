import React, { useState } from 'react';
import { Search, X, SlidersHorizontal } from 'lucide-react';

interface SearchBarProps {
  onSearch: (query: string, exchange?: string) => void;
  isLoading?: boolean;
  activeExchange?: string;
}

export const SearchBar: React.FC<SearchBarProps> = ({
  onSearch,
  isLoading,
  activeExchange = '',
}) => {
  const [value, setValue] = useState('');
  const [exchange, setExchange] = useState<string>(activeExchange);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSearch(value, exchange);
  };

  const handleClear = () => {
    setValue('');
    onSearch('', exchange);
  };

  const handleExchangeChange = (newExch: string) => {
    const nextVal = exchange === newExch ? '' : newExch;
    setExchange(nextVal);
    onSearch(value, nextVal);
  };

  return (
    <div className="w-full space-y-4">
      <form onSubmit={handleSubmit} className="w-full relative">
        <div className="relative flex items-center">
          <div className="absolute left-4 pointer-events-none text-[#7c828a]">
            <Search className="w-4 h-4 stroke-[1.5] text-[#7c828a]" />
          </div>
          <input
            type="text"
            value={value}
            onChange={(e) => {
              setValue(e.target.value);
              onSearch(e.target.value, exchange);
            }}
            placeholder="Search symbol, company, or ISIN"
            className="w-full bg-[#f7f7f7] dark:bg-[#16181c] text-[#0a0b0d] dark:text-white placeholder-[#7c828a] pl-11 pr-28 py-3.5 rounded-full border border-[#dee1e6] dark:border-white/10 focus:outline-none focus:border-[#0052ff] focus:ring-2 focus:ring-[#0052ff]/20 transition-colors text-sm sm:text-base font-sans"
          />

          <div className="absolute right-2 flex items-center gap-2">
            {value && (
              <button
                type="button"
                onClick={handleClear}
                className="p-1.5 rounded-full text-[#7c828a] hover:text-[#0a0b0d] dark:hover:text-white hover:bg-black/5 dark:hover:bg-white/10 transition-colors cursor-pointer"
                title="Clear search"
              >
                <X className="w-4 h-4 stroke-[1.5]" />
              </button>
            )}

            <button
              type="submit"
              className="cb-pill-btn-primary px-4 py-2 text-xs font-medium cursor-pointer disabled:opacity-50"
              disabled={isLoading}
            >
              {isLoading ? 'Searching' : 'Search'}
            </button>
          </div>
        </div>
      </form>

      {/* Exchange Filters */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2">
          <span className="text-[#5b616e] dark:text-[#a8acb3] flex items-center gap-2 font-medium mr-1">
            <SlidersHorizontal className="w-4 h-4 stroke-[1.5] text-[#7c828a]" />
            <span>Market</span>
          </span>
          <button
            type="button"
            onClick={() => handleExchangeChange('')}
            className={`px-3.5 py-1.5 rounded-full text-xs transition-colors cursor-pointer ${
              exchange === ''
                ? 'bg-[#0052ff] text-white font-medium'
                : 'bg-[#f7f7f7] dark:bg-white/5 text-[#5b616e] dark:text-[#a8acb3] border border-[#dee1e6] dark:border-white/10 hover:border-[#0052ff] hover:text-[#0a0b0d] dark:hover:text-white'
            }`}
          >
            All Markets
          </button>
          <button
            type="button"
            onClick={() => handleExchangeChange('NSE')}
            className={`px-3.5 py-1.5 rounded-full text-xs transition-colors cursor-pointer ${
              exchange === 'NSE'
                ? 'bg-[#0052ff] text-white font-medium'
                : 'bg-[#f7f7f7] dark:bg-white/5 text-[#5b616e] dark:text-[#a8acb3] border border-[#dee1e6] dark:border-white/10 hover:border-[#0052ff] hover:text-[#0a0b0d] dark:hover:text-white'
            }`}
          >
            NSE
          </button>
          <button
            type="button"
            onClick={() => handleExchangeChange('BSE')}
            className={`px-3.5 py-1.5 rounded-full text-xs transition-colors cursor-pointer ${
              exchange === 'BSE'
                ? 'bg-[#0052ff] text-white font-medium'
                : 'bg-[#f7f7f7] dark:bg-white/5 text-[#5b616e] dark:text-[#a8acb3] border border-[#dee1e6] dark:border-white/10 hover:border-[#0052ff] hover:text-[#0a0b0d] dark:hover:text-white'
            }`}
          >
            BSE
          </button>
        </div>
      </div>
    </div>
  );
};
