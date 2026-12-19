import React, { useEffect, useMemo, useState } from 'react';
import { AlertCircle, CheckCircle2, Save, Target as TargetIcon } from 'lucide-react';
import {
  ATCODER_DIFFICULTIES,
  CODEFORCES_DIFFICULTIES,
  DEFAULT_ATCODER_TARGETS,
  DEFAULT_CODEFORCES_TARGETS,
} from '../utils/constants';
import { api } from '../services/api';

export default function ViewTargetsPage({ students, selectedIds, targets, onRefreshTargets }) {
  const [activeStudentId, setActiveStudentId] = useState(
    students[0]?.id ? String(students[0].id) : ''
  );
  const [platformFilter, setPlatformFilter] = useState('all');
  const [acForm, setAcForm] = useState({ ...DEFAULT_ATCODER_TARGETS });
  const [cfForm, setCfForm] = useState({ ...DEFAULT_CODEFORCES_TARGETS });
  const [isSaving, setIsSaving] = useState(false);
  const [feedback, setFeedback] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (students.length === 0) {
      if (activeStudentId !== '') setActiveStudentId('');
      return;
    }
    const stillExists = students.some((s) => String(s.id) === String(activeStudentId));
    if (!activeStudentId || !stillExists) {
      setActiveStudentId(String(students[0].id));
    }
  }, [students, activeStudentId]);

  useEffect(() => {
    setFeedback('');
    setError('');
  }, [activeStudentId]);

  const studentTargets = useMemo(() => {
    return targets.filter((t) => String(t.student_id) === String(activeStudentId));
  }, [targets, activeStudentId]);

  useEffect(() => {
    const nextAc = { ...DEFAULT_ATCODER_TARGETS };
    const nextCf = { ...DEFAULT_CODEFORCES_TARGETS };
    studentTargets.forEach((t) => {
      if (t.platform === 'atcoder') nextAc[t.difficulty] = t.target_count;
      if (t.platform === 'codeforces') nextCf[t.difficulty] = t.target_count;
    });
    setAcForm(nextAc);
    setCfForm(nextCf);
  }, [studentTargets]);

  const clampTarget = (raw) => Math.min(10000, Math.max(0, Math.floor(Number(raw) || 0)));

  const buildPayloadTargets = () => [
    ...ATCODER_DIFFICULTIES.map((d) => ({
      platform: 'atcoder',
      difficulty: d,
      target_count: clampTarget(acForm[d]),
    })),
    ...CODEFORCES_DIFFICULTIES.map((d) => ({
      platform: 'codeforces',
      difficulty: d,
      target_count: clampTarget(cfForm[d]),
    })),
  ];

  const handleSaveForStudent = async (applyToSelected = false) => {
    const ids = applyToSelected
      ? selectedIds
      : activeStudentId
      ? [Number(activeStudentId)]
      : [];
    if (ids.length === 0) return;

    setIsSaving(true);
    setFeedback('');
    setError('');
    try {
      await api.bulkUpsertTargets({
        student_ids: ids,
        targets: buildPayloadTargets(),
      });
      await onRefreshTargets();
      setFeedback(
        applyToSelected
          ? `Targets saved for ${ids.length} selected student(s).`
          : 'Student targets updated successfully.'
      );
    } catch (err) {
      setError(err.message || 'Failed to save targets.');
    } finally {
      setIsSaving(false);
    }
  };

  const visibleProgress = useMemo(() => {
    return studentTargets.filter(
      (t) => platformFilter === 'all' || t.platform === platformFilter
    );
  }, [studentTargets, platformFilter]);

  const getBarColor = (status) => {
    if (status === 'achieved') return 'bg-[#22C55E]';
    if (status === 'ongoing') return 'bg-[#3677C8]';
    return 'bg-[#F59E0B]';
  };

  const getBadgeStyle = (status) => {
    if (status === 'achieved') return 'bg-[#22C55E]/15 text-[#22C55E] border-[#22C55E]/40';
    if (status === 'ongoing') return 'bg-[#3677C8]/15 text-[#93C5FD] border-[#3677C8]/40';
    return 'bg-[#EF4444]/15 text-[#FCA5A5] border-[#EF4444]/40';
  };

  if (students.length === 0) {
    return (
      <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-10 text-center text-sm text-[#A5AEC4]">
        Add students in the User Profiles tab to configure and track their problem targets.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Configuration Card */}
      <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-5 shadow-xl space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#244D85] flex items-center justify-center">
              <TargetIcon className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-[#F5F5F5]">Rating &amp; Difficulty Targets</h2>
              <p className="text-xs text-[#A5AEC4]">
                Configure target problem counts per student. Cells in the main table turn green when achieved.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={activeStudentId}
              onChange={(e) => setActiveStudentId(e.target.value)}
              className="rounded-xl bg-[#17172B] border border-[#2A355B] px-3 py-2 text-sm text-[#F5F5F5] focus:outline-none focus:border-[#3677C8]"
            >
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>

            <select
              value={platformFilter}
              onChange={(e) => setPlatformFilter(e.target.value)}
              className="rounded-xl bg-[#17172B] border border-[#2A355B] px-3 py-2 text-sm text-[#F5F5F5] focus:outline-none focus:border-[#3677C8]"
            >
              <option value="all">All Platforms</option>
              <option value="atcoder">AtCoder</option>
              <option value="codeforces">Codeforces</option>
            </select>
          </div>
        </div>

        {/* Editable Target Inputs */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {/* AtCoder Targets */}
          <div className="rounded-xl bg-[#17172B] border border-[#2A355B] p-4 space-y-3">
            <h3 className="text-sm font-semibold text-[#7DD3FC]">AtCoder Targets (A – E)</h3>
            <div className="grid grid-cols-5 gap-2.5">
              {ATCODER_DIFFICULTIES.map((d) => (
                <div key={d}>
                  <label className="block text-xs text-[#A5AEC4] mb-1 text-center font-semibold">
                    {d}
                  </label>
                  <input
                    type="number"
                    min="0"
                    value={acForm[d]}
                    onChange={(e) => setAcForm((prev) => ({ ...prev, [d]: e.target.value }))}
                    className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-2 py-1.5 text-center text-sm text-[#F5F5F5] focus:outline-none focus:border-[#3677C8]"
                  />
                </div>
              ))}
            </div>
          </div>

          {/* Codeforces Targets */}
          <div className="rounded-xl bg-[#17172B] border border-[#2A355B] p-4 space-y-3">
            <h3 className="text-sm font-semibold text-[#93C5FD]">Codeforces Targets (900 – 1600)</h3>
            <div className="grid grid-cols-4 sm:grid-cols-8 gap-2">
              {CODEFORCES_DIFFICULTIES.map((d) => (
                <div key={d}>
                  <label className="block text-[11px] text-[#A5AEC4] mb-1 text-center font-semibold">
                    {d}
                  </label>
                  <input
                    type="number"
                    min="0"
                    value={cfForm[d]}
                    onChange={(e) => setCfForm((prev) => ({ ...prev, [d]: e.target.value }))}
                    className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-1.5 py-1.5 text-center text-sm text-[#F5F5F5] focus:outline-none focus:border-[#3677C8]"
                  />
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            {error && (
              <span className="inline-flex items-center gap-1.5 text-xs text-[#FCA5A5]">
                <AlertCircle className="w-4 h-4" />
                {error}
              </span>
            )}
            {!error && feedback && (
              <span className="inline-flex items-center gap-1.5 text-xs text-[#22C55E]">
                <CheckCircle2 className="w-4 h-4" />
                {feedback}
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {selectedIds.length > 0 && (
              <button
                type="button"
                onClick={() => handleSaveForStudent(true)}
                disabled={isSaving}
                className="px-4 py-2 rounded-xl text-xs sm:text-sm font-medium bg-[#244D85] hover:bg-[#2c5c9e] text-white border border-[#3677C8]/40 disabled:opacity-50 transition"
              >
                Apply to Selected ({selectedIds.length})
              </button>
            )}
            <button
              type="button"
              onClick={() => handleSaveForStudent(false)}
              disabled={isSaving}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold bg-[#3677C8] hover:bg-[#2c66af] text-white disabled:opacity-50 transition"
            >
              <Save className="w-4 h-4" />
              <span>{isSaving ? 'Saving...' : 'Save Student Targets'}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Progress Bars Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {visibleProgress.map((item) => (
          <div
            key={item.id}
            className="rounded-xl bg-[#1B2545] border border-[#2A355B] p-4 space-y-3"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span
                  className={`px-2 py-0.5 rounded-md text-[11px] font-semibold uppercase ${
                    item.platform === 'atcoder'
                      ? 'bg-[#38BDF8]/15 text-[#7DD3FC]'
                      : 'bg-[#3677C8]/20 text-[#93C5FD]'
                  }`}
                >
                  {item.platform}
                </span>
                <span className="text-sm font-bold text-[#F5F5F5]">Level {item.difficulty}</span>
              </div>

              <span
                className={`px-2 py-0.5 rounded-full text-[11px] font-medium border capitalize ${getBadgeStyle(
                  item.status
                )}`}
              >
                {item.status}
              </span>
            </div>

            <div className="w-full h-2.5 rounded-full bg-[#17172B] overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${getBarColor(item.status)}`}
                style={{ width: `${Math.min(100, item.completion_pct)}%` }}
              />
            </div>

            <div className="flex items-center justify-between text-xs text-[#A5AEC4]">
              <span>
                Solved: <strong className="text-[#F5F5F5]">{item.actual_solved}</strong> /{' '}
                {item.target_count}
              </span>
              <span>
                Remaining: <strong className="text-[#F5F5F5]">{item.remaining}</strong> ({item.completion_pct}%)
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
