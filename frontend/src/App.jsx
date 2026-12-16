import React, { useCallback, useEffect, useMemo, useState } from 'react';
import DashboardLayout from './layouts/DashboardLayout';
import StudentModal from './components/StudentModal';
import EditStatsModal from './components/EditStatsModal';
import UserProfilesPage from './pages/UserProfilesPage';
import ExportExcelPage from './pages/ExportExcelPage';
import ViewTargetsPage from './pages/ViewTargetsPage';
import { api } from './services/api';

export default function App() {
  const [activeTab, setActiveTab] = useState('profiles');
  const [students, setStudents] = useState([]);
  const [statsRows, setStatsRows] = useState([]);
  const [targets, setTargets] = useState([]);
  const [overview, setOverview] = useState(null);
  const [leaderboard, setLeaderboard] = useState([]);
  const [ratingHistory, setRatingHistory] = useState([]);

  const [searchTerm, setSearchTerm] = useState('');
  const [selectedIds, setSelectedIds] = useState([]);
  const [platformFilter, setPlatformFilter] = useState('all');

  const [isLoading, setIsLoading] = useState(true);
  const [isFetching, setIsFetching] = useState(false);
  const [generatedAt, setGeneratedAt] = useState(null);
  const [fetchErrors, setFetchErrors] = useState([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingStudent, setEditingStudent] = useState(null);
  const [isSavingStudent, setIsSavingStudent] = useState(false);
  const [statsModalOpen, setStatsModalOpen] = useState(false);
  const [editingStatsRow, setEditingStatsRow] = useState(null);
  const [isSavingStats, setIsSavingStats] = useState(false);

  const loadAnalytics = useCallback(async (platform = platformFilter) => {
    const p = platform === 'all' ? '' : platform;
    const [ov, lb, rh] = await Promise.all([
      api.getAnalyticsOverview(p),
      api.getLeaderboard(p),
      api.getRatingHistory({ platform: p || undefined }),
    ]);
    setOverview(ov);
    setLeaderboard(lb);
    setRatingHistory(rh);
  }, [platformFilter]);

  const loadAllData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [studs, stats, targs] = await Promise.all([
        api.getStudents(),
        api.getStats(),
        api.getTargets(),
      ]);
      setStudents(studs);
      setStatsRows(stats);
      setTargets(targs);
      setSelectedIds((prev) => {
        if (prev.length === 0 && studs.length > 0) {
          return studs.filter((s) => s.is_active).map((s) => s.id);
        }
        const validSet = new Set(studs.map((s) => s.id));
        return prev.filter((id) => validSet.has(id));
      });
      await loadAnalytics();
    } finally {
      setIsLoading(false);
    }
  }, [loadAnalytics]);

  useEffect(() => {
    loadAllData();
  }, [loadAllData]);

  useEffect(() => {
    loadAnalytics(platformFilter);
  }, [platformFilter, loadAnalytics]);

  const filteredStatsRows = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    if (!q) return statsRows;
    return statsRows.filter(({ student }) => {
      return (
        student.name.toLowerCase().includes(q) ||
        (student.atcoder_username || '').toLowerCase().includes(q) ||
        (student.codeforces_username || '').toLowerCase().includes(q)
      );
    });
  }, [statsRows, searchTerm]);

  const targetsByStudent = useMemo(() => {
    const map = {};
    targets.forEach((t) => {
      if (!map[t.student_id]) map[t.student_id] = {};
      map[t.student_id][`${t.platform}:${t.difficulty}`] = t.target_count;
    });
    return map;
  }, [targets]);

  const handleToggleSelect = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleSelectAll = () => {
    setSelectedIds(students.map((s) => s.id));
  };

  const handleDeselectAll = () => {
    setSelectedIds([]);
  };

  const handleOpenAddModal = () => {
    setEditingStudent(null);
    setModalOpen(true);
  };

  const handleOpenEditStatsModal = (row) => {
    setEditingStatsRow(row);
    setStatsModalOpen(true);
  };

  const handleSaveManualStats = async (studentId, payload) => {
    setIsSavingStats(true);
    try {
      await api.updateStats(studentId, payload);
      await loadAllData();
    } finally {
      setIsSavingStats(false);
    }
  };

  const handleOpenEditModal = (student) => {
    setEditingStudent(student);
    setModalOpen(true);
  };

  const handleSaveStudent = async (payload) => {
    setIsSavingStudent(true);
    try {
      if (editingStudent) {
        await api.updateStudent(editingStudent.id, payload);
      } else {
        const created = await api.createStudent(payload);
        setSelectedIds((prev) => [...prev, created.id]);
      }
      await loadAllData();
    } finally {
      setIsSavingStudent(false);
    }
  };

  const handleDeleteStudent = async (student) => {
    if (!window.confirm(`Delete "${student.name}" and all their stored statistics?`)) return;
    await api.deleteStudent(student.id);
    setSelectedIds((prev) => prev.filter((id) => id !== student.id));
    await loadAllData();
  };

  const handleFetchStats = async (forceRefresh = true) => {
    if (selectedIds.length === 0) return;
    setIsFetching(true);
    setFetchErrors([]);
    try {
      const res = await api.fetchStats(selectedIds, forceRefresh);
      setGeneratedAt(res.generated_at);

      const errs = [];
      res.results.forEach((r) => {
        if (!r.atcoder_ok && r.atcoder_error) {
          errs.push(`${r.student_name} (AtCoder): ${r.atcoder_error}`);
        }
        if (!r.codeforces_ok && r.codeforces_error) {
          errs.push(`${r.student_name} (Codeforces): ${r.codeforces_error}`);
        }
      });
      setFetchErrors(errs);

      await loadAllData();
    } catch (err) {
      setFetchErrors([err.message || 'Failed to fetch statistics.']);
    } finally {
      setIsFetching(false);
    }
  };

  const handleRefreshTargets = async () => {
    const [targs] = await Promise.all([api.getTargets(), loadAnalytics()]);
    setTargets(targs);
  };

  return (
    <DashboardLayout activeTab={activeTab} onTabChange={setActiveTab}>
      {activeTab === 'profiles' && (
        <UserProfilesPage
          students={students}
          filteredStatsRows={filteredStatsRows}
          searchTerm={searchTerm}
          onSearchChange={setSearchTerm}
          selectedIds={selectedIds}
          onToggleSelect={handleToggleSelect}
          onSelectAll={handleSelectAll}
          onDeselectAll={handleDeselectAll}
          onAddStudent={handleOpenAddModal}
          onEditStudent={handleOpenEditModal}
          onEditStats={handleOpenEditStatsModal}
          onDeleteStudent={handleDeleteStudent}
          onFetchStats={handleFetchStats}
          isFetching={isFetching}
          isLoading={isLoading}
          generatedAt={generatedAt}
          fetchErrors={fetchErrors}
          targetsByStudent={targetsByStudent}
          overview={overview}
          leaderboard={leaderboard}
          ratingHistory={ratingHistory}
          targets={targets}
          platformFilter={platformFilter}
          onPlatformFilterChange={setPlatformFilter}
        />
      )}

      {activeTab === 'export' && (
        <ExportExcelPage students={students} selectedIds={selectedIds} />
      )}

      {activeTab === 'targets' && (
        <ViewTargetsPage
          students={students}
          selectedIds={selectedIds}
          targets={targets}
          onRefreshTargets={handleRefreshTargets}
        />
      )}

      <EditStatsModal
        isOpen={statsModalOpen}
        onClose={() => setStatsModalOpen(false)}
        onSave={handleSaveManualStats}
        studentRow={editingStatsRow}
        isSaving={isSavingStats}
      />

      <StudentModal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        onSave={handleSaveStudent}
        initialStudent={editingStudent}
        isSaving={isSavingStudent}
      />
    </DashboardLayout>
  );
}
