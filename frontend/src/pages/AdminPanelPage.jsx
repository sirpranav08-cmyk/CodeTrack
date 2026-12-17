import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  GraduationCap,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
  Users,
} from 'lucide-react';
import { api } from '../services/api';

export default function AdminPanelPage({ onMappingUpdated }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [savingId, setSavingId] = useState(null);
  const [statusMsg, setStatusMsg] = useState('');

  // Add Teacher form state
  const [teacherName, setTeacherName] = useState('');
  const [teacherEmail, setTeacherEmail] = useState('');
  const [teacherPassword, setTeacherPassword] = useState('');
  const [creatingTeacher, setCreatingTeacher] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const list = await api.getAllUsers();
      setUsers(list);
    } catch (err) {
      setError(err.message || 'Failed to load users and teachers.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const teachers = users.filter((u) => u.role === 'teacher');
  const students = users.filter((u) => u.role === 'user');
  const admins = users.filter((u) => u.role === 'admin');

  const handleAddTeacher = async (e) => {
    e.preventDefault();
    setError('');
    setStatusMsg('');
    setCreatingTeacher(true);
    try {
      await api.createTeacher({
        name: teacherName.trim(),
        email: teacherEmail.trim(),
        password: teacherPassword,
      });
      setTeacherName('');
      setTeacherEmail('');
      setTeacherPassword('');
      setStatusMsg('New teacher account created.');
      await loadUsers();
    } catch (err) {
      setError(err.message || 'Could not create teacher.');
    } finally {
      setCreatingTeacher(false);
    }
  };

  const handleDeleteTeacher = async (teacher) => {
    if (
      !window.confirm(
        `Remove teacher "${teacher.name}"? Any mapped users and students will be unassigned.`
      )
    ) {
      return;
    }
    setError('');
    setStatusMsg('');
    try {
      await api.deleteTeacher(teacher.id);
      setStatusMsg(`Removed teacher "${teacher.name}".`);
      await loadUsers();
      if (onMappingUpdated) {
        await onMappingUpdated();
      }
    } catch (err) {
      setError(err.message || 'Could not delete teacher.');
    }
  };

  const handleDeleteUser = async (user) => {
    if (
      !window.confirm(
        `Delete user "${user.name}" (${user.email})? This will also remove their linked student profile.`
      )
    ) {
      return;
    }
    setError('');
    setStatusMsg('');
    try {
      await api.deleteUser(user.id);
      setStatusMsg(`Deleted user "${user.name}".`);
      await loadUsers();
      if (onMappingUpdated) {
        await onMappingUpdated();
      }
    } catch (err) {
      setError(err.message || 'Could not delete user.');
    }
  };

  const handleAssignTeacher = async (userId, teacherIdStr) => {
    setSavingId(userId);
    setError('');
    setStatusMsg('');
    try {
      const tid = teacherIdStr ? Number(teacherIdStr) : null;
      await api.assignTeacher(userId, tid);
      setStatusMsg('Teacher mapping updated.');
      await loadUsers();
      if (onMappingUpdated) {
        await onMappingUpdated();
      }
    } catch (err) {
      setError(err.message || 'Could not update teacher mapping.');
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header & Summary */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-[#3677C8]" />
            Admin Access Panel
          </h2>
          <p className="text-sm text-[#A5AEC4] mt-0.5">
            Add or manage multiple teachers, view all users, and reassign users to teachers.
          </p>
        </div>
        <button
          type="button"
          onClick={loadUsers}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#1B2545] border border-[#2A355B] hover:border-[#3677C8] text-sm font-medium transition disabled:opacity-60"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-[#1B2545] border border-[#2A355B] rounded-2xl p-4 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-amber-500/15 border border-amber-500/30 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-amber-400" />
          </div>
          <div>
            <p className="text-xs text-[#A5AEC4]">Admins</p>
            <p className="text-2xl font-bold">{admins.length}</p>
          </div>
        </div>
        <div className="bg-[#1B2545] border border-[#2A355B] rounded-2xl p-4 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center">
            <GraduationCap className="w-5 h-5 text-emerald-400" />
          </div>
          <div>
            <p className="text-xs text-[#A5AEC4]">Teachers</p>
            <p className="text-2xl font-bold">{teachers.length}</p>
          </div>
        </div>
        <div className="bg-[#1B2545] border border-[#2A355B] rounded-2xl p-4 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#3677C8]/20 border border-[#3677C8]/40 flex items-center justify-center">
            <Users className="w-5 h-5 text-[#66A3F5]" />
          </div>
          <div>
            <p className="text-xs text-[#A5AEC4]">Registered Users</p>
            <p className="text-2xl font-bold">{students.length}</p>
          </div>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 bg-rose-500/10 border border-rose-500/40 rounded-xl p-3 text-sm text-rose-200">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {statusMsg && (
        <div className="flex items-center gap-2 bg-emerald-500/10 border border-emerald-500/40 rounded-xl p-3 text-sm text-emerald-200">
          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
          <span>{statusMsg}</span>
        </div>
      )}

      {/* Add Teacher Form */}
      <div className="bg-[#1B2545] border border-[#2A355B] rounded-2xl p-5">
        <div className="flex items-center gap-2 mb-3">
          <Plus className="w-4 h-4 text-emerald-400" />
          <h3 className="font-semibold text-sm">Add New Teacher</h3>
        </div>
        <form onSubmit={handleAddTeacher} className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <input
            type="text"
            required
            value={teacherName}
            onChange={(e) => setTeacherName(e.target.value)}
            placeholder="Teacher Name"
            className="bg-[#17172B] border border-[#2A355B] rounded-xl px-3 py-2 text-sm text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
          />
          <input
            type="email"
            required
            value={teacherEmail}
            onChange={(e) => setTeacherEmail(e.target.value)}
            placeholder="teacher@example.com"
            className="bg-[#17172B] border border-[#2A355B] rounded-xl px-3 py-2 text-sm text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
          />
          <input
            type="password"
            required
            minLength={8}
            value={teacherPassword}
            onChange={(e) => setTeacherPassword(e.target.value)}
            placeholder="Password (min 8 chars)"
            className="bg-[#17172B] border border-[#2A355B] rounded-xl px-3 py-2 text-sm text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
          />
          <button
            type="submit"
            disabled={creatingTeacher}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white text-sm font-semibold transition"
          >
            <Plus className="w-4 h-4" />
            {creatingTeacher ? 'Adding...' : 'Add Teacher'}
          </button>
        </form>
      </div>

      {/* Teachers Table */}
      <div className="bg-[#1B2545] border border-[#2A355B] rounded-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-[#2A355B] flex items-center gap-2">
          <GraduationCap className="w-4 h-4 text-emerald-400" />
          <h3 className="font-semibold text-sm">Teachers ({teachers.length})</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#17172B] text-[#A5AEC4] text-xs uppercase">
              <tr>
                <th className="px-5 py-3">Name</th>
                <th className="px-5 py-3">Email</th>
                <th className="px-5 py-3 text-right">Mapped Users</th>
                <th className="px-5 py-3 text-right">Mapped Students</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#2A355B]">
              {teachers.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-5 py-6 text-center text-[#A5AEC4]">
                    {loading ? 'Loading teachers...' : 'No teachers registered yet.'}
                  </td>
                </tr>
              ) : (
                teachers.map((t) => {
                  const mappedUsers = students.filter((u) => u.teacher_id === t.id).length;
                  return (
                    <tr key={t.id} className="hover:bg-[#17172B]/50">
                      <td className="px-5 py-3 font-medium text-white">{t.name}</td>
                      <td className="px-5 py-3 text-[#A5AEC4]">{t.email}</td>
                      <td className="px-5 py-3 text-right font-semibold text-[#66A3F5]">
                        {mappedUsers}
                      </td>
                      <td className="px-5 py-3 text-right font-semibold text-emerald-400">
                        {t.student_count}
                      </td>
                      <td className="px-5 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => handleDeleteTeacher(t)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-rose-300 hover:bg-rose-500/15 border border-transparent hover:border-rose-500/30 transition"
                          title="Delete teacher"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Remove
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* All Users Table with Teacher Assignment */}
      <div className="bg-[#1B2545] border border-[#2A355B] rounded-2xl overflow-hidden">
        <div className="px-5 py-4 border-b border-[#2A355B] flex items-center gap-2">
          <Users className="w-4 h-4 text-[#66A3F5]" />
          <h3 className="font-semibold text-sm">All Users &amp; Teacher Mapping ({users.length})</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-[#17172B] text-[#A5AEC4] text-xs uppercase">
              <tr>
                <th className="px-5 py-3">Name</th>
                <th className="px-5 py-3">Email</th>
                <th className="px-5 py-3">Role</th>
                <th className="px-5 py-3">Assigned Teacher</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#2A355B]">
              {users.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-5 py-6 text-center text-[#A5AEC4]">
                    {loading ? 'Loading users...' : 'No accounts found.'}
                  </td>
                </tr>
              ) : (
                users.map((u) => (
                  <tr key={u.id} className="hover:bg-[#17172B]/50">
                    <td className="px-5 py-3 font-medium text-white">{u.name}</td>
                    <td className="px-5 py-3 text-[#A5AEC4]">{u.email}</td>
                    <td className="px-5 py-3">
                      <span
                        className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize border ${
                          u.role === 'admin'
                            ? 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                            : u.role === 'teacher'
                            ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                            : 'bg-[#3677C8]/20 text-[#89B9FA] border-[#3677C8]/40'
                        }`}
                      >
                        {u.role}
                      </span>
                    </td>
                    <td className="px-5 py-3">
                      {u.role === 'user' ? (
                        <select
                          value={u.teacher_id || ''}
                          disabled={savingId === u.id}
                          onChange={(e) => handleAssignTeacher(u.id, e.target.value)}
                          className="bg-[#17172B] border border-[#2A355B] rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-[#3677C8] disabled:opacity-60"
                        >
                          <option value="">-- Unassigned --</option>
                          {teachers.map((t) => (
                            <option key={t.id} value={t.id}>
                              {t.name}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <span className="text-xs text-[#6D7794]">—</span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-right">
                      {u.role !== 'admin' ? (
                        <button
                          type="button"
                          onClick={() => handleDeleteUser(u)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-rose-300 hover:bg-rose-500/15 border border-transparent hover:border-rose-500/30 transition"
                          title="Delete user"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Delete
                        </button>
                      ) : (
                        <span className="text-xs text-[#6D7794]">—</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
