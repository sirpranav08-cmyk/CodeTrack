import React, { useEffect, useState } from 'react';
import { Award, BarChart3, Calculator, Code2, Flame, X } from 'lucide-react';
import { ATCODER_DIFFICULTIES, CODEFORCES_DIFFICULTIES } from '../utils/constants';

export default function EditStatsModal({ isOpen, onClose, onSave, studentRow, isSaving = false }) {
  const [acRating, setAcRating] = useState('');
  const [acHighest, setAcHighest] = useState('');
  const [acSolved, setAcSolved] = useState('0');
  const [acDiff, setAcDiff] = useState({});

  const [cfRating, setCfRating] = useState('');
  const [cfMaxRating, setCfMaxRating] = useState('');
  const [cfRank, setCfRank] = useState('');
  const [cfMaxRank, setCfMaxRank] = useState('');
  const [cfSolved, setCfSolved] = useState('0');
  const [cfDiff, setCfDiff] = useState({});

  const [ccRating, setCcRating] = useState('');
  const [ccHighest, setCcHighest] = useState('');
  const [ccStars, setCcStars] = useState('');
  const [ccSolved, setCcSolved] = useState('0');

  const [lcRating, setLcRating] = useState('');
  const [lcSolved, setLcSolved] = useState('0');
  const [lcEasy, setLcEasy] = useState('0');
  const [lcMedium, setLcMedium] = useState('0');
  const [lcHard, setLcHard] = useState('0');

  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen && studentRow) {
      const ac = studentRow.atcoder;
      const cf = studentRow.codeforces;
      const cc = studentRow.codechef;
      const lc = studentRow.leetcode;

      setAcRating(ac?.current_rating ?? '');
      setAcHighest(ac?.highest_rating ?? '');
      setAcSolved(String(ac?.total_solved ?? 0));
      const nextAcDiff = {};
      ATCODER_DIFFICULTIES.forEach((d) => {
        nextAcDiff[d] = String(ac?.difficulty_statistics?.[d] ?? 0);
      });
      setAcDiff(nextAcDiff);

      setCfRating(cf?.current_rating ?? '');
      setCfMaxRating(cf?.maximum_rating ?? '');
      setCfRank(cf?.current_rank ?? '');
      setCfMaxRank(cf?.maximum_rank ?? '');
      setCfSolved(String(cf?.total_solved ?? 0));
      const nextCfDiff = {};
      CODEFORCES_DIFFICULTIES.forEach((d) => {
        nextCfDiff[d] = String(cf?.difficulty_statistics?.[d] ?? 0);
      });
      setCfDiff(nextCfDiff);

      setCcRating(cc?.current_rating ?? '');
      setCcHighest(cc?.highest_rating ?? '');
      setCcStars(cc?.stars ?? '');
      setCcSolved(String(cc?.total_solved ?? 0));

      setLcRating(lc?.current_rating ?? '');
      setLcSolved(String(lc?.total_solved ?? 0));
      setLcEasy(String(lc?.easy_solved ?? 0));
      setLcMedium(String(lc?.medium_solved ?? 0));
      setLcHard(String(lc?.hard_solved ?? 0));

      setError('');
    }
  }, [isOpen, studentRow]);

  if (!isOpen || !studentRow) return null;

  const { student } = studentRow;

  const sumAcSections = () => {
    const sum = ATCODER_DIFFICULTIES.reduce((acc, d) => acc + Math.max(0, Math.floor(Number(acDiff[d]) || 0)), 0);
    setAcSolved(String(sum));
  };

  const sumCfSections = () => {
    const sum = CODEFORCES_DIFFICULTIES.reduce((acc, d) => acc + Math.max(0, Math.floor(Number(cfDiff[d]) || 0)), 0);
    setCfSolved(String(sum));
  };

  const sumLcSections = () => {
    const sum = (Number(lcEasy) || 0) + (Number(lcMedium) || 0) + (Number(lcHard) || 0);
    setLcSolved(String(Math.max(0, Math.floor(sum))));
  };

  const toOptInt = (val) => {
    if (val === '' || val === null || val === undefined) return null;
    const n = Number(val);
    return Number.isNaN(n) ? null : Math.max(0, Math.floor(n));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const acDiffPayload = {};
    ATCODER_DIFFICULTIES.forEach((d) => {
      acDiffPayload[d] = Math.max(0, Math.floor(Number(acDiff[d]) || 0));
    });
    const cfDiffPayload = {};
    CODEFORCES_DIFFICULTIES.forEach((d) => {
      cfDiffPayload[d] = Math.max(0, Math.floor(Number(cfDiff[d]) || 0));
    });

    const payload = {};
    const hasAcInput = acRating !== '' || acHighest !== '' || Number(acSolved) > 0 || Object.values(acDiffPayload).some((v) => v > 0);
    const hasCfInput = cfRating !== '' || cfMaxRating !== '' || cfRank.trim() !== '' || cfMaxRank.trim() !== '' || Number(cfSolved) > 0 || Object.values(cfDiffPayload).some((v) => v > 0);
    const hasCcInput = ccRating !== '' || ccHighest !== '' || ccStars.trim() !== '' || Number(ccSolved) > 0;
    const hasLcInput = lcRating !== '' || Number(lcSolved) > 0 || Number(lcEasy) > 0 || Number(lcMedium) > 0 || Number(lcHard) > 0;

    if (student.atcoder_username || studentRow.atcoder || hasAcInput) {
      payload.atcoder = {
        current_rating: toOptInt(acRating),
        highest_rating: toOptInt(acHighest),
        total_solved: Math.max(0, Math.floor(Number(acSolved) || 0)),
        difficulty_statistics: acDiffPayload,
      };
    }
    if (student.codeforces_username || studentRow.codeforces || hasCfInput) {
      payload.codeforces = {
        current_rating: toOptInt(cfRating),
        maximum_rating: toOptInt(cfMaxRating),
        current_rank: cfRank.trim() || null,
        maximum_rank: cfMaxRank.trim() || null,
        total_solved: Math.max(0, Math.floor(Number(cfSolved) || 0)),
        difficulty_statistics: cfDiffPayload,
      };
    }
    if (student.codechef_username || studentRow.codechef || hasCcInput) {
      payload.codechef = {
        current_rating: toOptInt(ccRating),
        highest_rating: toOptInt(ccHighest),
        stars: ccStars.trim() || null,
        total_solved: Math.max(0, Math.floor(Number(ccSolved) || 0)),
      };
    }
    if (student.leetcode_username || studentRow.leetcode || hasLcInput) {
      payload.leetcode = {
        current_rating: toOptInt(lcRating),
        total_solved: Math.max(0, Math.floor(Number(lcSolved) || 0)),
        easy_solved: Math.max(0, Math.floor(Number(lcEasy) || 0)),
        medium_solved: Math.max(0, Math.floor(Number(lcMedium) || 0)),
        hard_solved: Math.max(0, Math.floor(Number(lcHard) || 0)),
      };
    }

    if (Object.keys(payload).length === 0) {
      onClose();
      return;
    }

    try {
      await onSave(student.id, payload);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to update statistics.');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-4">
      <div className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl bg-[#1B2545] border border-[#2F3D6B] shadow-2xl">
        <div className="flex items-center justify-between px-5 py-4 border-b border-[#2A355B] sticky top-0 bg-[#1B2545] z-10">
          <div>
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              Edit Platform Sections — {student.name}
            </h2>
            <p className="text-xs text-[#A5AEC4]">
              Manually update AtCoder, Codeforces, CodeChef, or LeetCode counts and ratings
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-[#A5AEC4] hover:text-white rounded-lg p-1 hover:bg-[#244D85]/40 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-5">
          {error && (
            <div className="rounded-lg bg-[#EF4444]/15 border border-[#EF4444]/40 px-3 py-2 text-xs text-[#FCA5A5]">
              {error}
            </div>
          )}

          {/* AtCoder */}
          <div className="rounded-xl bg-[#17172B] border border-[#2A355B] p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#7DD3FC]">
                <Award className="w-4 h-4" />
                <span>AtCoder ({student.atcoder_username || 'No username'})</span>
              </div>
              <button
                type="button"
                onClick={sumAcSections}
                className="inline-flex items-center gap-1 text-xs text-[#A5AEC4] hover:text-white bg-[#1B2545] px-2.5 py-1 rounded-lg border border-[#2A355B]"
              >
                <Calculator className="w-3.5 h-3.5" />
                <span>Sum A–E to Total</span>
              </button>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Current Rating</label>
                <input type="number" min="0" value={acRating} onChange={(e) => setAcRating(e.target.value)} placeholder="N/A" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Highest Rating</label>
                <input type="number" min="0" value={acHighest} onChange={(e) => setAcHighest(e.target.value)} placeholder="N/A" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Total Solved</label>
                <input type="number" min="0" value={acSolved} onChange={(e) => setAcSolved(e.target.value)} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
            </div>
            <div className="grid grid-cols-5 gap-2.5 pt-1">
              {ATCODER_DIFFICULTIES.map((d) => (
                <div key={d}>
                  <label className="block text-xs text-center text-[#A5AEC4] mb-1 font-semibold">{d}</label>
                  <input type="number" min="0" value={acDiff[d] ?? '0'} onChange={(e) => setAcDiff((prev) => ({ ...prev, [d]: e.target.value }))} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-2 py-1.5 text-center text-sm text-[#F5F5F5]" />
                </div>
              ))}
            </div>
          </div>

          {/* Codeforces */}
          <div className="rounded-xl bg-[#17172B] border border-[#2A355B] p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#93C5FD]">
                <BarChart3 className="w-4 h-4" />
                <span>Codeforces ({student.codeforces_username || 'No username'})</span>
              </div>
              <button
                type="button"
                onClick={sumCfSections}
                className="inline-flex items-center gap-1 text-xs text-[#A5AEC4] hover:text-white bg-[#1B2545] px-2.5 py-1 rounded-lg border border-[#2A355B]"
              >
                <Calculator className="w-3.5 h-3.5" />
                <span>Sum 900–1600 to Total</span>
              </button>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Rating</label>
                <input type="number" min="0" value={cfRating} onChange={(e) => setCfRating(e.target.value)} placeholder="N/A" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Max Rating</label>
                <input type="number" min="0" value={cfMaxRating} onChange={(e) => setCfMaxRating(e.target.value)} placeholder="N/A" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Current Rank</label>
                <input type="text" value={cfRank} onChange={(e) => setCfRank(e.target.value)} placeholder="Unrated" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Max Rank</label>
                <input type="text" value={cfMaxRank} onChange={(e) => setCfMaxRank(e.target.value)} placeholder="Unrated" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Total Solved</label>
                <input type="number" min="0" value={cfSolved} onChange={(e) => setCfSolved(e.target.value)} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
            </div>
            <div className="grid grid-cols-4 sm:grid-cols-8 gap-2 pt-1">
              {CODEFORCES_DIFFICULTIES.map((d) => (
                <div key={d}>
                  <label className="block text-[11px] text-center text-[#A5AEC4] mb-1 font-semibold">{d}</label>
                  <input type="number" min="0" value={cfDiff[d] ?? '0'} onChange={(e) => setCfDiff((prev) => ({ ...prev, [d]: e.target.value }))} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-1.5 py-1.5 text-center text-sm text-[#F5F5F5]" />
                </div>
              ))}
            </div>
          </div>

          {/* CodeChef */}
          <div className="rounded-xl bg-[#17172B] border border-[#2A355B] p-4 space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#FDBA74]">
              <Flame className="w-4 h-4" />
              <span>CodeChef ({student.codechef_username || 'No username'})</span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Rating</label>
                <input type="number" min="0" value={ccRating} onChange={(e) => setCcRating(e.target.value)} placeholder="N/A" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Highest Rating</label>
                <input type="number" min="0" value={ccHighest} onChange={(e) => setCcHighest(e.target.value)} placeholder="N/A" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Stars</label>
                <input type="text" value={ccStars} onChange={(e) => setCcStars(e.target.value)} placeholder="e.g. 3★" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Total Solved</label>
                <input type="number" min="0" value={ccSolved} onChange={(e) => setCcSolved(e.target.value)} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
            </div>
          </div>

          {/* LeetCode */}
          <div className="rounded-xl bg-[#17172B] border border-[#2A355B] p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-semibold text-[#FDE047]">
                <Code2 className="w-4 h-4" />
                <span>LeetCode ({student.leetcode_username || 'No username'})</span>
              </div>
              <button
                type="button"
                onClick={sumLcSections}
                className="inline-flex items-center gap-1 text-xs text-[#A5AEC4] hover:text-white bg-[#1B2545] px-2.5 py-1 rounded-lg border border-[#2A355B]"
              >
                <Calculator className="w-3.5 h-3.5" />
                <span>Sum E/M/H to Total</span>
              </button>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Rating</label>
                <input type="number" min="0" value={lcRating} onChange={(e) => setLcRating(e.target.value)} placeholder="N/A" className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Easy</label>
                <input type="number" min="0" value={lcEasy} onChange={(e) => setLcEasy(e.target.value)} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Medium</label>
                <input type="number" min="0" value={lcMedium} onChange={(e) => setLcMedium(e.target.value)} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Hard</label>
                <input type="number" min="0" value={lcHard} onChange={(e) => setLcHard(e.target.value)} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
              <div>
                <label className="block text-xs text-[#A5AEC4] mb-1">Total Solved</label>
                <input type="number" min="0" value={lcSolved} onChange={(e) => setLcSolved(e.target.value)} className="w-full rounded-lg bg-[#1B2545] border border-[#2A355B] px-3 py-1.5 text-sm text-[#F5F5F5]" />
              </div>
            </div>
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-[#A5AEC4] hover:text-white hover:bg-[#2A355B]/50 transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className="px-4 py-2 rounded-xl text-sm font-semibold bg-[#3677C8] hover:bg-[#2b65af] text-white disabled:opacity-50 transition"
            >
              {isSaving ? 'Saving...' : 'Save Section Stats'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
