import React, { useEffect, useRef, useState } from 'react';
import {
  CheckSquare,
  ChevronDown,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  Square,
  Upload,
  X,
} from 'lucide-react';

export default function UserSelectionBar({
  students,
  searchTerm,
  onSearchChange,
  selectedIds,
  onToggleSelect,
  onSelectAll,
  onDeselectAll,
  onAddStudent,
  onImportSheet,
  onFetchStats,
  isFetching,
  canImport = true,
}) {
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const dropdownRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const selectedStudents = students.filter((s) => selectedIds.includes(s.id));
  const allSelected = students.length > 0 && selectedIds.length === students.length;

  return (
    <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-4 sm:p-5 shadow-lg space-y-4">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F5F5F5]">Select Users to Track</h2>
          <p className="text-xs text-[#A5AEC4]">
            Search, select students, and fetch live AtCoder &amp; Codeforces statistics
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {canImport && (
            <button
              type="button"
              onClick={onImportSheet}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm font-medium bg-[#17172B] hover:bg-[#222F57] text-[#F5F5F5] border border-[#2A355B] transition"
            >
              <Upload className="w-4 h-4 text-[#7DD3FC]" />
              <span>Import Sheet</span>
            </button>
          )}

          <button
            type="button"
            onClick={onAddStudent}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm font-medium bg-[#244D85] hover:bg-[#2c5c9e] text-white border border-[#3677C8]/40 transition"
          >
            <Plus className="w-4 h-4" />
            <span>Add Student</span>
          </button>

          <button
            type="button"
            onClick={() => onFetchStats(true)}
            disabled={isFetching || selectedIds.length === 0}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold bg-[#3677C8] hover:bg-[#2c66af] text-white disabled:opacity-50 disabled:cursor-not-allowed transition shadow-md shadow-[#3677C8]/25"
          >
            {isFetching ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <RefreshCw className="w-4 h-4" />
            )}
            <span>{isFetching ? 'Fetching Stats...' : 'Fetch Stats'}</span>
          </button>
        </div>
      </div>

      {/* Controls Row */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
        {/* Search Input */}
        <div className="md:col-span-5 relative">
          <Search className="w-4 h-4 text-[#A5AEC4] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search by student name or username..."
            className="w-full rounded-xl bg-[#17172B] border border-[#2A355B] pl-10 pr-8 py-2.5 text-sm text-[#F5F5F5] placeholder-[#6B7694] focus:outline-none focus:border-[#3677C8]"
          />
          {searchTerm && (
            <button
              type="button"
              onClick={() => onSearchChange('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#A5AEC4] hover:text-white"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Select All / Deselect All */}
        <div className="md:col-span-3 flex items-center gap-2">
          <button
            type="button"
            onClick={allSelected ? onDeselectAll : onSelectAll}
            disabled={students.length === 0}
            className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium bg-[#17172B] hover:bg-[#222F57] text-[#F5F5F5] border border-[#2A355B] disabled:opacity-50 transition"
          >
            {allSelected ? (
              <>
                <Square className="w-4 h-4 text-[#A5AEC4]" />
                <span>Deselect All</span>
              </>
            ) : (
              <>
                <CheckSquare className="w-4 h-4 text-[#3677C8]" />
                <span>Select All</span>
              </>
            )}
          </button>

          {selectedIds.length > 0 && !allSelected && (
            <button
              type="button"
              onClick={onDeselectAll}
              className="px-3 py-2.5 rounded-xl text-xs sm:text-sm font-medium bg-[#17172B] hover:bg-[#222F57] text-[#A5AEC4] hover:text-white border border-[#2A355B] transition"
            >
              Clear
            </button>
          )}
        </div>

        {/* Selected Users Dropdown */}
        <div className="md:col-span-4 relative" ref={dropdownRef}>
          <button
            type="button"
            onClick={() => setDropdownOpen((prev) => !prev)}
            className="w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-[#17172B] border border-[#2A355B] hover:border-[#3677C8] text-sm text-[#F5F5F5] transition"
          >
            <span>
              Selected Users{' '}
              <span className="ml-1 inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-[#244D85] text-white">
                {selectedIds.length}
              </span>
            </span>
            <ChevronDown
              className={`w-4 h-4 text-[#A5AEC4] transition-transform ${
                dropdownOpen ? 'rotate-180' : ''
              }`}
            />
          </button>

          {dropdownOpen && (
            <div className="absolute right-0 mt-2 w-full max-h-72 overflow-y-auto rounded-xl bg-[#17172B] border border-[#2F3D6B] shadow-2xl z-40 p-2 space-y-1">
              {students.length === 0 ? (
                <p className="text-xs text-[#A5AEC4] px-3 py-2">No students added yet.</p>
              ) : (
                students.map((student) => {
                  const isSelected = selectedIds.includes(student.id);
                  return (
                    <div
                      key={student.id}
                      className="flex items-center justify-between px-2.5 py-1.5 rounded-lg hover:bg-[#1B2545] transition"
                    >
                      <label className="flex items-center gap-2.5 cursor-pointer flex-1 min-w-0">
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => onToggleSelect(student.id)}
                          className="w-4 h-4 rounded border-[#2A355B] bg-[#17172B] text-[#3677C8]"
                        />
                        <div className="truncate">
                          <span className="text-xs font-medium text-[#F5F5F5] block truncate">
                            {student.name}
                          </span>
                          <span className="text-[11px] text-[#A5AEC4] block truncate">
                            AC: {student.atcoder_username || '—'} · CF: {student.codeforces_username || '—'} · CC: {student.codechef_username || '—'} · LC: {student.leetcode_username || '—'}
                          </span>
                        </div>
                      </label>
                      {isSelected && (
                        <button
                          type="button"
                          onClick={() => onToggleSelect(student.id)}
                          title="Remove from selection"
                          className="text-[#A5AEC4] hover:text-[#EF4444] p-1"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          )}
        </div>
      </div>

      {/* Selected User Pills */}
      {selectedStudents.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pt-1">
          {selectedStudents.map((s) => (
            <span
              key={s.id}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#244D85]/40 border border-[#3677C8]/40 text-xs text-[#F5F5F5]"
            >
              <span>{s.name}</span>
              <button
                type="button"
                onClick={() => onToggleSelect(s.id)}
                className="text-[#A5AEC4] hover:text-white"
              >
                <X className="w-3 h-3" />
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
