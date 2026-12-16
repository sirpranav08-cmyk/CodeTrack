import React, { useState } from 'react';
import { Calendar, CheckCircle2, Download, FileSpreadsheet, Loader2 } from 'lucide-react';
import { EXCEL_SHEETS } from '../utils/constants';
import { api } from '../services/api';

export default function ExportExcelPage({ students, selectedIds }) {
  const [scope, setScope] = useState(selectedIds.length > 0 ? 'selected' : 'all');
  const [exportDate, setExportDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [selectedSheets, setSelectedSheets] = useState(EXCEL_SHEETS);
  const [isExporting, setIsExporting] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');
  const [errorMessage, setErrorMessage] = useState('');

  const toggleSheet = (sheet) => {
    setSelectedSheets((prev) =>
      prev.includes(sheet) ? prev.filter((s) => s !== sheet) : [...prev, sheet]
    );
  };

  const handleExport = async () => {
    setErrorMessage('');
    setStatusMessage('');

    if (scope === 'selected' && selectedIds.length === 0) {
      setErrorMessage('No students are currently selected. Select students in User Profiles or choose "All Students".');
      return;
    }
    if (selectedSheets.length === 0) {
      setErrorMessage('Please select at least one Excel worksheet to export.');
      return;
    }

    setIsExporting(true);
    try {
      const payload = {
        student_ids: scope === 'selected' ? selectedIds : null,
        export_date: exportDate,
        include_sheets: selectedSheets,
      };
      const { blob, filename } = await api.exportExcel(payload);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      setStatusMessage(`Exported ${filename} successfully.`);
    } catch (err) {
      setErrorMessage(err.message || 'Failed to generate Excel workbook.');
    } finally {
      setIsExporting(false);
    }
  };

  const targetCount = scope === 'selected' ? selectedIds.length : students.length;

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="rounded-2xl bg-[#1B2545] border border-[#2A355B] p-6 shadow-xl space-y-6">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-[#244D85] flex items-center justify-center shrink-0">
            <FileSpreadsheet className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-[#F5F5F5]">Export Progress to Excel</h2>
            <p className="text-xs sm:text-sm text-[#A5AEC4]">
              Generate a formatted multi-sheet .xlsx workbook directly from your database records.
            </p>
          </div>
        </div>

        {/* Scope Selection */}
        <div className="space-y-2">
          <label className="block text-xs font-semibold uppercase tracking-wider text-[#A5AEC4]">
            Students to Include
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => setScope('all')}
              className={`p-3.5 rounded-xl border text-left transition ${
                scope === 'all'
                  ? 'bg-[#244D85]/40 border-[#3677C8] text-white'
                  : 'bg-[#17172B] border-[#2A355B] text-[#A5AEC4] hover:border-[#3677C8]/50'
              }`}
            >
              <div className="text-sm font-semibold">All Students ({students.length})</div>
              <div className="text-xs opacity-80 mt-0.5">Export every student stored in CodeTrack</div>
            </button>

            <button
              type="button"
              onClick={() => setScope('selected')}
              className={`p-3.5 rounded-xl border text-left transition ${
                scope === 'selected'
                  ? 'bg-[#244D85]/40 border-[#3677C8] text-white'
                  : 'bg-[#17172B] border-[#2A355B] text-[#A5AEC4] hover:border-[#3677C8]/50'
              }`}
            >
              <div className="text-sm font-semibold">Selected Students ({selectedIds.length})</div>
              <div className="text-xs opacity-80 mt-0.5">Export only the currently checked users</div>
            </button>
          </div>
        </div>

        {/* Export Date */}
        <div className="space-y-2">
          <label className="block text-xs font-semibold uppercase tracking-wider text-[#A5AEC4]">
            Choose Export Date
          </label>
          <div className="relative max-w-xs">
            <Calendar className="w-4 h-4 text-[#A5AEC4] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="date"
              value={exportDate}
              onChange={(e) => setExportDate(e.target.value)}
              className="w-full rounded-xl bg-[#17172B] border border-[#2A355B] pl-10 pr-3.5 py-2.5 text-sm text-[#F5F5F5] focus:outline-none focus:border-[#3677C8]"
            />
          </div>
        </div>

        {/* Worksheets */}
        <div className="space-y-2">
          <label className="block text-xs font-semibold uppercase tracking-wider text-[#A5AEC4]">
            Worksheets Included
          </label>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
            {EXCEL_SHEETS.map((sheet) => {
              const checked = selectedSheets.includes(sheet);
              return (
                <label
                  key={sheet}
                  className={`flex items-center gap-2.5 p-3 rounded-xl border cursor-pointer text-sm transition ${
                    checked
                      ? 'bg-[#244D85]/25 border-[#3677C8]/60 text-[#F5F5F5]'
                      : 'bg-[#17172B] border-[#2A355B] text-[#A5AEC4]'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleSheet(sheet)}
                    className="w-4 h-4 rounded border-[#2A355B] bg-[#17172B] text-[#3677C8]"
                  />
                  <span>{sheet}</span>
                </label>
              );
            })}
          </div>
        </div>

        {errorMessage && (
          <div className="rounded-xl bg-[#EF4444]/15 border border-[#EF4444]/40 px-4 py-3 text-xs text-[#FCA5A5]">
            {errorMessage}
          </div>
        )}

        {statusMessage && (
          <div className="rounded-xl bg-[#22C55E]/15 border border-[#22C55E]/40 px-4 py-3 text-xs text-[#86EFAC] flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{statusMessage}</span>
          </div>
        )}

        <div className="flex items-center justify-between pt-2 border-t border-[#2A355B]">
          <span className="text-xs text-[#A5AEC4]">
            Ready to export {targetCount} student{targetCount === 1 ? '' : 's'} across {selectedSheets.length} sheet
            {selectedSheets.length === 1 ? '' : 's'}.
          </span>

          <button
            type="button"
            onClick={handleExport}
            disabled={isExporting || students.length === 0}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold bg-[#22C55E] hover:bg-[#16A34A] text-slate-950 disabled:opacity-50 transition shadow-md shadow-[#22C55E]/20"
          >
            {isExporting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
            <span>{isExporting ? 'Generating Workbook...' : 'Export to Excel (.xlsx)'}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
