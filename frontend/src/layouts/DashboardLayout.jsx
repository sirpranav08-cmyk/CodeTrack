import React from 'react';
import { Code2, FileSpreadsheet, Target, Users } from 'lucide-react';

const TABS = [
  { id: 'profiles', label: 'User Profiles', icon: Users },
  { id: 'export', label: 'Export to Excel', icon: FileSpreadsheet },
  { id: 'targets', label: 'View Targets', icon: Target },
];

export default function DashboardLayout({ activeTab, onTabChange, children }) {
  return (
    <div className="min-h-screen bg-[#17172B] text-[#F5F5F5] flex flex-col">
      {/* Top Header */}
      <header className="border-b border-[#2A355B] bg-[#1B2545]/90 backdrop-blur sticky top-0 z-30">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[#244D85] border border-[#3677C8]/50 flex items-center justify-center shadow-lg shadow-[#244D85]/30">
              <Code2 className="w-5 h-5 text-white" />
            </div>
            <div>
              <h1 className="text-lg sm:text-xl font-bold tracking-tight text-[#F5F5F5]">
                CodeTrack — Competitive Programming Progress Tracker
              </h1>
              <p className="text-xs sm:text-sm text-[#A5AEC4]">
                Track AtCoder &amp; Codeforces performance, difficulty targets, and analytics
              </p>
            </div>
          </div>

          {/* Main Navigation Tabs */}
          <nav className="flex items-center gap-2 bg-[#17172B] p-1.5 rounded-xl border border-[#2A355B]">
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => onTabChange(tab.id)}
                  className={`flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-[#3677C8] text-white shadow-md shadow-[#3677C8]/25'
                      : 'text-[#A5AEC4] hover:text-[#F5F5F5] hover:bg-[#1B2545]'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-6">
        {children}
      </main>

      {/* Footer */}
      <footer className="border-t border-[#2A355B] bg-[#1B2545]/50 py-3 px-4 sm:px-6 text-center text-xs text-[#A5AEC4]">
        CodeTrack • AtCoder &amp; Codeforces Combined Progress Tracking System
      </footer>
    </div>
  );
}
