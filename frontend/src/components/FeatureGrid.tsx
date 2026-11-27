import React from 'react';
import { Layers, MessageSquareDiff, ShieldCheck } from 'lucide-react';

export const FeatureGrid: React.FC = () => {
  const features = [
    {
      icon: Layers,
      title: 'Financial Evidence',
      description:
        'Deterministic financial ratios, multi-year margin trends, BSE corporate filings, and live price structure analyzed by 7 specialist analysts.'
    },
    {
      icon: MessageSquareDiff,
      title: 'Bull vs. Bear Debate',
      description:
        'Independent analysts build upside and downside cases separately, then stress-test each thesis in a structured rebuttal round.'
    },
    {
      icon: ShieldCheck,
      title: 'Risk-Audited Conviction',
      description:
        'The Risk Analyst stress-tests debt solvency and tail risks so the Portfolio Manager assigns clear conviction and sizing.'
    }
  ];

  return (
    <section className="w-full max-w-5xl mx-auto mb-16">
      <div className="mb-8">
        <h2 className="text-2xl sm:text-4xl font-normal text-[#0a0b0d] dark:text-white tracking-tight font-display">
          13-Point Research Framework
        </h2>
        <p className="mt-2 text-sm sm:text-base text-[#5b616e] dark:text-[#a8acb3] max-w-2xl leading-relaxed">
          EquiAgentic deploys 13 specialized analytical perspectives to stress-test every angle before capital deployment.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {features.map((f, idx) => {
          const Icon = f.icon;
          return (
            <div
              key={idx}
              className="cb-card p-6 rounded-2xl flex flex-col justify-between transition-colors duration-150"
            >
              <div>
                <div className="w-10 h-10 rounded-lg flex items-center justify-center mb-4 text-[#5b616e] dark:text-[#a8acb3] bg-[#f7f7f7] dark:bg-white/5 border border-[#dee1e6] dark:border-white/10">
                  <Icon className="w-4 h-4 stroke-[1.5]" />
                </div>
                <h3 className="text-lg sm:text-xl font-medium text-[#0a0b0d] dark:text-white mb-2 font-display tracking-tight">
                  {f.title}
                </h3>
                <p className="text-sm font-normal text-[#5b616e] dark:text-[#a8acb3] leading-relaxed">
                  {f.description}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
};
