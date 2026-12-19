import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  Code2,
  GraduationCap,
  Link2,
  Lock,
  LogIn,
  Mail,
  ShieldCheck,
  User,
  UserPlus,
} from 'lucide-react';
import { api, setAuthToken } from '../services/api';

const ROLES = [
  { id: 'user', label: 'User (Student)', icon: User, desc: 'Mapped to a teacher; see only your own details' },
  { id: 'teacher', label: 'Teacher', icon: GraduationCap, desc: 'View students who selected you' },
  { id: 'admin', label: 'Admin', icon: ShieldCheck, desc: 'Access all users & teachers' },
];

export default function LoginPage({ onAuthenticated }) {
  const [mode, setMode] = useState('login'); // 'login' | 'register'
  const [role, setRole] = useState('user');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [teacherId, setTeacherId] = useState('');

  // Coding profile URLs/usernames captured on Student registration
  const [leetcodeProfile, setLeetcodeProfile] = useState('');
  const [codechefProfile, setCodechefProfile] = useState('');
  const [atcoderProfile, setAtcoderProfile] = useState('');
  const [codeforcesProfile, setCodeforcesProfile] = useState('');

  const [teachers, setTeachers] = useState([]);
  const [loadingTeachers, setLoadingTeachers] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const loadTeachers = async () => {
      setLoadingTeachers(true);
      try {
        const list = await api.getTeachers();
        if (!active) return;
        setTeachers(list);
        if (list.length > 0 && !teacherId) {
          setTeacherId(String(list[0].id));
        }
      } catch {
        // Ignore silent fetch error; shown on submit if needed
      } finally {
        if (active) setLoadingTeachers(false);
      }
    };
    loadTeachers();
    return () => {
      active = false;
    };
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (mode === 'register' && !name.trim()) {
      setError('Please enter your full name.');
      return;
    }

    if (mode === 'register' && role === 'user' && !teacherId) {
      setError('Please select a teacher. If none appear yet, ask your admin to add a teacher first.');
      return;
    }

    setSubmitting(true);
    try {
      let res;
      if (mode === 'register') {
        const payload = {
          name: name.trim(),
          email: email.trim(),
          password,
          role,
          teacher_id: role === 'user' ? Number(teacherId) : null,
        };
        if (role === 'user') {
          payload.leetcode_profile = leetcodeProfile.trim() || null;
          payload.codechef_profile = codechefProfile.trim() || null;
          payload.atcoder_profile = atcoderProfile.trim() || null;
          payload.codeforces_profile = codeforcesProfile.trim() || null;
        }
        res = await api.register(payload);
      } else {
        res = await api.login({
          email: email.trim(),
          password,
          role,
          teacher_id: role === 'user' && teacherId ? Number(teacherId) : null,
        });
      }
      setAuthToken(res.token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err.message || 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#17172B] text-[#F5F5F5] flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-md">
        {/* Branding */}
        <div className="flex flex-col items-center text-center mb-6">
          <div className="w-12 h-12 rounded-2xl bg-[#244D85] border border-[#3677C8]/60 flex items-center justify-center shadow-lg shadow-[#244D85]/35 mb-3">
            <Code2 className="w-6 h-6 text-white" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight">CodeTrack</h1>
          <p className="text-sm text-[#A5AEC4] mt-1">
            AtCoder, Codeforces, CodeChef &amp; LeetCode Progress Tracker
          </p>
        </div>

        {/* Auth Card */}
        <div className="bg-[#1B2545] border border-[#2A355B] rounded-2xl p-6 shadow-2xl shadow-black/30">
          {/* Login / Register Toggle */}
          <div className="grid grid-cols-2 gap-1.5 bg-[#17172B] p-1 rounded-xl border border-[#2A355B] mb-5">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setError('');
              }}
              className={`flex items-center justify-center gap-2 py-2 rounded-lg text-sm font-medium transition ${
                mode === 'login'
                  ? 'bg-[#3677C8] text-white'
                  : 'text-[#A5AEC4] hover:text-white'
              }`}
            >
              <LogIn className="w-4 h-4" />
              Login
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('register');
                setRole('user');
                setError('');
              }}
              className={`flex items-center justify-center gap-2 py-2 rounded-lg text-sm font-medium transition ${
                mode === 'register'
                  ? 'bg-[#3677C8] text-white'
                  : 'text-[#A5AEC4] hover:text-white'
              }`}
            >
              <UserPlus className="w-4 h-4" />
              Register
            </button>
          </div>

          {/* Role Selector (Login only; public signup is strictly for Students) */}
          {mode === 'login' && (
          <div className="mb-4">
            <label className="block text-xs font-medium uppercase tracking-wide text-[#A5AEC4] mb-2">
              Select Role
            </label>
            <div className="grid grid-cols-3 gap-2">
              {ROLES.map((r) => {
                const Icon = r.icon;
                const active = role === r.id;
                return (
                  <button
                    key={r.id}
                    type="button"
                    onClick={() => {
                      setRole(r.id);
                      setError('');
                    }}
                    className={`flex flex-col items-center gap-1.5 p-2.5 rounded-xl border text-center transition ${
                      active
                        ? 'bg-[#244D85]/60 border-[#3677C8] text-white shadow-md shadow-[#3677C8]/15'
                        : 'bg-[#17172B] border-[#2A355B] text-[#A5AEC4] hover:text-white hover:border-[#3677C8]/40'
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                    <span className="text-xs font-semibold leading-tight">{r.label.split(' ')[0]}</span>
                  </button>
                );
              })}
            </div>
            <p className="text-xs text-[#A5AEC4] mt-1.5">
              {ROLES.find((r) => r.id === role)?.desc}
            </p>
          </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <div>
                <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
                  Full Name
                </label>
                <div className="relative">
                  <User className="w-4 h-4 text-[#A5AEC4] absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Enter your full name"
                    className="w-full bg-[#17172B] border border-[#2A355B] rounded-xl pl-9 pr-3 py-2.5 text-sm text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-[#A5AEC4] absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full bg-[#17172B] border border-[#2A355B] rounded-xl pl-9 pr-3 py-2.5 text-sm text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-[#A5AEC4] absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  minLength={mode === 'register' ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={mode === 'register' ? 'Min 8 characters' : 'Enter password'}
                  className="w-full bg-[#17172B] border border-[#2A355B] rounded-xl pl-9 pr-3 py-2.5 text-sm text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
                />
              </div>
            </div>

            {/* Teacher Selection for User Role (required on register, optional on login if already assigned) */}
            {role === 'user' && (
              <div>
                <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
                  Select Teacher{' '}
                  {mode === 'register' ? (
                    <span className="text-rose-400">*</span>
                  ) : (
                    <span className="text-[#6D7794] font-normal">(only needed if unassigned)</span>
                  )}
                </label>
                <div className="relative">
                  <GraduationCap className="w-4 h-4 text-[#A5AEC4] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <select
                    required={mode === 'register'}
                    value={teacherId}
                    onChange={(e) => setTeacherId(e.target.value)}
                    className="w-full bg-[#17172B] border border-[#2A355B] rounded-xl pl-9 pr-3 py-2.5 text-sm text-white focus:outline-none focus:border-[#3677C8]"
                  >
                    <option value="">
                      {loadingTeachers
                        ? 'Loading teachers...'
                        : teachers.length === 0
                        ? 'No teachers registered yet'
                        : '-- Choose your teacher --'}
                    </option>
                    {teachers.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.name} ({t.email})
                      </option>
                    ))}
                  </select>
                </div>
                <p className="text-[11px] text-[#A5AEC4] mt-1">
                  Your student details will be mapped to the selected teacher.
                </p>
              </div>
            )}

            {/* Profile URLs captured during Student Registration */}
            {mode === 'register' && role === 'user' && (
              <div className="pt-2 border-t border-[#2A355B] space-y-3">
                <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-[#A5AEC4]">
                  <Link2 className="w-3.5 h-3.5 text-[#66A3F5]" />
                  Coding Profile URLs / Usernames
                </div>

                <div>
                  <label className="block text-[11px] text-[#A5AEC4] mb-1">
                    LeetCode Profile URL or Username
                  </label>
                  <input
                    type="text"
                    value={leetcodeProfile}
                    onChange={(e) => setLeetcodeProfile(e.target.value)}
                    placeholder="https://leetcode.com/u/username"
                    className="w-full bg-[#17172B] border border-[#2A355B] rounded-xl px-3 py-2 text-xs text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
                  />
                </div>

                <div>
                  <label className="block text-[11px] text-[#A5AEC4] mb-1">
                    CodeChef Profile URL or Username
                  </label>
                  <input
                    type="text"
                    value={codechefProfile}
                    onChange={(e) => setCodechefProfile(e.target.value)}
                    placeholder="https://www.codechef.com/users/username"
                    className="w-full bg-[#17172B] border border-[#2A355B] rounded-xl px-3 py-2 text-xs text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
                  />
                </div>

                <div>
                  <label className="block text-[11px] text-[#A5AEC4] mb-1">
                    AtCoder Profile URL or Username
                  </label>
                  <input
                    type="text"
                    value={atcoderProfile}
                    onChange={(e) => setAtcoderProfile(e.target.value)}
                    placeholder="https://atcoder.jp/users/username"
                    className="w-full bg-[#17172B] border border-[#2A355B] rounded-xl px-3 py-2 text-xs text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
                  />
                </div>

                <div>
                  <label className="block text-[11px] text-[#A5AEC4] mb-1">
                    Codeforces Profile URL or Username
                  </label>
                  <input
                    type="text"
                    value={codeforcesProfile}
                    onChange={(e) => setCodeforcesProfile(e.target.value)}
                    placeholder="https://codeforces.com/profile/handle"
                    className="w-full bg-[#17172B] border border-[#2A355B] rounded-xl px-3 py-2 text-xs text-white placeholder-[#6D7794] focus:outline-none focus:border-[#3677C8]"
                  />
                </div>
              </div>
            )}

            {error && (
              <div className="flex items-start gap-2 bg-rose-500/10 border border-rose-500/40 rounded-xl p-3 text-xs text-rose-200">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-rose-400" />
                <span>{error}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-xl bg-[#3677C8] hover:bg-[#2F68B0] disabled:opacity-60 text-white font-semibold text-sm transition shadow-lg shadow-[#3677C8]/25"
            >
              {submitting
                ? mode === 'login'
                  ? 'Signing in...'
                  : 'Creating account...'
                : mode === 'login'
                ? `Sign in as ${role.charAt(0).toUpperCase() + role.slice(1)}`
                : `Create ${role.charAt(0).toUpperCase() + role.slice(1)} Account`}
            </button>
          </form>

          {/* Admin Setup Note (no test teacher/user accounts) */}
          <div className="mt-5 pt-4 border-t border-[#2A355B]">
            <button
              type="button"
              onClick={() => {
                setMode('login');
                setRole('admin');
                setEmail('admin@codetrack.com');
                setPassword('admin123');
                setError('');
              }}
              className="w-full flex items-center justify-between px-3 py-2 rounded-lg bg-[#17172B] border border-[#2A355B] hover:border-[#3677C8]/60 text-xs transition"
            >
              <span className="font-semibold text-[#F5F5F5]">Admin Login</span>
              <span className="text-[#A5AEC4] font-mono">admin@codetrack.com / admin123</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
