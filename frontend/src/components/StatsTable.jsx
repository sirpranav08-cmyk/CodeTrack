import React, { useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowUpDown,
  Award,
  BarChart3,
  Code2,
  Edit2,
  Flame,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react';
import {
  ATCODER_DIFFICULTIES,
  CODEFORCES_DIFFICULTIES,
  getRatingBadgeColor,
} from '../utils/constants';

export default function StatsTable({
  rows,
  targetsByStudent,
  selectedIds,
  onToggleSelect,
  onEditStudent,
  onEditStats,
  onDeleteStudent,
  isLoading,
  canDelete = true,
}) {
  const [sortConfig, setSortConfig] = useState({ key: 'combined_total_solved', dir: 'desc' });

  const handleSort = (key) => {
    setSortConfig((prev) => ({
      key,
      dir: prev.key === key && prev.dir === 'desc' ? 'asc' : 'desc',
    }));
  };

  const getSortValue = (item, key) => {
    const s = item.student;
    const ac = item.atcoder;
    const cf = item.codeforces;
    const cc = item.codechef;
    const lc = item.leetcode;
    switch (key) {
      case 'name':
        return s.name.toLowerCase();
      case 'ac_user':
        return (s.atcoder_username || '').toLowerCase();
      case 'cf_user':
        return (s.codeforces_username || '').toLowerCase();
      case 'ac_rating':
        return ac?.current_rating ?? -1;
      case 'ac_highest':
        return ac?.highest_rating ?? -1;
      case 'ac_total':
        return ac?.total_solved ?? -1;
      case 'cf_rating':
        return cf?.current_rating ?? -1;
      case 'cf_max':
        return cf?.maximum_rating ?? -1;
      case 'cf_total':
        return cf?.total_solved ?? -1;
      case 'cc_rating':
        return cc?.current_rating ?? -1;
      case 'cc_total':
        return cc?.total_solved ?? -1;
      case 'lc_rating':
        return lc?.current_rating ?? -1;
      case 'lc_total':
        return lc?.total_solved ?? -1;
      case 'combined_total_solved':
        return item.combined_total_solved ?? 0;
      default:
        if (key.startsWith('ac_diff_')) {
          const d = key.replace('ac_diff_', '');
          return ac?.difficulty_statistics?.[d] ?? -1;
        }
        if (key.startsWith('cf_diff_')) {
          const d = key.replace('cf_diff_', '');
          return cf?.difficulty_statistics?.[d] ?? -1;
        }
        return 0;
    }
  };

  const sortedRows = useMemo(() => {
    const copy = [...rows];
    copy.sort((a, b) => {
      const va = getSortValue(a, sortConfig.key);
      const vb = getSortValue(b, sortConfig.key);
      if (va < vb) return sortConfig.dir === 'asc' ? -1 : 1;
      if (va > vb) return sortConfig.dir === 'asc' ? 1 : -1;
      return 0;
    });
    return copy;
  }, [rows, sortConfig]);

  const isTargetMet = (studentId, platform, diff, count) => {
    if (count === null || count === undefined) return false;
    const targetVal = targetsByStudent?.[studentId]?.[`${platform}:${diff}`];
    return typeof targetVal === 'number' && targetVal > 0 && count >= targetVal;
  };

  const SortHeader = ({ label, sortKey, className = '' }) => (
    <th
      onClick={() => handleSort(sortKey)}
      className={`px-3 py-2.5 text-xs font-semibold uppercase tracking-wider cursor-pointer select-none whitespace-nowrap hover:bg-[#244D85]/40 transition ${className}`}
    >
      <div className="inline-flex items-center gap-1">
        <span>{label}</span>
        <ArrowUpDown className="w-3 h-3 opacity-60" />
      </div>
    </th>
  );

  if (isLoading) {
    return (
      <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-10 text-center text-sm text-[#A5AEC4]">
        Loading student statistics...
      </div>
    );
  }

  if (rows.length === 0) {
    return (
      <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-10 text-center space-y-2">
        <p className="text-base font-medium text-[#F5F5F5]">No students found</p>
        <p className="text-xs text-[#A5AEC4]">
          Add students using the &ldquo;Add Student&rdquo; button above, then click &ldquo;Fetch Stats&rdquo; to load their AtCoder and Codeforces data.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] shadow-xl overflow-hidden">
      <div className="overflow-x-auto max-h-[620px]">
        <table className="w-full border-collapse text-left">
          {/* Group Header Row */}
          <thead className="sticky top-0 z-20 bg-[#141A33] text-[#F5F5F5]">
            <tr className="border-b border-[#2A355B] text-[11px] uppercase tracking-wider">
              <th colSpan={4} className="px-3 py-2 bg-[#141A33] text-[#A5AEC4] border-r border-[#2A355B]">
                Student Information
              </th>
              <th
                colSpan={8}
                className="px-3 py-2 bg-[#1B2A4E] text-[#7DD3FC] border-r border-[#2A355B] text-center"
              >
                <span className="inline-flex items-center gap-1.5">
                  <Award className="w-3.5 h-3.5" />
                  AtCoder
                </span>
              </th>
              <th
                colSpan={13}
                className="px-3 py-2 bg-[#1D284D] text-[#93C5FD] border-r border-[#2A355B] text-center"
              >
                <span className="inline-flex items-center gap-1.5">
                  <BarChart3 className="w-3.5 h-3.5" />
                  Codeforces
                </span>
              </th>
              <th
                colSpan={5}
                className="px-3 py-2 bg-[#2B1F2E] text-[#FDBA74] border-r border-[#2A355B] text-center"
              >
                <span className="inline-flex items-center gap-1.5">
                  <Flame className="w-3.5 h-3.5" />
                  CodeChef
                </span>
              </th>
              <th
                colSpan={6}
                className="px-3 py-2 bg-[#2A2622] text-[#FDE047] border-r border-[#2A355B] text-center"
              >
                <span className="inline-flex items-center gap-1.5">
                  <Code2 className="w-3.5 h-3.5" />
                  LeetCode
                </span>
              </th>
              <th colSpan={2} className="px-3 py-2 bg-[#141A33] text-[#A5AEC4] text-center">
                Overall
              </th>
            </tr>

            {/* Column Header Row */}
            <tr className="border-b border-[#2A355B] bg-[#171E3A] text-[#A5AEC4]">
              <th className="px-3 py-2.5 w-10 min-w-[40px] max-w-[40px] text-center sticky left-0 bg-[#171E3A] z-30">Sel</th>
              <SortHeader
                label="Student Name"
                sortKey="name"
                className="sticky left-10 bg-[#171E3A] z-30 border-r border-[#2A355B]"
              />
              <SortHeader label="AtCoder ID" sortKey="ac_user" />
              <SortHeader label="Codeforces ID" sortKey="cf_user" className="border-r border-[#2A355B]" />

              {/* AtCoder Columns */}
              <SortHeader label="Rating" sortKey="ac_rating" className="text-right" />
              <SortHeader label="Highest" sortKey="ac_highest" className="text-right" />
              <SortHeader label="Solved" sortKey="ac_total" className="text-right" />
              {ATCODER_DIFFICULTIES.map((d, idx) => (
                <SortHeader
                  key={`ac-${d}`}
                  label={d}
                  sortKey={`ac_diff_${d}`}
                  className={`text-center ${idx === ATCODER_DIFFICULTIES.length - 1 ? 'border-r border-[#2A355B]' : ''}`}
                />
              ))}

              {/* Codeforces Columns */}
              <SortHeader label="Rating" sortKey="cf_rating" className="text-right" />
              <SortHeader label="Max Rating" sortKey="cf_max" className="text-right" />
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider whitespace-nowrap">
                Current Rank
              </th>
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider whitespace-nowrap">
                Max Rank
              </th>
              <SortHeader label="Solved" sortKey="cf_total" className="text-right" />
              {CODEFORCES_DIFFICULTIES.map((d, idx) => (
                <SortHeader
                  key={`cf-${d}`}
                  label={d}
                  sortKey={`cf_diff_${d}`}
                  className={`text-center ${idx === CODEFORCES_DIFFICULTIES.length - 1 ? 'border-r border-[#2A355B]' : ''}`}
                />
              ))}

              {/* CodeChef Columns */}
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider whitespace-nowrap">CC ID</th>
              <SortHeader label="Rating" sortKey="cc_rating" className="text-right" />
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider text-right whitespace-nowrap">Highest</th>
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider text-center whitespace-nowrap">Stars</th>
              <SortHeader label="Solved" sortKey="cc_total" className="text-right border-r border-[#2A355B]" />

              {/* LeetCode Columns */}
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider whitespace-nowrap">LC ID</th>
              <SortHeader label="Rating" sortKey="lc_rating" className="text-right" />
              <SortHeader label="Solved" sortKey="lc_total" className="text-right" />
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider text-center whitespace-nowrap text-emerald-400">E</th>
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider text-center whitespace-nowrap text-amber-400">M</th>
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider text-center whitespace-nowrap text-rose-400 border-r border-[#2A355B]">H</th>

              <SortHeader label="Total" sortKey="combined_total_solved" className="text-right" />
              <th className="px-3 py-2.5 text-xs font-semibold uppercase tracking-wider text-center whitespace-nowrap">
                Actions
              </th>
            </tr>
          </thead>

          <tbody className="divide-y divide-[#253056] text-sm">
            {sortedRows.map((item) => {
              const { student, atcoder: ac, codeforces: cf, codechef: cc, leetcode: lc, combined_total_solved } = item;
              const isSelected = selectedIds.includes(student.id);
              const hasAcErr = Boolean(ac?.last_error);
              const hasCfErr = Boolean(cf?.last_error);
              const hasCcErr = Boolean(cc?.last_error);
              const hasLcErr = Boolean(lc?.last_error);

              return (
                <tr
                  key={student.id}
                  className={`hover:bg-[#222F57]/70 transition ${
                    isSelected ? 'bg-[#244D85]/15' : ''
                  }`}
                >
                  {/* Checkbox */}
                  <td className="px-3 py-2.5 w-10 min-w-[40px] max-w-[40px] text-center sticky left-0 bg-[#1B2545] z-10">
                    <input
                      type="checkbox"
                      checked={isSelected}
                      onChange={() => onToggleSelect(student.id)}
                      className="w-4 h-4 rounded border-[#2A355B] bg-[#17172B] text-[#3677C8]"
                    />
                  </td>

                  {/* Student Name */}
                  <td className="px-3 py-2.5 font-medium text-[#F5F5F5] whitespace-nowrap sticky left-10 bg-[#1B2545] z-10 border-r border-[#2A355B]">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span>{student.name}</span>
                        {!student.is_active && (
                          <span className="px-1.5 py-0.5 text-[10px] rounded bg-slate-700 text-slate-300">
                            Inactive
                          </span>
                        )}
                      </div>
                      <div className="inline-flex items-center gap-0.5">
                        <button
                          type="button"
                          onClick={() => onEditStats(item)}
                          title="Edit AtCoder & Codeforces sections"
                          className="p-1 rounded text-[#A5AEC4] hover:text-[#7DD3FC] hover:bg-[#244D85]/50 transition"
                        >
                          <SlidersHorizontal className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onEditStudent(student)}
                          title="Edit student & usernames"
                          className="p-1 rounded text-[#A5AEC4] hover:text-white hover:bg-[#244D85]/50 transition"
                        >
                          <Edit2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </td>

                  {/* AtCoder Username */}
                  <td className="px-3 py-2.5 whitespace-nowrap text-xs">
                    {student.atcoder_username ? (
                      <div className="inline-flex items-center gap-1">
                        <a
                          href={`https://atcoder.jp/users/${student.atcoder_username}`}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[#7DD3FC] hover:underline"
                        >
                          {student.atcoder_username}
                        </a>
                        {hasAcErr && (
                          <span title={ac.last_error} className="text-[#EF4444]">
                            <AlertTriangle className="w-3.5 h-3.5" />
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-[#6B7694]">N/A</span>
                    )}
                  </td>

                  {/* Codeforces Username */}
                  <td className="px-3 py-2.5 whitespace-nowrap text-xs border-r border-[#2A355B]">
                    {student.codeforces_username ? (
                      <div className="inline-flex items-center gap-1">
                        <a
                          href={`https://codeforces.com/profile/${student.codeforces_username}`}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[#93C5FD] hover:underline"
                        >
                          {student.codeforces_username}
                        </a>
                        {hasCfErr && (
                          <span title={cf.last_error} className="text-[#EF4444]">
                            <AlertTriangle className="w-3.5 h-3.5" />
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-[#6B7694]">N/A</span>
                    )}
                  </td>

                  {/* AtCoder Stats */}
                  <td className={`px-3 py-2.5 text-right whitespace-nowrap ${getRatingBadgeColor(ac?.current_rating)}`}>
                    {student.atcoder_username && ac?.current_rating !== null && ac?.current_rating !== undefined
                      ? ac.current_rating
                      : 'N/A'}
                  </td>
                  <td className={`px-3 py-2.5 text-right whitespace-nowrap ${getRatingBadgeColor(ac?.highest_rating)}`}>
                    {student.atcoder_username && ac?.highest_rating !== null && ac?.highest_rating !== undefined
                      ? ac.highest_rating
                      : 'N/A'}
                  </td>
                  <td className="px-3 py-2.5 text-right font-semibold text-[#F5F5F5] whitespace-nowrap">
                    {student.atcoder_username && ac && !hasAcErr ? ac.total_solved : 'N/A'}
                  </td>
                  {ATCODER_DIFFICULTIES.map((d, idx) => {
                    const val = student.atcoder_username && ac && !hasAcErr ? ac.difficulty_statistics?.[d] ?? 0 : null;
                    const met = isTargetMet(student.id, 'atcoder', d, val);
                    return (
                      <td
                        key={`ac-val-${student.id}-${d}`}
                        onClick={() => onEditStats(item)}
                        title="Click to edit AtCoder & Codeforces sections"
                        className={`px-3 py-2.5 text-center whitespace-nowrap font-medium cursor-pointer hover:ring-1 hover:ring-[#3677C8]/60 ${
                          met
                            ? 'bg-[#22C55E]/20 text-[#22C55E] font-semibold'
                            : val === null
                            ? 'text-[#6B7694]'
                            : 'text-[#F5F5F5]'
                        } ${idx === ATCODER_DIFFICULTIES.length - 1 ? 'border-r border-[#2A355B]' : ''}`}
                      >
                        {val === null ? 'N/A' : val}
                      </td>
                    );
                  })}

                  {/* Codeforces Stats */}
                  <td className={`px-3 py-2.5 text-right whitespace-nowrap ${getRatingBadgeColor(cf?.current_rating)}`}>
                    {student.codeforces_username && cf?.current_rating !== null && cf?.current_rating !== undefined
                      ? cf.current_rating
                      : 'N/A'}
                  </td>
                  <td className={`px-3 py-2.5 text-right whitespace-nowrap ${getRatingBadgeColor(cf?.maximum_rating)}`}>
                    {student.codeforces_username && cf?.maximum_rating !== null && cf?.maximum_rating !== undefined
                      ? cf.maximum_rating
                      : 'N/A'}
                  </td>
                  <td className="px-3 py-2.5 text-xs capitalize text-[#A5AEC4] whitespace-nowrap">
                    {student.codeforces_username && cf?.current_rank ? cf.current_rank : 'N/A'}
                  </td>
                  <td className="px-3 py-2.5 text-xs capitalize text-[#A5AEC4] whitespace-nowrap">
                    {student.codeforces_username && cf?.maximum_rank ? cf.maximum_rank : 'N/A'}
                  </td>
                  <td className="px-3 py-2.5 text-right font-semibold text-[#F5F5F5] whitespace-nowrap">
                    {student.codeforces_username && cf && !hasCfErr ? cf.total_solved : 'N/A'}
                  </td>
                  {CODEFORCES_DIFFICULTIES.map((d, idx) => {
                    const val = student.codeforces_username && cf && !hasCfErr ? cf.difficulty_statistics?.[d] ?? 0 : null;
                    const met = isTargetMet(student.id, 'codeforces', d, val);
                    return (
                      <td
                        key={`cf-val-${student.id}-${d}`}
                        onClick={() => onEditStats(item)}
                        title="Click to edit AtCoder & Codeforces sections"
                        className={`px-3 py-2.5 text-center whitespace-nowrap font-medium cursor-pointer hover:ring-1 hover:ring-[#3677C8]/60 ${
                          met
                            ? 'bg-[#22C55E]/20 text-[#22C55E] font-semibold'
                            : val === null
                            ? 'text-[#6B7694]'
                            : 'text-[#F5F5F5]'
                        } ${idx === CODEFORCES_DIFFICULTIES.length - 1 ? 'border-r border-[#2A355B]' : ''}`}
                      >
                        {val === null ? 'N/A' : val}
                      </td>
                    );
                  })}

                  {/* CodeChef Stats */}
                  <td className="px-3 py-2.5 whitespace-nowrap text-xs">
                    {student.codechef_username ? (
                      <div className="inline-flex items-center gap-1">
                        <a
                          href={`https://www.codechef.com/users/${student.codechef_username}`}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[#FDBA74] hover:underline"
                        >
                          {student.codechef_username}
                        </a>
                        {hasCcErr && (
                          <span title={cc.last_error} className="text-[#EF4444]">
                            <AlertTriangle className="w-3.5 h-3.5" />
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-[#6B7694]">N/A</span>
                    )}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    title="Click to edit CodeChef section"
                    className={`px-3 py-2.5 text-right whitespace-nowrap cursor-pointer hover:ring-1 hover:ring-[#3677C8]/60 ${getRatingBadgeColor(cc?.current_rating)}`}
                  >
                    {student.codechef_username && cc?.current_rating != null ? cc.current_rating : 'N/A'}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    className="px-3 py-2.5 text-right text-[#A5AEC4] whitespace-nowrap cursor-pointer"
                  >
                    {student.codechef_username && cc?.highest_rating != null ? cc.highest_rating : 'N/A'}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    className="px-3 py-2.5 text-center text-[#FDBA74] whitespace-nowrap cursor-pointer"
                  >
                    {student.codechef_username && cc?.stars ? cc.stars : 'N/A'}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    title="Click to edit CodeChef solved count"
                    className="px-3 py-2.5 text-right font-semibold text-[#F5F5F5] whitespace-nowrap cursor-pointer border-r border-[#2A355B] hover:ring-1 hover:ring-[#3677C8]/60"
                  >
                    {student.codechef_username && cc && !hasCcErr ? cc.total_solved : 'N/A'}
                  </td>

                  {/* LeetCode Stats */}
                  <td className="px-3 py-2.5 whitespace-nowrap text-xs">
                    {student.leetcode_username ? (
                      <div className="inline-flex items-center gap-1">
                        <a
                          href={`https://leetcode.com/u/${student.leetcode_username}`}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[#FDE047] hover:underline"
                        >
                          {student.leetcode_username}
                        </a>
                        {hasLcErr && (
                          <span title={lc.last_error} className="text-[#EF4444]">
                            <AlertTriangle className="w-3.5 h-3.5" />
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-[#6B7694]">N/A</span>
                    )}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    className={`px-3 py-2.5 text-right whitespace-nowrap cursor-pointer ${getRatingBadgeColor(lc?.current_rating)}`}
                  >
                    {student.leetcode_username && lc?.current_rating != null ? lc.current_rating : 'N/A'}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    title="Click to edit LeetCode solved count"
                    className="px-3 py-2.5 text-right font-semibold text-[#F5F5F5] whitespace-nowrap cursor-pointer hover:ring-1 hover:ring-[#3677C8]/60"
                  >
                    {student.leetcode_username && lc && !hasLcErr ? lc.total_solved : 'N/A'}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    className="px-3 py-2.5 text-center text-emerald-400 whitespace-nowrap cursor-pointer"
                  >
                    {student.leetcode_username && lc && !hasLcErr ? lc.easy_solved : 'N/A'}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    className="px-3 py-2.5 text-center text-amber-400 whitespace-nowrap cursor-pointer"
                  >
                    {student.leetcode_username && lc && !hasLcErr ? lc.medium_solved : 'N/A'}
                  </td>
                  <td
                    onClick={() => onEditStats(item)}
                    className="px-3 py-2.5 text-center text-rose-400 whitespace-nowrap cursor-pointer border-r border-[#2A355B]"
                  >
                    {student.leetcode_username && lc && !hasLcErr ? lc.hard_solved : 'N/A'}
                  </td>

                  {/* Combined Total */}
                  <td className="px-3 py-2.5 text-right font-bold text-[#3677C8] whitespace-nowrap">
                    {combined_total_solved}
                  </td>

                  {/* Row Actions */}
                  <td className="px-3 py-2.5 text-center whitespace-nowrap">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => onEditStudent(student)}
                        title="Edit student"
                        className="p-1.5 rounded-lg text-[#A5AEC4] hover:text-white hover:bg-[#244D85]/50 transition"
                      >
                        <Edit2 className="w-3.5 h-3.5" />
                      </button>
                      {canDelete && (
                        <button
                          type="button"
                          onClick={() => onDeleteStudent(student)}
                          title="Delete student"
                          className="p-1.5 rounded-lg text-[#A5AEC4] hover:text-[#EF4444] hover:bg-[#EF4444]/15 transition"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
