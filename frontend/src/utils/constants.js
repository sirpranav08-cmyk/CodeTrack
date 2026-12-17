export const ATCODER_DIFFICULTIES = ['A', 'B', 'C', 'D', 'E'];
export const CODEFORCES_DIFFICULTIES = ['900', '1000', '1100', '1200', '1300', '1400', '1500', '1600'];

export const DEFAULT_ATCODER_TARGETS = { A: 20, B: 30, C: 25, D: 15, E: 10 };
export const DEFAULT_CODEFORCES_TARGETS = {
  '900': 20,
  '1000': 20,
  '1100': 15,
  '1200': 15,
  '1300': 10,
  '1400': 10,
  '1500': 5,
  '1600': 5,
};

export const EXCEL_SHEETS = [
  'Overview',
  'Student Statistics',
  'AtCoder',
  'Codeforces',
  'CodeChef',
  'LeetCode',
  'Target Progress',
  'Contest History',
];

export function formatTimestamp(isoString) {
  if (!isoString) return null;
  const d = new Date(isoString);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleString();
}

export function getRatingBadgeColor(rating) {
  if (rating === null || rating === undefined) return 'text-[#A5AEC4]';
  if (rating >= 2400) return 'text-red-400 font-semibold';
  if (rating >= 2100) return 'text-orange-400 font-semibold';
  if (rating >= 1900) return 'text-violet-400 font-semibold';
  if (rating >= 1600) return 'text-blue-400 font-semibold';
  if (rating >= 1400) return 'text-cyan-400 font-semibold';
  if (rating >= 1200) return 'text-emerald-400 font-semibold';
  return 'text-slate-300 font-medium';
}
