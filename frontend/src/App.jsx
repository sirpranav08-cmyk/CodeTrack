import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import DashboardLayout from './layouts/DashboardLayout';
import LoginPage from './components/LoginPage';
import StudentModal from './components/StudentModal';
import ImportStudentsModal from './components/ImportStudentsModal';
import EditStatsModal from './components/EditStatsModal';
import UserProfilesPage from './pages/UserProfilesPage';
import ExportExcelPage from './pages/ExportExcelPage';
import ViewTargetsPage from './pages/ViewTargetsPage';
import AdminPanelPage from './pages/AdminPanelPage';
import { api, getAuthToken, setAuthToken } from './services/api';

export default function App() {
  const [currentUser, setCurrentUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);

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
  const [pageError, setPageError] = useState('');

  const platformFilterRef = useRef(platformFilter);
  useEffect(() => {
    platformFilterRef.current = platformFilter;
  }, [platformFilter]);

  const [modalOpen, setModalOpen] = useState(false);
  const [importModalOpen, setImportModalOpen] = useState(false);
  const [editingStudent, setEditingStudent] = useState(null);
  const [isSavingStudent, setIsSavingStudent] = useState(false);
  const [statsModalOpen, setStatsModalOpen] = useState(false);
  const [editingStatsRow, setEditingStatsRow] = useState(null);
  const [isSavingStats, setIsSavingStats] = useState(false);

  // Restore saved session on mount
  useEffect(() => {
    let active = true;
    const restoreSession = async () => {
      const token = getAuthToken();
      if (!token) {
        if (active) setAuthChecking(false);
        return;
      }
      try {
        const me = await api.getMe();
        if (active) setCurrentUser(me);
      } catch {
        setAuthToken('');
        if (active) setCurrentUser(null);
      } finally {
        if (active) setAuthChecking(false);
      }
    };
    restoreSession();
    return () => {
      active = false;
    };
  }, []);

  const loadAnalytics = useCallback(async (platform = platformFilterRef.current) => {
    const p = platform === 'all' ? '' : platform;
    const [ov, lb, rh] = await Promise.all([
      api.getAnalyticsOverview(p),
      api.getLeaderboard(p),
      api.getRatingHistory({ platform: p || undefined }),
    ]);
    setOverview(ov);
    setLeaderboard(lb);
    setRatingHistory(rh);
  }, []);

  const loadAllData = useCallback(async ({ silent = false } = {}) => {
    if (!currentUser) return;
    if (!silent) setIsLoading(true);
    setPageError('');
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
      await loadAnalytics(platformFilterRef.current);
    } catch (err) {
      setPageError(err.message || 'Failed to load dashboard data.');
    } finally {
      if (!silent) setIsLoading(false);
    }
  }, [currentUser, loadAnalytics]);

  useEffect(() => {
    if (currentUser) {
      loadAllData();
    }
  }, [currentUser, loadAllData]);

  const didMountFilterRef = useRef(false);
  useEffect(() => {
    if (!currentUser) {
      didMountFilterRef.current = false;
      return;
    }
    if (!didMountFilterRef.current) {
      didMountFilterRef.current = true;
      return;
    }
    loadAnalytics(platformFilter).catch((err) => {
      setPageError(err.message || 'Failed to refresh analytics.');
    });
  }, [currentUser, platformFilter, loadAnalytics]);

  const handleAuthenticated = (user) => {
    setCurrentUser(user);
    setActiveTab('profiles');
    setSelectedIds([]);
    setPageError('');
  };

  const handleLogout = useCallback(() => {
    setAuthToken('');
    setCurrentUser(null);
    setStudents([]);
    setStatsRows([]);
    setTargets([]);
    setOverview(null);
    setLeaderboard([]);
    setRatingHistory([]);
    setSelectedIds([]);
    setSearchTerm('');
    setPlatformFilter('all');
    setGeneratedAt(null);
    setFetchErrors([]);
    setPageError('');
    setModalOpen(false);
    setImportModalOpen(false);
    setStatsModalOpen(false);
    setEditingStudent(null);
    setEditingStatsRow(null);
    setActiveTab('profiles');
  }, []);

  useEffect(() => {
    const onUnauthorized = () => {
      handleLogout();
    };
    window.addEventListener('codetrack:unauthorized', onUnauthorized);
    return () => window.removeEventListener('codetrack:unauthorized', onUnauthorized);
  }, [handleLogout]);

  const filteredStatsRows = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    if (!q) return statsRows;
    return statsRows.filter(({ student }) => {
      return (
        student.name.toLowerCase().includes(q) ||
        (student.atcoder_username || '').toLowerCase().includes(q) ||
        (student.codeforces_username || '').toLowerCase().includes(q) ||
        (student.codechef_username || '').toLowerCase().includes(q) ||
        (student.leetcode_username || '').toLowerCase().includes(q)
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

  const handleImportStudents = async (file) => {
    const res = await api.importStudents(file);
    if (res.imported_students?.length > 0) {
      const newIds = res.imported_students.map((s) => s.id);
      setSelectedIds((prev) => Array.from(new Set([...prev, ...newIds])));
    }
    await loadAllData();
    return res;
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
    setPageError('');
    try {
      await api.deleteStudent(student.id);
      setSelectedIds((prev) => prev.filter((id) => id !== student.id));
      await loadAllData({ silent: true });
    } catch (err) {
      setPageError(err.message || 'Failed to delete student.');
    }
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
        if (!r.codechef_ok && r.codechef_error) {
          errs.push(`${r.student_name} (CodeChef): ${r.codechef_error}`);
        }
        if (!r.leetcode_ok && r.leetcode_error) {
          errs.push(`${r.student_name} (LeetCode): ${r.leetcode_error}`);
        }
      });
      setFetchErrors(errs);

      await loadAllData({ silent: true });
    } catch (err) {
      setFetchErrors([err.message || 'Failed to fetch statistics.']);
    } finally {
      setIsFetching(false);
    }
  };

  const handleRefreshTargets = async () => {
    setPageError('');
    try {
      const [targs] = await Promise.all([api.getTargets(), loadAnalytics(platformFilterRef.current)]);
      setTargets(targs);
    } catch (err) {
      setPageError(err.message || 'Failed to refresh targets.');
    }
  };

  if (authChecking) {
    return (
      <div className="min-h-screen bg-[#17172B] text-[#A5AEC4] flex items-center justify-center text-sm">
        Checking session...
      </div>
    );
  }

  if (!currentUser) {
    return <LoginPage onAuthenticated={handleAuthenticated} />;
  }

  return (
    <DashboardLayout
      activeTab={activeTab}
      onTabChange={setActiveTab}
      currentUser={currentUser}
      onLogout={handleLogout}
    >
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
          onImportSheet={() => setImportModalOpen(true)}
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
          currentUserRole={currentUser.role}
          pageError={pageError}
          onDismissError={() => setPageError('')}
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

      {activeTab === 'admin' && currentUser.role === 'admin' && (
        <AdminPanelPage onMappingUpdated={loadAllData} />
      )}

      <EditStatsModal
        isOpen={statsModalOpen}
        onClose={() => setStatsModalOpen(false)}
        onSave={handleSaveManualStats}
        studentRow={editingStatsRow}
        isSaving={isSavingStats}
      />

      <ImportStudentsModal
        isOpen={importModalOpen}
        onClose={() => setImportModalOpen(false)}
        onImport={handleImportStudents}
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
