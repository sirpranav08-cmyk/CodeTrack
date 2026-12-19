import React from 'react';
import { AlertCircle, Clock } from 'lucide-react';
import UserSelectionBar from '../components/UserSelectionBar';
import StatsTable from '../components/StatsTable';
import AnalyticsDashboard from '../charts/AnalyticsDashboard';
import { formatTimestamp } from '../utils/constants';

export default function UserProfilesPage({
  students,
  filteredStatsRows,
  searchTerm,
  onSearchChange,
  selectedIds,
  onToggleSelect,
  onSelectAll,
  onDeselectAll,
  onAddStudent,
  onImportSheet,
  onEditStudent,
  onEditStats,
  onDeleteStudent,
  onFetchStats,
  isFetching,
  isLoading,
  generatedAt,
  fetchErrors,
  targetsByStudent,
  overview,
  leaderboard,
  ratingHistory,
  targets,
  platformFilter,
  onPlatformFilterChange,
  currentUserRole,
  pageError,
  onDismissError,
}) {
  const canImport = currentUserRole === 'admin' || currentUserRole === 'teacher';
  const canDelete = currentUserRole === 'admin' || currentUserRole === 'teacher';
  return (
    <div className="space-y-6">
      {pageError && (
        <div className="flex items-center justify-between gap-3 rounded-xl bg-[#EF4444]/10 border border-[#EF4444]/40 px-4 py-3 text-xs text-[#FCA5A5]">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{pageError}</span>
          </div>
          {onDismissError && (
            <button
              type="button"
              onClick={onDismissError}
              className="text-[#FCA5A5] hover:text-white font-medium"
            >
              Dismiss
            </button>
          )}
        </div>
      )}

      <UserSelectionBar
        students={students}
        searchTerm={searchTerm}
        onSearchChange={onSearchChange}
        selectedIds={selectedIds}
        onToggleSelect={onToggleSelect}
        onSelectAll={onSelectAll}
        onDeselectAll={onDeselectAll}
        onAddStudent={onAddStudent}
        onImportSheet={onImportSheet}
        onFetchStats={onFetchStats}
        isFetching={isFetching}
        canImport={canImport}
      />

      {/* Generated Timestamp & Note */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-1">
        <div className="flex items-center gap-2 text-xs text-[#A5AEC4]">
          <Clock className="w-4 h-4 text-[#3677C8]" />
          <span>
            {generatedAt
              ? `Generated on: ${formatTimestamp(generatedAt)}`
              : 'Click "Fetch Stats" to retrieve live AtCoder & Codeforces data'}
          </span>
        </div>
        <p className="text-xs text-[#A5AEC4]">
          Note: &ldquo;N/A&rdquo; indicates the user ID was not found, is unrated, or has not been fetched yet. Cells turn{' '}
          <span className="text-[#22C55E] font-medium">green</span> when target is reached.
        </p>
      </div>

      {/* Individual Fetch Errors Banner */}
      {fetchErrors.length > 0 && (
        <div className="rounded-xl bg-[#EF4444]/10 border border-[#EF4444]/40 p-3.5 space-y-1.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-[#FCA5A5]">
            <AlertCircle className="w-4 h-4" />
            <span>Some platform requests returned errors (remaining students were processed):</span>
          </div>
          <ul className="list-disc list-inside text-xs text-[#FCA5A5]/90 space-y-0.5">
            {fetchErrors.map((err, idx) => (
              <li key={idx}>{err}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Main Statistics Table */}
      <StatsTable
        rows={filteredStatsRows}
        targetsByStudent={targetsByStudent}
        selectedIds={selectedIds}
        onToggleSelect={onToggleSelect}
        onEditStudent={onEditStudent}
        onEditStats={onEditStats}
        onDeleteStudent={onDeleteStudent}
        isLoading={isLoading}
        canDelete={canDelete}
      />

      {/* Analytics Dashboard */}
      <AnalyticsDashboard
        overview={overview}
        leaderboard={leaderboard}
        ratingHistory={ratingHistory}
        statsRows={filteredStatsRows}
        targets={targets}
        platformFilter={platformFilter}
        onPlatformFilterChange={onPlatformFilterChange}
      />
    </div>
  );
}
