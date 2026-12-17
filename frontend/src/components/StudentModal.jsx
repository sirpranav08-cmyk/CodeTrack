import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';

export default function StudentModal({ isOpen, onClose, onSave, initialStudent = null, isSaving = false }) {
  const [name, setName] = useState('');
  const [atcoderUsername, setAtcoderUsername] = useState('');
  const [codeforcesUsername, setCodeforcesUsername] = useState('');
  const [codechefUsername, setCodechefUsername] = useState('');
  const [leetcodeUsername, setLeetcodeUsername] = useState('');
  const [email, setEmail] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (isOpen) {
      setName(initialStudent?.name || '');
      setAtcoderUsername(initialStudent?.atcoder_username || '');
      setCodeforcesUsername(initialStudent?.codeforces_username || '');
      setCodechefUsername(initialStudent?.codechef_username || '');
      setLeetcodeUsername(initialStudent?.leetcode_username || '');
      setEmail(initialStudent?.email || '');
      setIsActive(initialStudent ? Boolean(initialStudent.is_active) : true);
      setError('');
    }
  }, [isOpen, initialStudent]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!name.trim()) {
      setError('Student name is required.');
      return;
    }
    if (
      !atcoderUsername.trim() &&
      !codeforcesUsername.trim() &&
      !codechefUsername.trim() &&
      !leetcodeUsername.trim()
    ) {
      setError('Please enter at least one platform username (AtCoder, Codeforces, CodeChef, or LeetCode).');
      return;
    }
    try {
      await onSave({
        name: name.trim(),
        atcoder_username: atcoderUsername.trim() || null,
        codeforces_username: codeforcesUsername.trim() || null,
        codechef_username: codechefUsername.trim() || null,
        leetcode_username: leetcodeUsername.trim() || null,
        email: email.trim() || null,
        is_active: isActive,
      });
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to save student.');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-4">
      <div className="w-full max-w-lg rounded-2xl bg-[#1B2545] border border-[#2F3D6B] shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-[#2A355B]">
          <h2 className="text-base font-semibold text-[#F5F5F5]">
            {initialStudent ? 'Edit Student' : 'Add New Student'}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="text-[#A5AEC4] hover:text-white rounded-lg p-1 hover:bg-[#244D85]/40 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {error && (
            <div className="rounded-lg bg-[#EF4444]/15 border border-[#EF4444]/40 px-3 py-2 text-xs text-[#FCA5A5]">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
              Student Name <span className="text-[#EF4444]">*</span>
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Aarav Sharma"
              className="w-full rounded-xl bg-[#17172B] border border-[#2A355B] px-3.5 py-2.5 text-sm text-[#F5F5F5] placeholder-[#6B7694] focus:outline-none focus:border-[#3677C8]"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
                AtCoder Username
              </label>
              <input
                type="text"
                value={atcoderUsername}
                onChange={(e) => setAtcoderUsername(e.target.value)}
                placeholder="e.g. chokudai"
                className="w-full rounded-xl bg-[#17172B] border border-[#2A355B] px-3.5 py-2.5 text-sm text-[#F5F5F5] placeholder-[#6B7694] focus:outline-none focus:border-[#3677C8]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
                Codeforces Username
              </label>
              <input
                type="text"
                value={codeforcesUsername}
                onChange={(e) => setCodeforcesUsername(e.target.value)}
                placeholder="e.g. tourist"
                className="w-full rounded-xl bg-[#17172B] border border-[#2A355B] px-3.5 py-2.5 text-sm text-[#F5F5F5] placeholder-[#6B7694] focus:outline-none focus:border-[#3677C8]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
                CodeChef Username
              </label>
              <input
                type="text"
                value={codechefUsername}
                onChange={(e) => setCodechefUsername(e.target.value)}
                placeholder="e.g. gennady.korotkevich"
                className="w-full rounded-xl bg-[#17172B] border border-[#2A355B] px-3.5 py-2.5 text-sm text-[#F5F5F5] placeholder-[#6B7694] focus:outline-none focus:border-[#3677C8]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
                LeetCode Username
              </label>
              <input
                type="text"
                value={leetcodeUsername}
                onChange={(e) => setLeetcodeUsername(e.target.value)}
                placeholder="e.g. lee215"
                className="w-full rounded-xl bg-[#17172B] border border-[#2A355B] px-3.5 py-2.5 text-sm text-[#F5F5F5] placeholder-[#6B7694] focus:outline-none focus:border-[#3677C8]"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#A5AEC4] mb-1.5">
              Email (Optional)
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="student@example.com"
              className="w-full rounded-xl bg-[#17172B] border border-[#2A355B] px-3.5 py-2.5 text-sm text-[#F5F5F5] placeholder-[#6B7694] focus:outline-none focus:border-[#3677C8]"
            />
          </div>

          <label className="flex items-center gap-2.5 text-sm text-[#F5F5F5] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="w-4 h-4 rounded border-[#2A355B] bg-[#17172B] text-[#3677C8] focus:ring-[#3677C8]"
            />
            <span>Active student</span>
          </label>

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
              className="px-4 py-2 rounded-xl text-sm font-semibold bg-[#3677C8] hover:bg-[#2b65af] text-white disabled:opacity-50 transition shadow-md shadow-[#3677C8]/25"
            >
              {isSaving ? 'Saving...' : initialStudent ? 'Save Changes' : 'Add Student'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
