import React, { useEffect, useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, Award, CheckCircle2, Trophy, Users } from 'lucide-react';

export default function AnalyticsDashboard({
  overview,
  leaderboard,
  ratingHistory,
  statsRows,
  targets,
  platformFilter,
  onPlatformFilterChange,
}) {
  const [selectedStudentId, setSelectedStudentId] = useState('all');

  useEffect(() => {
    if (
      selectedStudentId !== 'all' &&
      !statsRows.some((r) => String(r.student.id) === String(selectedStudentId))
    ) {
      setSelectedStudentId('all');
    }
  }, [statsRows, selectedStudentId]);

  const filteredStats = useMemo(() => {
    if (selectedStudentId === 'all') return statsRows;
    return statsRows.filter((r) => String(r.student.id) === String(selectedStudentId));
  }, [statsRows, selectedStudentId]);

  const ratingComparisonData = useMemo(() => {
    return filteredStats.map((r) => ({
      name: r.student.name,
      AtCoder: r.atcoder?.current_rating ?? 0,
      Codeforces: r.codeforces?.current_rating ?? 0,
      CodeChef: r.codechef?.current_rating ?? 0,
      LeetCode: r.leetcode?.current_rating ?? 0,
    }));
  }, [filteredStats]);

  const ratingProgressionData = useMemo(() => {
    const filtered = ratingHistory.filter((item) => {
      const matchStudent =
        selectedStudentId === 'all' || String(item.student_id) === String(selectedStudentId);
      const matchPlatform = platformFilter === 'all' || item.platform === platformFilter;
      return matchStudent && matchPlatform;
    });
    return filtered.slice(-40).map((item) => ({
      date: item.contest_date.slice(0, 10),
      contest: item.contest_name,
      student: item.student_name,
      platform: item.platform,
      atcoderRating: item.platform === 'atcoder' ? item.new_rating : null,
      codeforcesRating: item.platform === 'codeforces' ? item.new_rating : null,
    }));
  }, [ratingHistory, selectedStudentId, platformFilter]);

  const difficultyChartData = useMemo(() => {
    const acData = (overview?.atcoder_difficulty_totals || []).map((d) => ({
      bucket: `AC ${d.difficulty}`,
      Solved: d.solved,
    }));
    const cfData = (overview?.codeforces_difficulty_totals || []).map((d) => ({
      bucket: `CF ${d.difficulty}`,
      Solved: d.solved,
    }));
    if (platformFilter === 'atcoder') return acData;
    if (platformFilter === 'codeforces') return cfData;
    if (platformFilter === 'codechef' || platformFilter === 'leetcode') return [];
    return [...acData, ...cfData];
  }, [overview, platformFilter]);

  const targetCompletionData = useMemo(() => {
    const byStudent = {};
    targets.forEach((t) => {
      if (platformFilter !== 'all' && t.platform !== platformFilter) return;
      if (selectedStudentId !== 'all' && String(t.student_id) !== String(selectedStudentId)) return;
      if (!byStudent[t.student_name]) {
        byStudent[t.student_name] = { name: t.student_name, totalPct: 0, count: 0, achieved: 0 };
      }
      byStudent[t.student_name].totalPct += t.completion_pct;
      byStudent[t.student_name].count += 1;
      if (t.status === 'achieved') byStudent[t.student_name].achieved += 1;
    });
    return Object.values(byStudent).map((s) => ({
      name: s.name,
      Completion: s.count ? Math.round((s.totalPct / s.count) * 10) / 10 : 0,
      Achieved: s.achieved,
    }));
  }, [targets, platformFilter, selectedStudentId]);

  const kpis = [
    { label: 'Total Students', value: overview?.total_students ?? 0, icon: Users, color: 'text-[#3677C8]' },
    { label: 'AtCoder Users', value: overview?.total_atcoder_users ?? 0, icon: Award, color: 'text-[#7DD3FC]' },
    { label: 'Codeforces Users', value: overview?.total_codeforces_users ?? 0, icon: Activity, color: 'text-[#93C5FD]' },
    { label: 'Total Solved', value: overview?.total_solved_problems ?? 0, icon: CheckCircle2, color: 'text-[#22C55E]' },
    { label: 'Highest CF Rating', value: overview?.highest_codeforces_rating ?? 'N/A', icon: Trophy, color: 'text-[#F59E0B]' },
    { label: 'Highest AC Rating', value: overview?.highest_atcoder_rating ?? 'N/A', icon: Trophy, color: 'text-[#7DD3FC]' },
    { label: 'Average Rating', value: overview?.average_rating ?? 'N/A', icon: Activity, color: 'text-[#F5F5F5]' },
    { label: 'Contest Participations', value: overview?.total_contest_participations ?? 0, icon: Award, color: 'text-[#A5AEC4]' },
  ];

  return (
    <section className="space-y-5">
      {/* Header & Filters */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#F5F5F5]">Analytics Dashboard</h2>
          <p className="text-xs text-[#A5AEC4]">
            Live metrics, rating progression, difficulty breakdown, and leaderboard from stored records
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={platformFilter}
            onChange={(e) => onPlatformFilterChange(e.target.value)}
            className="rounded-xl bg-[#1B2545] border border-[#2A355B] px-3 py-2 text-xs sm:text-sm text-[#F5F5F5] focus:outline-none focus:border-[#3677C8]"
          >
            <option value="all">All Platforms</option>
            <option value="atcoder">AtCoder Only</option>
            <option value="codeforces">Codeforces Only</option>
            <option value="codechef">CodeChef Only</option>
            <option value="leetcode">LeetCode Only</option>
          </select>

          <select
            value={selectedStudentId}
            onChange={(e) => setSelectedStudentId(e.target.value)}
            className="rounded-xl bg-[#1B2545] border border-[#2A355B] px-3 py-2 text-xs sm:text-sm text-[#F5F5F5] focus:outline-none focus:border-[#3677C8]"
          >
            <option value="all">All Students</option>
            {statsRows.map((r) => (
              <option key={r.student.id} value={r.student.id}>
                {r.student.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* KPI Summary Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className="rounded-xl bg-[#1B2545] border border-[#2A355B] p-3.5 flex flex-col justify-between gap-2"
            >
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-medium text-[#A5AEC4]">{kpi.label}</span>
                <Icon className={`w-4 h-4 ${kpi.color}`} />
              </div>
              <div className="text-lg font-bold text-[#F5F5F5]">{kpi.value}</div>
            </div>
          );
        })}
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* 1. Rating Comparison */}
        <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-4 sm:p-5">
          <h3 className="text-sm font-semibold text-[#F5F5F5] mb-3">Rating Comparison</h3>
          {ratingComparisonData.length === 0 ? (
            <p className="text-xs text-[#A5AEC4] py-12 text-center">No student rating data available yet.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={ratingComparisonData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2A355B" />
                  <XAxis dataKey="name" stroke="#A5AEC4" fontSize={11} />
                  <YAxis stroke="#A5AEC4" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#17172B',
                      borderColor: '#2A355B',
                      borderRadius: '10px',
                      color: '#F5F5F5',
                    }}
                  />
                  <Legend />
                  {(platformFilter === 'all' || platformFilter === 'atcoder') && (
                    <Bar dataKey="AtCoder" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                  )}
                  {(platformFilter === 'all' || platformFilter === 'codeforces') && (
                    <Bar dataKey="Codeforces" fill="#3677C8" radius={[4, 4, 0, 0]} />
                  )}
                  {(platformFilter === 'all' || platformFilter === 'codechef') && (
                    <Bar dataKey="CodeChef" fill="#FDBA74" radius={[4, 4, 0, 0]} />
                  )}
                  {(platformFilter === 'all' || platformFilter === 'leetcode') && (
                    <Bar dataKey="LeetCode" fill="#FDE047" radius={[4, 4, 0, 0]} />
                  )}
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 2. Individual Rating Progression */}
        <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-4 sm:p-5">
          <h3 className="text-sm font-semibold text-[#F5F5F5] mb-3">
            Rating Progression ({selectedStudentId === 'all' ? 'Recent Contests' : 'Selected Student'})
          </h3>
          {ratingProgressionData.length === 0 ? (
            <p className="text-xs text-[#A5AEC4] py-12 text-center">
              Fetch statistics to populate contest rating history.
            </p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={ratingProgressionData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2A355B" />
                  <XAxis dataKey="date" stroke="#A5AEC4" fontSize={11} />
                  <YAxis stroke="#A5AEC4" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#17172B',
                      borderColor: '#2A355B',
                      borderRadius: '10px',
                      color: '#F5F5F5',
                    }}
                    formatter={(val, _name, props) => [
                      `${val} (${props.payload.student} · ${props.payload.platform})`,
                      props.payload.contest,
                    ]}
                  />
                  <Legend />
                  {(platformFilter === 'all' || platformFilter === 'atcoder') && (
                    <Line
                      type="monotone"
                      dataKey="atcoderRating"
                      name="AtCoder"
                      stroke="#38BDF8"
                      strokeWidth={selectedStudentId === 'all' ? 0 : 2}
                      dot={{ r: 3, fill: '#38BDF8' }}
                      connectNulls={selectedStudentId !== 'all'}
                    />
                  )}
                  {(platformFilter === 'all' || platformFilter === 'codeforces') && (
                    <Line
                      type="monotone"
                      dataKey="codeforcesRating"
                      name="Codeforces"
                      stroke="#22C55E"
                      strokeWidth={selectedStudentId === 'all' ? 0 : 2}
                      dot={{ r: 3, fill: '#22C55E' }}
                      connectNulls={selectedStudentId !== 'all'}
                    />
                  )}
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 3. Problems Solved by Difficulty */}
        <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-4 sm:p-5">
          <h3 className="text-sm font-semibold text-[#F5F5F5] mb-3">Problems Solved by Difficulty</h3>
          {difficultyChartData.length === 0 ? (
            <p className="text-xs text-[#A5AEC4] py-12 text-center">No difficulty data available yet.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={difficultyChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2A355B" />
                  <XAxis dataKey="bucket" stroke="#A5AEC4" fontSize={10} />
                  <YAxis stroke="#A5AEC4" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#17172B',
                      borderColor: '#2A355B',
                      borderRadius: '10px',
                      color: '#F5F5F5',
                    }}
                  />
                  <Bar dataKey="Solved" fill="#3677C8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* 4. Target Completion */}
        <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-4 sm:p-5">
          <h3 className="text-sm font-semibold text-[#F5F5F5] mb-3">Target Completion (%)</h3>
          {targetCompletionData.length === 0 ? (
            <p className="text-xs text-[#A5AEC4] py-12 text-center">No targets configured yet.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={targetCompletionData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2A355B" />
                  <XAxis dataKey="name" stroke="#A5AEC4" fontSize={11} />
                  <YAxis domain={[0, 100]} stroke="#A5AEC4" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#17172B',
                      borderColor: '#2A355B',
                      borderRadius: '10px',
                      color: '#F5F5F5',
                    }}
                  />
                  <Bar dataKey="Completion" fill="#22C55E" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* 5. Student Leaderboard */}
      <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-4 sm:p-5">
        <h3 className="text-sm font-semibold text-[#F5F5F5] mb-3">Student Leaderboard</h3>
        {leaderboard.length === 0 ? (
          <p className="text-xs text-[#A5AEC4]">Add students and fetch stats to view the leaderboard.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase text-[#A5AEC4] border-b border-[#2A355B]">
                <tr>
                  <th className="py-2 px-3">Rank</th>
                  <th className="py-2 px-3">Student</th>
                  <th className="py-2 px-3 text-right">AC Rating</th>
                  <th className="py-2 px-3 text-right">CF Rating</th>
                  <th className="py-2 px-3 text-right">CC Rating</th>
                  <th className="py-2 px-3 text-right">LC Rating</th>
                  <th className="py-2 px-3 text-right">AC Solved</th>
                  <th className="py-2 px-3 text-right">CF Solved</th>
                  <th className="py-2 px-3 text-right">CC Solved</th>
                  <th className="py-2 px-3 text-right">LC Solved</th>
                  <th className="py-2 px-3 text-right">Total Solved</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#253056]">
                {leaderboard.map((row) => (
                  <tr key={row.student_id} className="hover:bg-[#222F57]/50">
                    <td className="py-2 px-3 font-semibold text-[#F59E0B]">#{row.rank}</td>
                    <td className="py-2 px-3 font-medium text-[#F5F5F5]">{row.name}</td>
                    <td className="py-2 px-3 text-right text-[#A5AEC4]">{row.atcoder_rating ?? 'N/A'}</td>
                    <td className="py-2 px-3 text-right text-[#A5AEC4]">{row.codeforces_rating ?? 'N/A'}</td>
                    <td className="py-2 px-3 text-right text-[#A5AEC4]">{row.codechef_rating ?? 'N/A'}</td>
                    <td className="py-2 px-3 text-right text-[#A5AEC4]">{row.leetcode_rating ?? 'N/A'}</td>
                    <td className="py-2 px-3 text-right text-[#7DD3FC]">{row.atcoder_solved}</td>
                    <td className="py-2 px-3 text-right text-[#93C5FD]">{row.codeforces_solved}</td>
                    <td className="py-2 px-3 text-right text-[#FDBA74]">{row.codechef_solved ?? 0}</td>
                    <td className="py-2 px-3 text-right text-[#FDE047]">{row.leetcode_solved ?? 0}</td>
                    <td className="py-2 px-3 text-right font-bold text-[#22C55E]">{row.total_solved}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
