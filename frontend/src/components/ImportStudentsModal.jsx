import React, { useState } from 'react';
import { CheckCircle2, Download, FileSpreadsheet, Loader2, Upload, X } from 'lucide-react';

export default function ImportStudentsModal({ isOpen, onClose, onImport }) {
  const [file, setFile] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  if (!isOpen) return null;

  const handleFileChange = (e) => {
    const selected = e.target.files?.[0] || null;
    setFile(selected);
    setResult(null);
    setError('');
  };

  const handleDownloadSample = () => {
    const csv = [
      'Name,AtCoder,Codeforces,CodeChef,LeetCode,Email',
      'Aarav Sharma,chokudai,tourist,gennady.korotkevich,lee215,aarav@example.com',
      'Pranav RK,,https://codeforces.com/profile/Pranav9102007,,,',
      'Diya Patel,https://atcoder.jp/users/lrv,,,,diya@example.com',
    ].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'codetrack_sample_students.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError('Please choose a .xlsx, .xls, or .csv file first.');
      return;
    }
    setIsUploading(true);
    setError('');
    setResult(null);
    try {
      const res = await onImport(file);
      setResult(res);
    } catch (err) {
      setError(err.message || 'Failed to import sheet.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleClose = () => {
    setFile(null);
    setResult(null);
    setError('');
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 backdrop-blur-sm p-4">
      <div className="w-full max-w-lg rounded-2xl bg-[#1B2545] border border-[#2F3D6B] shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-[#2A355B]">
          <div className="flex items-center gap-2.5">
            <FileSpreadsheet className="w-5 h-5 text-[#3677C8]" />
            <h2 className="text-base font-semibold text-[#F5F5F5]">
              Import Students from Excel / CSV
            </h2>
          </div>
          <button
            type="button"
            onClick={handleClose}
            className="text-[#A5AEC4] hover:text-white rounded-lg p-1 hover:bg-[#244D85]/40 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <div className="rounded-xl bg-[#17172B] border border-[#2A355B] p-3.5 text-xs text-[#A5AEC4] space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-[#F5F5F5]">Supported Columns</span>
              <button
                type="button"
                onClick={handleDownloadSample}
                className="inline-flex items-center gap-1 text-[#7DD3FC] hover:underline"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download Sample CSV</span>
              </button>
            </div>
            <p>
              Include a <strong className="text-[#F5F5F5]">Name</strong> column and{' '}
              <strong className="text-[#F5F5F5]">AtCoder</strong> /{' '}
              <strong className="text-[#F5F5F5]">Codeforces</strong> /{' '}
              <strong className="text-[#F5F5F5]">CodeChef</strong> /{' '}
              <strong className="text-[#F5F5F5]">LeetCode</strong> /{' '}
              <strong className="text-[#F5F5F5]">Profile</strong> columns (plain usernames or full profile URLs both work).
            </p>
          </div>

          <label className="flex flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-[#2F3D6B] hover:border-[#3677C8] bg-[#17172B]/60 p-6 cursor-pointer transition">
            <Upload className="w-7 h-7 text-[#3677C8]" />
            <span className="text-sm font-medium text-[#F5F5F5]">
              {file ? file.name : 'Click to choose .xlsx, .xls, or .csv file'}
            </span>
            <span className="text-xs text-[#A5AEC4]">
              {file ? `${(file.size / 1024).toFixed(1)} KB` : 'Drag & drop or browse from your computer'}
            </span>
            <input
              type="file"
              accept=".xlsx,.xls,.csv"
              onChange={handleFileChange}
              className="hidden"
            />
          </label>

          {error && (
            <div className="rounded-lg bg-[#EF4444]/15 border border-[#EF4444]/40 px-3 py-2 text-xs text-[#FCA5A5]">
              {error}
            </div>
          )}

          {result && (
            <div className="rounded-xl bg-[#22C55E]/10 border border-[#22C55E]/40 p-3.5 space-y-2 text-xs">
              <div className="flex items-center gap-2 font-semibold text-[#86EFAC]">
                <CheckCircle2 className="w-4 h-4" />
                <span>
                  Imported {result.imported_count} student{result.imported_count === 1 ? '' : 's'}
                  {result.skipped_count > 0 ? ` · Skipped ${result.skipped_count} duplicate(s)` : ''}
                  {result.error_count > 0 ? ` · ${result.error_count} row error(s)` : ''}
                </span>
              </div>
              {result.skipped_details?.length > 0 && (
                <ul className="list-disc list-inside text-[#FDE68A] max-h-24 overflow-y-auto">
                  {result.skipped_details.map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              )}
              {result.errors?.length > 0 && (
                <ul className="list-disc list-inside text-[#FCA5A5] max-h-24 overflow-y-auto">
                  {result.errors.map((e, i) => (
                    <li key={i}>{e}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={handleClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-[#A5AEC4] hover:text-white hover:bg-[#2A355B]/50 transition"
            >
              {result ? 'Done' : 'Cancel'}
            </button>
            <button
              type="submit"
              disabled={isUploading || !file}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold bg-[#3677C8] hover:bg-[#2b65af] text-white disabled:opacity-50 transition"
            >
              {isUploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
              <span>{isUploading ? 'Importing...' : 'Upload & Import'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
